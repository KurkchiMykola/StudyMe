from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.availability.models import AvailabilityRule
from apps.planning.models import StudyPlan, StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task


class StudySessionApiIntegrationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="session-owner@example.com", password="password")
        self.other_user = User.objects.create_user(email="session-other@example.com", password="password")
        self.profile, _ = UserProfile.objects.get_or_create(user=self.user)
        self.profile.timezone = "Europe/Kyiv"
        self.profile.max_daily_minutes = 240
        self.profile.max_session_minutes = 90
        self.profile.save()
        self.subject = Subject.objects.create(user=self.user, name="Physics", color="#214f86")
        self.task = Task.objects.create(user=self.user, subject=self.subject, title="Lab report")
        foreign_subject = Subject.objects.create(user=self.other_user, name="Foreign")
        self.foreign_task = Task.objects.create(user=self.other_user, subject=foreign_subject, title="Foreign task")
        for weekday in range(7):
            AvailabilityRule.objects.create(
                user=self.user,
                weekday=weekday,
                start_time=time(9),
                end_time=time(17),
            )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.day = timezone.localdate(timezone=ZoneInfo(self.profile.timezone)) + timedelta(days=1)

    def interval(self, start_hour=9, duration_minutes=60, *, day=None):
        local_zone = ZoneInfo(self.profile.timezone)
        start = datetime.combine(day or self.day, time(start_hour), tzinfo=local_zone)
        return start, start + timedelta(minutes=duration_minutes)

    def create_manual(self, start_hour=9, duration_minutes=60, *, day=None, task_id=None):
        start, end = self.interval(start_hour, duration_minutes, day=day)
        return self.create_manual_at(start, end, task_id=task_id)

    def create_manual_at(self, start, end, *, task_id=None):
        return self.client.post(
            "/api/v1/sessions/",
            {
                "task": task_id or self.task.pk,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "notes": "Review notes",
            },
            format="json",
        )

    def test_create_manual_session_and_list_only_owned_sessions(self):
        created = self.create_manual()

        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["source"], StudySession.Source.MANUAL)
        self.assertIsNone(created.data["plan_id"])
        self.assertEqual(created.data["duration_minutes"], 60)
        listing = self.client.get("/api/v1/sessions/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["id"] for item in listing.data["results"]], [created.data["id"]])

    def test_session_requires_owned_task_and_timezone_aware_datetimes(self):
        foreign_task = self.create_manual(task_id=self.foreign_task.pk)
        start, end = self.interval()
        naive_time = self.client.post(
            "/api/v1/sessions/",
            {"task": self.task.pk, "start_at": start.replace(tzinfo=None).isoformat(), "end_at": end.isoformat()},
            format="json",
        )

        self.assertEqual(foreign_task.status_code, 400)
        self.assertEqual(naive_time.status_code, 400)

    def test_duration_availability_daily_and_continuous_limits_are_enforced(self):
        bad_duration = self.create_manual(duration_minutes=45)
        outside_availability = self.create_manual(start_hour=8)
        self.assertEqual(bad_duration.status_code, 400)
        self.assertEqual(outside_availability.status_code, 400)

        first = self.create_manual(start_hour=9, duration_minutes=60)
        self.assertEqual(first.status_code, 201, first.data)
        second_contiguous = self.create_manual(start_hour=10, duration_minutes=60)
        self.assertEqual(second_contiguous.status_code, 400)
        start, end = self.interval(10, 60)
        after_break = self.create_manual_at(start.replace(minute=30), end.replace(minute=30))
        self.assertEqual(after_break.status_code, 201, after_break.data)
        self.assertEqual(self.create_manual(start_hour=12).status_code, 201)
        start, end = self.interval(13, 60)
        self.assertEqual(self.create_manual_at(start.replace(minute=30), end.replace(minute=30)).status_code, 201)
        daily_over_limit = self.create_manual(start_hour=15, duration_minutes=60)
        self.assertEqual(daily_over_limit.status_code, 400)

    def test_overlapping_sessions_are_rejected(self):
        first = self.create_manual(start_hour=9)
        second = self.create_manual(start_hour=9)

        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.status_code, 409)

    def test_calendar_events_include_manual_sessions_with_subject_color(self):
        created = self.create_manual()
        start, end = self.interval(8, 120)
        response = self.client.get(
            "/api/calendar/events/",
            {"start": start.isoformat(), "end": end.isoformat()},
        )

        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["backgroundColor"], self.subject.color)
        self.assertEqual(response.data[0]["extendedProps"]["source"], StudySession.Source.MANUAL)

    def test_calendar_excludes_drafts_cancelled_sessions_and_other_users(self):
        start, end = self.interval()
        draft = StudyPlan.objects.create(
            user=self.user,
            start_date=self.day,
            end_date=self.day,
            status=StudyPlan.Status.DRAFT,
            optimizer_status=StudyPlan.OptimizerStatus.SUCCEEDED,
        )
        StudySession.objects.create(
            user=self.user,
            task=self.task,
            plan=draft,
            start_at=start,
            end_at=end,
            source=StudySession.Source.OPTIMIZER,
        )
        cancelled = self.create_manual(start_hour=11)
        self.client.post(f"/api/v1/sessions/{cancelled.data['id']}/cancel/", {}, format="json")
        foreign_start = datetime.combine(self.day, time(13), tzinfo=ZoneInfo(self.profile.timezone))
        StudySession.objects.create(
            user=self.other_user,
            task=self.foreign_task,
            start_at=foreign_start,
            end_at=foreign_start + timedelta(minutes=60),
        )

        response = self.client.get(
            "/api/calendar/events/",
            {"start": start.isoformat(), "end": (end + timedelta(hours=5)).isoformat()},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, [])

    def test_edit_reschedule_persists_after_calendar_is_reloaded(self):
        created = self.create_manual()
        moved_start, moved_end = self.interval(11)

        moved = self.client.patch(
            f"/api/v1/sessions/{created.data['id']}/",
            {"start_at": moved_start.isoformat(), "end_at": moved_end.isoformat()},
            format="json",
        )
        calendar = self.client.get(
            "/api/calendar/events/",
            {
                "start": self.interval(8, 120)[0].isoformat(),
                "end": self.interval(14, 120)[1].isoformat(),
            },
        )

        self.assertEqual(moved.status_code, 200, moved.data)
        self.assertEqual(moved.data["start_at"], moved_start.isoformat())
        self.assertEqual(calendar.status_code, 200)
        self.assertEqual(len(calendar.data), 1)
        self.assertEqual(calendar.data[0]["start"], moved.data["start_at"])

    def test_cancel_is_soft_delete_and_completed_session_records_actual_time(self):
        cancelled = self.create_manual(start_hour=9)
        delete_response = self.client.delete(f"/api/v1/sessions/{cancelled.data['id']}/")
        cancelled_session = StudySession.objects.get(pk=cancelled.data["id"])
        self.assertEqual(delete_response.status_code, 204)
        self.assertEqual(cancelled_session.status, StudySession.Status.CANCELLED)

        start, end = self.interval(11)
        created = self.client.post(
            "/api/v1/sessions/",
            {"task": self.task.pk, "start_at": start.isoformat(), "end_at": end.isoformat()},
            format="json",
        )
        from unittest.mock import patch

        with patch("apps.planning.session_services.timezone.now", return_value=end + timedelta(minutes=1)):
            completed = self.client.post(
                f"/api/v1/sessions/{created.data['id']}/complete/",
                {"actual_duration_minutes": 50},
                format="json",
            )

        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(completed.status_code, 200, completed.data)
        self.assertEqual(completed.data["status"], StudySession.Status.COMPLETED)
        self.assertEqual(completed.data["actual_duration_minutes"], 50)
        self.task.refresh_from_db()
        self.assertEqual(self.task.estimated_remaining_minutes, 60)

    def test_future_plan_session_cannot_be_completed_and_foreign_session_id_is_hidden(self):
        start, end = self.interval()
        plan = StudyPlan.objects.create(
            user=self.user,
            start_date=self.day,
            end_date=self.day,
            status=StudyPlan.Status.ARCHIVED,
            optimizer_status=StudyPlan.OptimizerStatus.SUCCEEDED,
        )
        session = StudySession.objects.create(
            user=self.user,
            task=self.task,
            plan=plan,
            start_at=start,
            end_at=end,
            source=StudySession.Source.OPTIMIZER,
        )

        complete = self.client.post(
            f"/api/v1/sessions/{session.pk}/complete/",
            {"actual_duration_minutes": 60},
            format="json",
        )
        foreign = self.client.get(f"/api/v1/sessions/{session.pk + 100000}/")

        self.assertEqual(complete.status_code, 409)
        self.assertEqual(foreign.status_code, 404)
