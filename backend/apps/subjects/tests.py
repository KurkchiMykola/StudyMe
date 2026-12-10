from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.subjects.models import Subject
from apps.tasks.models import Task


class SubjectTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="owner@example.com", password="password")
        self.other_user = get_user_model().objects.create_user(email="other@example.com", password="password")

    def test_subject_name_is_unique_per_user_case_insensitively(self):
        Subject.objects.create(user=self.user, name="Mathematics")

        with self.assertRaises(ValidationError):
            Subject.objects.create(user=self.user, name="mathematics")

    def test_different_users_can_use_same_subject_name(self):
        Subject.objects.create(user=self.user, name="Mathematics")
        other_subject = Subject.objects.create(user=self.other_user, name="Mathematics")

        self.assertEqual(other_subject.user, self.other_user)

    def test_subject_color_must_be_hex(self):
        subject = Subject(user=self.user, name="Physics", color="blue")

        with self.assertRaises(ValidationError):
            subject.save()


class SubjectApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="subject-api@example.com", password="password")
        self.other_user = User.objects.create_user(email="subject-api-other@example.com", password="password")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_subject_crud_and_aggregated_progress(self):
        created = self.client.post(
            "/api/v1/subjects/",
            {"name": "Biology", "teacher": "Ms. Green", "description": "Cells", "color": "#008866"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        subject_id = created.data["id"]
        self.assertEqual(created.data["task_count"], 0)
        self.assertEqual(created.data["progress_percent"], 0)

        Task.objects.create(user=self.user, subject_id=subject_id, title="Cell structure", status=Task.Status.COMPLETED)
        Task.objects.create(user=self.user, subject_id=subject_id, title="Genetics", status=Task.Status.NEW)
        Task.objects.create(user=self.user, subject_id=subject_id, title="Archived review", status=Task.Status.ARCHIVED)
        listed = self.client.get("/api/v1/subjects/")
        self.assertEqual(listed.status_code, 200)
        subject = listed.data["results"][0]
        self.assertEqual(subject["task_count"], 3)
        self.assertEqual(subject["active_task_count"], 2)
        self.assertEqual(subject["completed_task_count"], 1)
        self.assertEqual(subject["progress_percent"], 50)

        details = self.client.get(f"/api/v1/subjects/{subject_id}/")
        self.assertEqual(details.status_code, 200)
        updated = self.client.patch(f"/api/v1/subjects/{subject_id}/", {"name": "Biology II"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["name"], "Biology II")

    def test_subject_delete_succeeds_when_unreferenced(self):
        subject = Subject.objects.create(user=self.user, name="Art")
        response = self.client.delete(f"/api/v1/subjects/{subject.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Subject.objects.filter(pk=subject.pk).exists())

    def test_subject_with_tasks_is_not_deleted(self):
        subject = Subject.objects.create(user=self.user, name="Chemistry")
        task = Task.objects.create(user=self.user, subject=subject, title="Lab report")
        response = self.client.delete(f"/api/v1/subjects/{subject.pk}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Subject.objects.filter(pk=subject.pk).exists())
        self.assertEqual(Task.objects.get(pk=task.pk).subject_id, subject.pk)

    def test_subject_list_and_detail_are_owner_scoped(self):
        own = Subject.objects.create(user=self.user, name="Physics")
        foreign = Subject.objects.create(user=self.other_user, name="History")
        response = self.client.get("/api/v1/subjects/")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], own.pk)
        self.assertEqual(self.client.get(f"/api/v1/subjects/{foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/v1/subjects/{foreign.pk}/", {"name": "Changed"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/subjects/{foreign.pk}/").status_code, 404)

    def test_subject_api_accepts_a_real_jwt_access_token(self):
        client = APIClient()
        access = str(RefreshToken.for_user(self.user).access_token)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = client.post("/api/v1/subjects/", {"name": "JWT authorized"}, format="json")
        self.assertEqual(response.status_code, 201)

    def test_subject_server_validation_rejects_empty_name_duplicate_and_invalid_color(self):
        response = self.client.post("/api/v1/subjects/", {"name": "  "}, format="json")
        self.assertEqual(response.status_code, 400)
        Subject.objects.create(user=self.user, name="Math")
        duplicate = self.client.post("/api/v1/subjects/", {"name": "math"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        invalid_color = self.client.post(
            "/api/v1/subjects/",
            {"name": "Physics", "color": "navy"},
            format="json",
        )
        self.assertEqual(invalid_color.status_code, 400)
