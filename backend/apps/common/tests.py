from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.db import OperationalError
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.availability.models import AvailabilityException, AvailabilityRule
from apps.planning.models import StudyPlan, StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task


class SeedDemoCommandTests(TestCase):
    def test_seed_demo_is_repeatable_and_creates_only_regular_user_data(self):
        email = "demo-seed@example.test"
        call_command(
            "seed_demo",
            email=email,
            password="Demo-Seed-Password-2026!",
            verbosity=0,
        )

        user = get_user_model().objects.get(email=email)
        self.assertTrue(user.check_password("Demo-Seed-Password-2026!"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertEqual(Subject.objects.filter(user=user).count(), 6)
        self.assertEqual(Task.objects.filter(user=user).count(), 15)
        self.assertGreaterEqual(AvailabilityRule.objects.filter(user=user).count(), 7)
        self.assertEqual(
            AvailabilityException.objects.filter(
                user=user,
                description__startswith="StudyMe seed demo:",
            ).count(),
            4,
        )
        self.assertGreaterEqual(
            StudySession.objects.filter(user=user, status=StudySession.Status.COMPLETED).count(),
            2,
        )
        self.assertEqual(
            StudyPlan.objects.filter(user=user, calculation_summary___demo_seed_key="studyme-seed-demo-v1").count(),
            1,
        )

        counts = (
            Subject.objects.filter(user=user).count(),
            Task.objects.filter(user=user).count(),
            AvailabilityRule.objects.filter(user=user).count(),
            AvailabilityException.objects.filter(user=user).count(),
            StudySession.objects.filter(user=user).count(),
            StudyPlan.objects.filter(user=user).count(),
        )
        # A repeat does not prompt for, reset, or replace the existing password.
        call_command("seed_demo", email=email, verbosity=0)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Demo-Seed-Password-2026!"))
        self.assertEqual(
            counts,
            (
                Subject.objects.filter(user=user).count(),
                Task.objects.filter(user=user).count(),
                AvailabilityRule.objects.filter(user=user).count(),
                AvailabilityException.objects.filter(user=user).count(),
                StudySession.objects.filter(user=user).count(),
                StudyPlan.objects.filter(user=user).count(),
            ),
        )

class HealthCheckTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("apps.common.views.connection")
    def test_returns_healthy_when_database_is_available(self, database_connection):
        database_connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (1,)

        response = self.client.get("/api/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})

    @patch("apps.common.views.connection")
    def test_returns_service_unavailable_when_database_is_down(self, database_connection):
        database_connection.cursor.side_effect = OperationalError
        response = self.client.get("/api/health/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "error", "database": "unavailable"})
