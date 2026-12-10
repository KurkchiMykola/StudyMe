from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase
from rest_framework.test import APIClient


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
