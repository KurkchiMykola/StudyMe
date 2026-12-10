from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.planning.models import StudyPlan, StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task


class DashboardApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="dashboard@example.com", password="password")
        self.other_user = User.objects.create_user(email="dashboard-other@example.com", password="password")
        self.profile = UserProfile.objects.create(user=self.user, timezone="Europe/Kyiv")
        UserProfile.objects.create(user=self.other_user, timezone="Europe/Kyiv")
        self.timezone = ZoneInfo(self.profile.timezone)
        self.today = timezone.localdate(timezone=self.timezone)
        self.subject = Subject.objects.create(user=self.user, name="Математика")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def dashboard(self):
        return self.client.get("/api/v1/analytics/dashboard/")

    def create_task(self, title, *, status=Task.Status.NEW, deadline=None, user=None):
        owner = user or self.user
        subject = self.subject if owner == self.user else Subject.objects.create(user=owner, name="Інший предмет")
        return Task.objects.create(
            user=owner,
            subject=subject,
            title=title,
            status=status,
            deadline=deadline,
            priority=4,
            estimated_remaining_minutes=60,
        )

    def session_datetime(self, day_offset, hour, minute=0):
        day = self.today + timedelta(days=day_offset)
        start = datetime.combine(day, time(hour, minute), tzinfo=self.timezone)
        return start, start + timedelta(minutes=30)

    def create_session(self, task, *, day_offset=0, hour=10, source=StudySession.Source.MANUAL, plan=None, status=StudySession.Status.PLANNED):
        start_at, end_at = self.session_datetime(day_offset, hour)
        return StudySession.objects.create(
            user=self.user,
            task=task,
            plan=plan,
            start_at=start_at,
            end_at=end_at,
            source=source,
            status=status,
            actual_duration_minutes=30 if status == StudySession.Status.COMPLETED else None,
        )

    def test_new_user_receives_zero_statistics_and_empty_collections(self):
        response = self.dashboard()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["task_stats"]["total"], 0)
        self.assertEqual(response.data["task_stats"]["completed"], 0)
        self.assertEqual(response.data["task_stats"]["completion_percent"], 0)
        self.assertEqual(response.data["upcoming_deadlines"], [])
        self.assertEqual(response.data["today_sessions"], [])
        self.assertEqual(response.data["weekly_planned_minutes"], 0)
        self.assertEqual(len(response.data["weekly_load"]), 7)

    def test_task_counts_upcoming_deadlines_and_user_isolation(self):
        now = timezone.now()
        active = self.create_task("Активне", deadline=now + timedelta(days=2))
        self.create_task("У процесі, прострочене", status=Task.Status.IN_PROGRESS, deadline=now - timedelta(hours=1))
        self.create_task("Виконане", status=Task.Status.COMPLETED)
        self.create_task("Архівне", status=Task.Status.ARCHIVED)
        self.create_task("Чужа робота", user=self.other_user)

        response = self.dashboard()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["task_stats"]["total"], 3)
        self.assertEqual(response.data["task_stats"]["completed"], 1)
        self.assertEqual(response.data["task_stats"]["in_progress"], 1)
        self.assertEqual(response.data["task_stats"]["new"], 1)
        self.assertEqual(response.data["task_stats"]["overdue"], 1)
        self.assertAlmostEqual(response.data["task_stats"]["completion_percent"], 33.3, places=1)
        self.assertEqual({row["id"] for row in response.data["upcoming_deadlines"]}, {active.pk, active.pk + 1})
        self.assertTrue(response.data["upcoming_deadlines"][0]["is_overdue"])

    def test_today_sessions_and_week_load_only_include_calendar_visible_sessions(self):
        task = self.create_task("Підготуватися")
        active_plan = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.ACTIVE,
            optimizer_status=StudyPlan.OptimizerStatus.SUCCEEDED,
        )
        draft = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.DRAFT,
        )
        archived = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.ARCHIVED,
        )
        self.create_session(task, hour=9, plan=active_plan, source=StudySession.Source.OPTIMIZER)
        self.create_session(task, hour=10, plan=None, source=StudySession.Source.MANUAL)
        self.create_session(task, hour=11, plan=draft, source=StudySession.Source.OPTIMIZER)
        self.create_session(task, hour=12, plan=archived, source=StudySession.Source.OPTIMIZER)
        self.create_session(task, hour=13, plan=None, source=StudySession.Source.MANUAL, status=StudySession.Status.CANCELLED)

        response = self.dashboard()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["today_sessions"]), 2)
        self.assertEqual({item["source"] for item in response.data["today_sessions"]}, {"manual", "optimizer"})
        self.assertEqual(response.data["weekly_planned_minutes"], 60)
        self.assertEqual(response.data["weekly_load"][self.today.weekday()]["session_count"], 2)
        self.assertEqual(response.data["weekly_load"][self.today.weekday()]["planned_minutes"], 60)

    def test_dashboard_requires_authentication(self):
        self.client.force_authenticate(None)

        response = self.dashboard()

        self.assertEqual(response.status_code, 401)


class ActivityReportApiTests(DashboardApiTests):
    def report(self, days=30):
        return self.client.get("/api/v1/analytics/activity/", {"days": days})

    def test_activity_separates_planned_from_actual_and_ignores_cancelled_and_draft(self):
        task = self.create_task("Складна тема")
        active_plan = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.ACTIVE,
            optimizer_status=StudyPlan.OptimizerStatus.SUCCEEDED,
        )
        draft = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.DRAFT,
        )
        self.create_session(task, hour=8, source=StudySession.Source.MANUAL, status=StudySession.Status.COMPLETED)
        planned = self.create_session(task, hour=9, source=StudySession.Source.OPTIMIZER, plan=active_plan, status=StudySession.Status.COMPLETED)
        planned.actual_duration_minutes = 45
        planned.save(update_fields=("actual_duration_minutes",))
        self.create_session(task, hour=10, source=StudySession.Source.OPTIMIZER, plan=draft)
        self.create_session(task, hour=11, status=StudySession.Status.CANCELLED)

        response = self.report(7)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["period_days"], 7)
        self.assertEqual(len(response.data["daily_activity"]), 7)
        self.assertEqual(response.data["planning_efficiency"]["planned_minutes"], 60)
        self.assertEqual(response.data["planning_efficiency"]["actual_minutes"], 75)
        self.assertEqual(response.data["planning_efficiency"]["difference_minutes"], 15)
        self.assertEqual(response.data["planning_efficiency"]["completed_planned_sessions"], 1)
        self.assertEqual(response.data["subject_distribution"][0]["planned_minutes"], 60)
        self.assertEqual(response.data["subject_distribution"][0]["actual_minutes"], 75)

    def test_activity_includes_activated_plan_history_and_excludes_other_owner(self):
        task = self.create_task("Моє завдання")
        archived_plan = StudyPlan.objects.create(
            user=self.user,
            start_date=self.today,
            end_date=self.today + timedelta(days=6),
            status=StudyPlan.Status.ARCHIVED,
            activated_at=timezone.now(),
        )
        self.create_session(task, hour=8, source=StudySession.Source.OPTIMIZER, plan=archived_plan)
        other_task = self.create_task("Чужа робота", user=self.other_user)
        StudySession.objects.create(
            user=self.other_user,
            task=other_task,
            start_at=self.session_datetime(0, 9)[0],
            end_at=self.session_datetime(0, 9)[1],
            status=StudySession.Status.COMPLETED,
            actual_duration_minutes=30,
        )

        response = self.report(30)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["planning_efficiency"]["planned_minutes"], 30)
        self.assertEqual(response.data["planning_efficiency"]["actual_minutes"], 0)
        self.assertEqual(response.data["subject_distribution"][0]["subject_name"], "Математика")

    def test_activity_validates_period_and_requires_authentication(self):
        invalid = self.report(14)
        self.assertEqual(invalid.status_code, 400)
        self.client.force_authenticate(None)
        anonymous = self.report(7)
        self.assertEqual(anonymous.status_code, 401)
