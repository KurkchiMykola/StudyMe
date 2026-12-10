from datetime import datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.availability.models import AvailabilityRule
from apps.planning.models import StudyPlan, StudySession, active_calendar_sessions
from apps.planning.optimization import Diagnostic, SolverStatus
from apps.subjects.models import Subject
from apps.tasks.models import Task


class StudyPlanApiIntegrationTests(TestCase):
    """API/service integration tests run against Django's configured test DB."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="plan-owner@example.com", password="password")
        self.other_user = User.objects.create_user(email="plan-other@example.com", password="password")
        self.profile, _ = UserProfile.objects.get_or_create(user=self.user)
        self.profile.timezone = "Europe/Kyiv"
        self.profile.max_daily_minutes = 240
        self.profile.max_session_minutes = 90
        self.profile.save()
        self.subject = Subject.objects.create(user=self.user, name="Mathematics")
        self.task = Task.objects.create(
            user=self.user,
            subject=self.subject,
            title="Exercises",
            estimated_remaining_minutes=60,
            priority=4,
        )
        for weekday in range(7):
            AvailabilityRule.objects.create(
                user=self.user,
                weekday=weekday,
                start_time=time(9),
                end_time=time(17),
            )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate(timezone=ZoneInfo(self.profile.timezone))
        self.start_date = self.today + timedelta(days=1)
        self.end_date = self.start_date + timedelta(days=13)

    @property
    def optimize_url(self):
        return "/api/v1/plans/optimize/"

    def optimize(self, optimization_settings=None):
        payload = {"start_date": self.start_date.isoformat(), "end_date": self.end_date.isoformat()}
        if optimization_settings is not None:
            payload["optimization_settings"] = optimization_settings
        return self.client.post(self.optimize_url, payload, format="json")

    def create_active_plan(self):
        plan = StudyPlan.objects.create(
            user=self.user,
            start_date=self.start_date,
            end_date=self.end_date,
            status=StudyPlan.Status.ACTIVE,
            optimizer_status=StudyPlan.OptimizerStatus.SUCCEEDED,
        )
        return plan

    def test_optimize_persists_draft_sessions_outside_active_calendar(self):
        response = self.optimize()

        self.assertEqual(response.status_code, 201, response.data)
        plan = StudyPlan.objects.get(pk=response.data["id"])
        sessions = list(plan.sessions.all())
        self.assertEqual(plan.status, StudyPlan.Status.DRAFT)
        self.assertEqual(plan.optimizer_status, StudyPlan.OptimizerStatus.SUCCEEDED)
        self.assertTrue(sessions)
        self.assertTrue(all(item.source == StudySession.Source.OPTIMIZER for item in sessions))
        self.assertTrue(all(item.status == StudySession.Status.PLANNED for item in sessions))
        self.assertFalse(active_calendar_sessions(self.user).filter(plan=plan).exists())
        self.assertIn("diagnostics", response.data["calculation_summary"])

    def test_optimization_uses_profile_weight_defaults_when_not_provided(self):
        self.profile.default_priority_weight = "0.700"
        self.profile.default_urgency_weight = "0.300"
        self.profile.save()

        response = self.optimize()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["optimization_settings"]["alpha"], 0.7)
        self.assertEqual(response.data["optimization_settings"]["beta"], 0.3)

    def test_optimization_limits_are_applied_and_saved_on_plan(self):
        from unittest.mock import patch

        from apps.planning.optimization import optimize

        with patch("apps.planning.services.optimize", wraps=optimize) as optimize_spy:
            response = self.client.post(
                self.optimize_url,
                {
                    "start_date": self.start_date.isoformat(),
                    "end_date": self.end_date.isoformat(),
                    "optimization_settings": {
                        "alpha": 0.7,
                        "beta": 0.3,
                        "max_daily_minutes": 120,
                        "max_session_minutes": 60,
                    },
                },
                format="json",
            )

        self.assertEqual(response.status_code, 201, response.data)
        solver_input = optimize_spy.call_args.args[0]
        self.assertEqual(solver_input.max_daily_minutes, 120)
        self.assertEqual(solver_input.max_session_minutes, 60)
        plan = StudyPlan.objects.get(pk=response.data["id"])
        self.assertEqual(plan.optimization_settings["max_daily_minutes"], 120)
        self.assertEqual(plan.optimization_settings["max_session_minutes"], 60)
        self.assertEqual(plan.optimization_settings["alpha"], 0.7)
        self.assertEqual(plan.optimization_settings["beta"], 0.3)
        self.assertTrue(all(session["duration_minutes"] <= 60 for session in response.data["sessions"]))

    def test_plan_limits_reject_session_longer_than_daily_limit(self):
        response = self.client.post(
            self.optimize_url,
            {
                "start_date": self.start_date.isoformat(),
                "end_date": self.end_date.isoformat(),
                "optimization_settings": {"max_daily_minutes": 60, "max_session_minutes": 90},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_old_active_plan_and_sessions_are_untouched_until_activation(self):
        old_plan = self.create_active_plan()
        old_session = StudySession.objects.create(
            user=self.user,
            task=self.task,
            plan=old_plan,
            start_at=datetime.combine(self.start_date, time(9), tzinfo=ZoneInfo("Europe/Kyiv")),
            end_at=datetime.combine(self.start_date, time(10), tzinfo=ZoneInfo("Europe/Kyiv")),
            source=StudySession.Source.OPTIMIZER,
        )

        response = self.optimize()

        self.assertEqual(response.status_code, 201, response.data)
        old_plan.refresh_from_db()
        old_session.refresh_from_db()
        self.assertEqual(old_plan.status, StudyPlan.Status.ACTIVE)
        self.assertEqual(old_session.plan_id, old_plan.pk)
        self.assertEqual(StudyPlan.objects.filter(user=self.user, status=StudyPlan.Status.ACTIVE).count(), 1)

        activate = self.client.post(f"/api/v1/plans/{response.data['id']}/activate/", {}, format="json")

        self.assertEqual(activate.status_code, 200, activate.data)
        old_plan.refresh_from_db()
        self.assertEqual(old_plan.status, StudyPlan.Status.ARCHIVED)
        self.assertEqual(old_session.plan_id, old_plan.pk)
        self.assertEqual(StudyPlan.objects.filter(user=self.user, status=StudyPlan.Status.ACTIVE).count(), 1)
        self.assertEqual(StudyPlan.objects.get(pk=response.data["id"]).status, StudyPlan.Status.ACTIVE)
        self.assertTrue(active_calendar_sessions(self.user).filter(plan_id=response.data["id"]).exists())
        self.assertFalse(active_calendar_sessions(self.user).filter(plan=old_plan).exists())

    def test_manual_conflict_prevents_activation_and_preserves_old_active_plan(self):
        old_plan = self.create_active_plan()
        draft = self.optimize()
        self.assertEqual(draft.status_code, 201, draft.data)
        generated = StudySession.objects.filter(plan_id=draft.data["id"]).first()
        self.assertIsNotNone(generated)
        StudySession.objects.create(
            user=self.user,
            task=self.task,
            start_at=generated.start_at,
            end_at=generated.end_at,
            source=StudySession.Source.MANUAL,
        )

        response = self.client.post(f"/api/v1/plans/{draft.data['id']}/activate/", {}, format="json")

        self.assertEqual(response.status_code, 409)
        old_plan.refresh_from_db()
        self.assertEqual(old_plan.status, StudyPlan.Status.ACTIVE)
        self.assertEqual(StudyPlan.objects.filter(user=self.user, status=StudyPlan.Status.ACTIVE).count(), 1)

    def test_changed_task_makes_draft_stale_and_keeps_old_plan_active(self):
        old_plan = self.create_active_plan()
        draft = self.optimize()
        self.assertEqual(draft.status_code, 201, draft.data)
        self.task.title = "Updated after calculation"
        self.task.save()

        response = self.client.post(f"/api/v1/plans/{draft.data['id']}/activate/", {}, format="json")

        self.assertEqual(response.status_code, 409)
        old_plan.refresh_from_db()
        self.assertEqual(old_plan.status, StudyPlan.Status.ACTIVE)

    def test_no_availability_is_explained_and_does_not_create_sessions(self):
        AvailabilityRule.objects.filter(user=self.user).delete()

        response = self.optimize()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["optimizer_status"], StudyPlan.OptimizerStatus.SUCCEEDED)
        plan = StudyPlan.objects.get(pk=response.data["id"])
        self.assertFalse(plan.sessions.exists())
        self.assertTrue(
            any(item["code"] == "no_availability" for item in response.data["calculation_summary"]["diagnostics"])
        )

    def test_not_solved_saves_diagnostic_draft_without_generated_sessions(self):
        from unittest.mock import patch

        from apps.planning.services import create_optimized_plan

        failed_result = SimpleNamespace(
            solver_status=SolverStatus.NOT_SOLVED,
            objective_value=None,
            solver_message="time limit",
            scheduled_tasks=(),
            partially_scheduled_tasks=(),
            unscheduled_tasks=(),
            sessions=(),
            total_planned_minutes=0,
            daily_load=(),
            diagnostics=(Diagnostic("solver_not_solved", "Solver did not finish", severity="error"),),
        )
        with patch("apps.planning.services.optimize", return_value=failed_result):
            plan = create_optimized_plan(
                self.user,
                start_date=self.start_date,
                end_date=self.end_date,
                settings={"alpha": 0.6, "beta": 0.4, "time_limit_seconds": 10.0},
            )

        self.assertEqual(plan.status, StudyPlan.Status.DRAFT)
        self.assertEqual(plan.optimizer_status, StudyPlan.OptimizerStatus.FAILED)
        self.assertFalse(plan.sessions.exists())

    def test_foreign_plan_ids_are_not_accessible(self):
        foreign = StudyPlan.objects.create(
            user=self.other_user,
            start_date=self.start_date,
            end_date=self.end_date,
        )

        detail = self.client.get(f"/api/v1/plans/{foreign.pk}/")
        activate = self.client.post(f"/api/v1/plans/{foreign.pk}/activate/", {}, format="json")

        self.assertEqual(detail.status_code, 404)
        self.assertEqual(activate.status_code, 404)

    def test_history_lists_only_own_plans(self):
        own = StudyPlan.objects.create(user=self.user, start_date=self.start_date, end_date=self.end_date)
        own.calculation_summary = {"scheduled_tasks": [{"task_id": 1}], "partially_scheduled_tasks": [{"task_id": 2}]}
        own.save(update_fields=("calculation_summary",))
        StudyPlan.objects.create(user=self.other_user, start_date=self.start_date, end_date=self.end_date)

        response = self.client.get("/api/v1/plans/")

        self.assertEqual(response.status_code, 200)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(returned_ids, {own.pk})
        self.assertEqual(response.data["results"][0]["scheduled_task_count"], 2)

    def test_infeasible_draft_cannot_be_activated(self):
        from unittest.mock import patch

        from apps.planning.services import create_optimized_plan

        infeasible = SimpleNamespace(
            solver_status=SolverStatus.INFEASIBLE,
            objective_value=None,
            solver_message="infeasible",
            scheduled_tasks=(),
            partially_scheduled_tasks=(),
            unscheduled_tasks=(),
            sessions=(),
            total_planned_minutes=0,
            daily_load=(),
            diagnostics=(Diagnostic("model_infeasible", "No feasible solution", severity="error"),),
        )
        with patch("apps.planning.services.optimize", return_value=infeasible):
            plan = create_optimized_plan(
                self.user,
                start_date=self.start_date,
                end_date=self.end_date,
                settings={"alpha": 0.6, "beta": 0.4, "time_limit_seconds": 10.0},
            )

        response = self.client.post(f"/api/v1/plans/{plan.pk}/activate/", {}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(StudyPlan.objects.get(pk=plan.pk).status, StudyPlan.Status.DRAFT)

    def test_draft_delete_removes_only_generated_sessions(self):
        draft = self.optimize()
        self.assertEqual(draft.status_code, 201, draft.data)
        plan_id = draft.data["id"]

        response = self.client.delete(f"/api/v1/plans/{plan_id}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(StudyPlan.objects.filter(pk=plan_id).exists())
        self.assertFalse(StudySession.objects.filter(plan_id=plan_id).exists())

    def test_archive_preserves_sessions_and_removes_plan_from_active_calendar(self):
        draft = self.optimize()
        self.assertEqual(draft.status_code, 201, draft.data)
        plan_id = draft.data["id"]
        session_ids = list(StudySession.objects.filter(plan_id=plan_id).values_list("id", flat=True))

        response = self.client.post(f"/api/v1/plans/{plan_id}/archive/", {}, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], StudyPlan.Status.ARCHIVED)
        self.assertEqual(list(StudySession.objects.filter(plan_id=plan_id).values_list("id", flat=True)), session_ids)
        self.assertFalse(active_calendar_sessions(self.user).filter(plan_id=plan_id).exists())

    def test_generate_activate_calendar_move_and_reload_round_trip(self):
        draft = self.optimize({
            "alpha": 0.65,
            "beta": 0.35,
            "max_daily_minutes": 240,
            "max_session_minutes": 90,
        })
        self.assertEqual(draft.status_code, 201, draft.data)
        self.assertEqual(draft.data["optimization_settings"]["alpha"], 0.65)
        draft_id = draft.data["id"]
        tz = ZoneInfo(self.profile.timezone)
        range_start = datetime.combine(self.start_date, time.min, tzinfo=tz)
        range_end = datetime.combine(self.end_date + timedelta(days=1), time.min, tzinfo=tz)
        params = {"start": range_start.isoformat(), "end": range_end.isoformat()}

        before_activation = self.client.get("/api/calendar/events/", params)
        self.assertEqual(before_activation.status_code, 200)
        self.assertEqual(before_activation.data, [])

        activated = self.client.post(f"/api/v1/plans/{draft_id}/activate/", {}, format="json")
        self.assertEqual(activated.status_code, 200, activated.data)
        current_events = self.client.get("/api/calendar/events/", params)
        self.assertEqual(current_events.status_code, 200)
        self.assertTrue(current_events.data)
        event = current_events.data[0]
        session_id = event["extendedProps"]["session_id"]
        shifted_start = datetime.fromisoformat(event["start"]) + timedelta(hours=2)
        shifted_end = datetime.fromisoformat(event["end"]) + timedelta(hours=2)

        moved = self.client.patch(
            f"/api/v1/sessions/{session_id}/",
            {"start_at": shifted_start.isoformat(), "end_at": shifted_end.isoformat()},
            format="json",
        )
        reopened = self.client.get("/api/calendar/events/", params)

        self.assertEqual(moved.status_code, 200, moved.data)
        self.assertEqual(reopened.status_code, 200)
        reloaded_event = next(item for item in reopened.data if item["extendedProps"]["session_id"] == session_id)
        self.assertEqual(datetime.fromisoformat(reloaded_event["start"]), shifted_start)
        self.assertEqual(datetime.fromisoformat(reloaded_event["end"]), shifted_end)
