from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from apps.planning.models import StudyPlan, StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task


class PlanningModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="planner@example.com", password="password")
        self.other_user = get_user_model().objects.create_user(email="other-planner@example.com", password="password")
        self.subject = Subject.objects.create(user=self.user, name="History")
        self.task = Task.objects.create(user=self.user, subject=self.subject, title="Read chapter")

    def test_only_one_active_plan_is_allowed_per_user(self):
        today = date.today()
        first = StudyPlan.objects.create(
            user=self.user,
            start_date=today,
            end_date=today + timedelta(days=7),
            status=StudyPlan.Status.ACTIVE,
        )
        second = StudyPlan(user=self.user, start_date=today, end_date=today + timedelta(days=7))

        self.assertIsNotNone(first.activated_at)
        second.status = StudyPlan.Status.ACTIVE
        with self.assertRaises(ValidationError):
            second.save()

    def test_database_rejects_a_second_active_plan(self):
        today = date.today()
        StudyPlan.objects.create(
            user=self.user,
            start_date=today,
            end_date=today + timedelta(days=7),
            status=StudyPlan.Status.ACTIVE,
        )
        duplicate = StudyPlan(
            user=self.user,
            start_date=today,
            end_date=today + timedelta(days=7),
            status=StudyPlan.Status.ACTIVE,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StudyPlan.objects.bulk_create([duplicate])

    def test_session_requires_task_and_plan_owned_by_session_user(self):
        today = date.today()
        foreign_plan = StudyPlan.objects.create(
            user=self.other_user,
            start_date=today,
            end_date=today + timedelta(days=2),
        )
        start = timezone.now()
        session = StudySession(
            user=self.user,
            task=self.task,
            plan=foreign_plan,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        )

        with self.assertRaises(ValidationError):
            session.save()

    def test_session_duration_must_be_positive_and_aware(self):
        start = timezone.now()
        session = StudySession(
            user=self.user,
            task=self.task,
            start_at=start,
            end_at=start,
        )

        with self.assertRaises(ValidationError):
            session.save()

    def test_session_datetimes_must_be_timezone_aware(self):
        session = StudySession(
            user=self.user,
            task=self.task,
            start_at=datetime(2026, 12, 10, 9, 0),
            end_at=datetime(2026, 12, 10, 10, 0),
        )

        with self.assertRaises(ValidationError):
            session.save()

    def test_database_rejects_nonpositive_session_duration(self):
        start = timezone.now()
        session = StudySession.objects.create(
            user=self.user,
            task=self.task,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StudySession.objects.filter(pk=session.pk).update(end_at=start)

    def test_active_sessions_cannot_overlap(self):
        start = timezone.now()
        StudySession.objects.create(
            user=self.user,
            task=self.task,
            start_at=start,
            end_at=start + timedelta(hours=1),
        )
        overlapping = StudySession(
            user=self.user,
            task=self.task,
            start_at=start + timedelta(minutes=30),
            end_at=start + timedelta(minutes=90),
        )

        with self.assertRaises(ValidationError):
            overlapping.save()

    def test_deleting_a_plan_preserves_sessions_and_clears_optional_link(self):
        today = date.today()
        plan = StudyPlan.objects.create(
            user=self.user,
            start_date=today,
            end_date=today + timedelta(days=1),
        )
        start = timezone.now()
        session = StudySession.objects.create(
            user=self.user,
            task=self.task,
            plan=plan,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        )

        plan.delete()
        session.refresh_from_db()
        self.assertIsNone(session.plan_id)

    def test_task_with_session_history_cannot_be_deleted(self):
        start = timezone.now()
        StudySession.objects.create(
            user=self.user,
            task=self.task,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        )

        with self.assertRaises(ProtectedError):
            self.task.delete()
