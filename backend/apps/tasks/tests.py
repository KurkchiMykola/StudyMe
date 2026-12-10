from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.planning.models import StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task


class TaskTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="task-owner@example.com", password="password")
        self.other_user = get_user_model().objects.create_user(email="task-other@example.com", password="password")
        self.subject = Subject.objects.create(user=self.user, name="Mathematics")
        self.other_subject = Subject.objects.create(user=self.other_user, name="Physics")

    def test_task_requires_subject_from_same_owner(self):
        task = Task(user=self.user, subject=self.other_subject, title="Homework")

        with self.assertRaises(ValidationError):
            task.save()

    def test_priority_is_limited_to_one_through_five(self):
        task = Task(user=self.user, subject=self.subject, title="Homework", priority=6)

        with self.assertRaises(ValidationError):
            task.save()

    def test_deadline_must_be_timezone_aware(self):
        task = Task(
            user=self.user,
            subject=self.subject,
            title="Homework",
            deadline=datetime(2026, 12, 10, 9, 0),
        )

        with self.assertRaises(ValidationError):
            task.save()

    def test_database_rejects_priority_outside_range(self):
        task = Task.objects.create(user=self.user, subject=self.subject, title="Homework")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Task.objects.filter(pk=task.pk).update(priority=6)

    def test_actual_time_is_derived_from_completed_sessions_only(self):
        task = Task.objects.create(user=self.user, subject=self.subject, title="Homework")
        start = timezone.now()
        StudySession.objects.create(
            user=self.user,
            task=task,
            start_at=start,
            end_at=start + timedelta(minutes=60),
            actual_duration_minutes=42,
            status=StudySession.Status.COMPLETED,
        )
        StudySession.objects.create(
            user=self.user,
            task=task,
            start_at=start + timedelta(hours=2),
            end_at=start + timedelta(hours=3),
            status=StudySession.Status.CANCELLED,
        )

        task.refresh_from_db()
        self.assertEqual(task.estimated_remaining_minutes, 60)
        self.assertEqual(task.actual_minutes_spent, 42)

    def test_estimated_duration_must_be_positive_and_multiple_of_30(self):
        for value in (0, 15, 45):
            with self.subTest(value=value):
                task = Task(user=self.user, subject=self.subject, title="Invalid duration", estimated_remaining_minutes=value)
                with self.assertRaises(ValidationError):
                    task.save()


class TaskApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="task-api@example.com", password="password")
        self.other_user = User.objects.create_user(email="task-api-other@example.com", password="password")
        self.subject = Subject.objects.create(user=self.user, name="Physics")
        self.other_subject = Subject.objects.create(user=self.other_user, name="Literature")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def payload(self, **overrides):
        return {
            "subject": self.subject.pk,
            "title": "Prepare report",
            "description": "Read chapter 4",
            "estimated_remaining_minutes": 90,
            "priority": 4,
            "deadline": None,
            "status": Task.Status.NEW,
            **overrides,
        }

    def test_task_crud_status_change_and_complete(self):
        created = self.client.post("/api/v1/tasks/", self.payload(), format="json")
        self.assertEqual(created.status_code, 201)
        task_id = created.data["id"]
        self.assertEqual(created.data["subject_name"], "Physics")
        self.assertEqual(created.data["study_session_count"], 0)

        listed = self.client.get("/api/v1/tasks/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 1)
        self.assertEqual(listed.data["results"][0]["id"], task_id)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task_id}/").status_code, 200)

        updated = self.client.patch(
            f"/api/v1/tasks/{task_id}/",
            {"title": "Updated report", "priority": 5},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["title"], "Updated report")

        status_response = self.client.post(
            f"/api/v1/tasks/{task_id}/status/",
            {"status": Task.Status.IN_PROGRESS},
            format="json",
        )
        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.data["status"], Task.Status.IN_PROGRESS)
        invalid_status = self.client.post(f"/api/v1/tasks/{task_id}/status/", {"status": "finished"}, format="json")
        self.assertEqual(invalid_status.status_code, 400)

        completed = self.client.post(f"/api/v1/tasks/{task_id}/complete/", {}, format="json")
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.data["status"], Task.Status.COMPLETED)
        self.assertEqual(self.client.delete(f"/api/v1/tasks/{task_id}/").status_code, 204)
        self.assertFalse(Task.objects.filter(pk=task_id).exists())

    def test_task_creation_validates_required_title_duration_priority_and_timezone(self):
        cases = (
            ({"title": "   "}, "title"),
            ({"estimated_remaining_minutes": 0}, "estimated_remaining_minutes"),
            ({"estimated_remaining_minutes": 45}, "estimated_remaining_minutes"),
            ({"priority": 6}, "priority"),
            ({"status": "invalid"}, "status"),
            ({"deadline": "2026-12-10T09:00:00"}, "deadline"),
        )
        for values, expected_field in cases:
            with self.subTest(values=values):
                response = self.client.post("/api/v1/tasks/", self.payload(**values), format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected_field, response.data)

    def test_task_requires_subject_owned_by_current_user(self):
        response = self.client.post("/api/v1/tasks/", self.payload(subject=self.other_subject.pk), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("subject", response.data)

    def test_task_list_filters_search_and_ordering(self):
        past = timezone.now() - timedelta(days=1)
        overdue = Task.objects.create(
            user=self.user,
            subject=self.subject,
            title="Overdue essay",
            deadline=past,
            priority=2,
        )
        Task.objects.create(user=self.user, subject=self.subject, title="Future worksheet", priority=5)
        Task.objects.create(user=self.other_user, subject=self.other_subject, title="Foreign task")

        overdue_response = self.client.get("/api/v1/tasks/?overdue=true&search=essay&ordering=-priority")
        self.assertEqual(overdue_response.data["count"], 1)
        self.assertTrue(overdue_response.data["results"][0]["is_overdue"])
        not_overdue = self.client.get("/api/v1/tasks/?overdue=false")
        self.assertEqual(not_overdue.data["count"], 1)
        self.assertFalse(not_overdue.data["results"][0]["is_overdue"])
        invalid_filter = self.client.get("/api/v1/tasks/?priority=8")
        self.assertEqual(invalid_filter.status_code, 400)

    def test_task_reads_and_mutations_are_owner_scoped(self):
        own = Task.objects.create(user=self.user, subject=self.subject, title="Own")
        foreign = Task.objects.create(user=self.other_user, subject=self.other_subject, title="Private")
        response = self.client.get("/api/v1/tasks/")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], own.pk)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/v1/tasks/{foreign.pk}/", {"title": "Changed"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/tasks/{foreign.pk}/").status_code, 404)

    def test_task_with_sessions_is_not_deleted(self):
        task = Task.objects.create(user=self.user, subject=self.subject, title="With history")
        start = timezone.now()
        session = StudySession.objects.create(
            user=self.user,
            task=task,
            start_at=start,
            end_at=start + timedelta(minutes=60),
            status=StudySession.Status.COMPLETED,
            actual_duration_minutes=50,
        )
        response = self.client.delete(f"/api/v1/tasks/{task.pk}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Task.objects.filter(pk=task.pk).exists())
        self.assertTrue(StudySession.objects.filter(pk=session.pk).exists())

    def test_private_task_api_requires_authentication(self):
        anonymous = APIClient()
        self.assertEqual(anonymous.get("/api/v1/tasks/").status_code, 401)
