"""Database-backed API journey across the primary StudyMe user workflow."""

from datetime import datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.planning.models import StudyPlan, StudySession


PASSWORD = "Journey-Password-Is-Strong-2026!"
LOCAL_TZ = ZoneInfo("Europe/Kyiv")


class StudyMeUserJourneyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate(timezone=LOCAL_TZ)

    def test_registered_user_can_create_activate_move_and_analyze_a_plan(self):
        email = "journey@example.test"

        registered = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": email,
                "first_name": "Олена",
                "last_name": "Демо",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
            },
            format="json",
        )
        self.assertEqual(registered.status_code, 201, registered.data)

        login = self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": PASSWORD},
            format="json",
        )
        self.assertEqual(login.status_code, 200, login.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        profile = self.client.get("/api/v1/auth/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["email"], email)

        subject_response = self.client.post(
            "/api/v1/subjects/",
            {"name": "Математика", "color": "#3659A2"},
            format="json",
        )
        self.assertEqual(subject_response.status_code, 201, subject_response.data)
        subject_id = subject_response.data["id"]

        deadline = datetime.combine(self.today + timedelta(days=5), time(23, 30), tzinfo=LOCAL_TZ)
        task_ids = []
        for title, duration, priority, status in (
            ("Підготуватися до контрольної", 60, 5, "in_progress"),
            ("Виконати набір вправ", 90, 3, "new"),
        ):
            created = self.client.post(
                "/api/v1/tasks/",
                {
                    "subject": subject_id,
                    "title": title,
                    "estimated_remaining_minutes": duration,
                    "priority": priority,
                    "deadline": deadline.isoformat(),
                    "status": status,
                },
                format="json",
            )
            self.assertEqual(created.status_code, 201, created.data)
            task_ids.append(created.data["id"])

        for weekday in range(7):
            response = self.client.post(
                "/api/v1/availability/rules/",
                {"weekday": weekday, "start_time": "09:00", "end_time": "17:00", "is_active": True},
                format="json",
            )
            self.assertEqual(response.status_code, 201, response.data)

        exception_date = self.today + timedelta(days=2)
        exception = self.client.post(
            "/api/v1/availability/exceptions/",
            {
                "date": exception_date.isoformat(),
                "start_time": "10:00",
                "end_time": "12:00",
                "type": "replace",
                "description": "Демонстраційний графік",
            },
            format="json",
        )
        self.assertEqual(exception.status_code, 201, exception.data)

        profile_update = self.client.patch(
            "/api/v1/auth/me/",
            {"max_daily_minutes": 240, "max_session_minutes": 90},
            format="json",
        )
        self.assertEqual(profile_update.status_code, 200, profile_update.data)

        start_at = datetime.combine(self.today + timedelta(days=5), time(13), tzinfo=LOCAL_TZ)
        manual = self.client.post(
            "/api/v1/sessions/",
            {
                "task": task_ids[0],
                "start_at": start_at.isoformat(),
                "end_at": (start_at + timedelta(minutes=30)).isoformat(),
                "notes": "Ручна сесія для перевірки перенесення",
            },
            format="json",
        )
        self.assertEqual(manual.status_code, 201, manual.data)

        available = self.client.get(
            "/api/v1/availability/slots/",
            {"start_date": self.today.isoformat(), "end_date": (self.today + timedelta(days=6)).isoformat()},
        )
        self.assertEqual(available.status_code, 200)
        self.assertGreater(available.data["total_minutes"], 0)

        end_date = self.today + timedelta(days=6)
        optimization = self.client.post(
            "/api/v1/plans/optimize/",
            {
                "start_date": self.today.isoformat(),
                "end_date": end_date.isoformat(),
                "optimization_settings": {"alpha": 0.6, "beta": 0.4},
            },
            format="json",
        )
        self.assertEqual(optimization.status_code, 201, optimization.data)
        self.assertEqual(optimization.data["status"], StudyPlan.Status.DRAFT)
        self.assertEqual(optimization.data["optimizer_status"], StudyPlan.OptimizerStatus.SUCCEEDED)
        self.assertTrue(optimization.data["sessions"])

        range_start = datetime.combine(self.today, time.min, tzinfo=LOCAL_TZ)
        range_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=LOCAL_TZ)
        calendar_params = {"start": range_start.isoformat(), "end": range_end.isoformat()}
        draft_session_ids = {str(item["id"]) for item in optimization.data["sessions"]}
        before_activation = self.client.get("/api/calendar/events/", calendar_params)
        self.assertEqual(before_activation.status_code, 200)
        visible_before = {event["id"] for event in before_activation.data}
        self.assertNotIn(str(optimization.data["sessions"][0]["id"]), visible_before)
        self.assertIn(str(manual.data["id"]), visible_before)

        plan_id = optimization.data["id"]
        activated = self.client.post(f"/api/v1/plans/{plan_id}/activate/", {}, format="json")
        self.assertEqual(activated.status_code, 200, activated.data)
        self.assertEqual(activated.data["status"], StudyPlan.Status.ACTIVE)

        calendar = self.client.get("/api/calendar/events/", calendar_params)
        self.assertEqual(calendar.status_code, 200)
        visible_after = {event["id"] for event in calendar.data}
        self.assertTrue(draft_session_ids.issubset(visible_after))

        slots = available.data["intervals"]
        visible_events = calendar.data
        other_events = [event for event in visible_events if event["id"] != str(manual.data["id"])]
        planned_duration = int(manual.data["duration_minutes"])
        moved = None
        moved_start = None
        moved_end = None
        for interval in slots:
            interval_start = datetime.fromisoformat(interval["start_at"])
            interval_end = datetime.fromisoformat(interval["end_at"])
            candidate = max(interval_start, timezone.now().astimezone(LOCAL_TZ) + timedelta(minutes=31))
            elapsed = candidate.hour * 60 + candidate.minute
            rounded = ((elapsed + 29) // 30) * 30
            if rounded >= 1440:
                continue
            candidate = datetime.combine(
                candidate.date(),
                time(rounded // 60, rounded % 60),
                tzinfo=LOCAL_TZ,
            )
            while candidate + timedelta(minutes=planned_duration) <= interval_end:
                candidate_end = candidate + timedelta(minutes=planned_duration)
                conflicts = any(
                    datetime.fromisoformat(event["start"]) < candidate_end
                    and datetime.fromisoformat(event["end"]) > candidate
                    for event in other_events
                )
                if candidate != start_at and not conflicts:
                    response = self.client.patch(
                        f"/api/v1/sessions/{manual.data['id']}/",
                        {"start_at": candidate.isoformat(), "end_at": candidate_end.isoformat()},
                        format="json",
                    )
                    if response.status_code == 200:
                        moved = response
                        moved_start = candidate
                        moved_end = candidate_end
                        break
                candidate += timedelta(minutes=30)
            if moved:
                break
        self.assertIsNotNone(moved, "Не вдалося перенести ручну сесію у вільний доступний проміжок.")

        with patch("apps.planning.session_services.timezone.now", return_value=moved_end + timedelta(minutes=1)):
            completed = self.client.post(
                f"/api/v1/sessions/{manual.data['id']}/complete/",
                {"actual_duration_minutes": 25},
                format="json",
            )
        self.assertEqual(completed.status_code, 200, completed.data)
        self.assertEqual(completed.data["status"], StudySession.Status.COMPLETED)

        with patch("apps.analytics.services.timezone.now", return_value=moved_end + timedelta(minutes=1)):
            report = self.client.get("/api/v1/analytics/activity/?days=90")
        self.assertEqual(report.status_code, 200)
        self.assertGreaterEqual(report.data["planning_efficiency"]["actual_minutes"], 25)

        profile_updated = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Олена Навчальна"},
            format="json",
        )
        self.assertEqual(profile_updated.status_code, 200)
        self.assertEqual(profile_updated.data["first_name"], "Олена Навчальна")

        persisted_profile = self.client.get("/api/v1/auth/me/")
        persisted_sessions = self.client.get("/api/v1/sessions/", {"start": range_start.isoformat(), "end": range_end.isoformat()})
        persisted_plan = self.client.get(f"/api/v1/plans/{plan_id}/")
        self.assertEqual(persisted_profile.status_code, 200)
        self.assertEqual(persisted_sessions.status_code, 200)
        self.assertEqual(persisted_plan.status_code, 200)
        self.assertEqual(persisted_plan.data["status"], StudyPlan.Status.ACTIVE)
        self.assertEqual(
            StudySession.objects.get(pk=manual.data["id"]).actual_duration_minutes,
            25,
        )
        self.assertTrue(get_user_model().objects.filter(email=email).exists())
