from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.accounts.services import REFRESH_COOKIE_NAME

PASSWORD = "Very-Strong-And-Unique-2026!"


class AuthenticationApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="student@example.com",
            password=PASSWORD,
            first_name="Олена",
            last_name="Тестова",
        )
        self.client, self.csrf = self.csrf_client()

    @staticmethod
    def csrf_client():
        client = APIClient(enforce_csrf_checks=True)
        response = client.get("/api/v1/auth/csrf/")
        return client, response.data["csrfToken"]

    def post(self, url, data=None):
        return self.client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf)

    def login(self, password=PASSWORD):
        return self.post("/api/v1/auth/login/", {"email": self.user.email, "password": password})

    def test_register_creates_user_and_returns_access_with_httponly_refresh_cookie(self):
        response = self.post(
            "/api/v1/auth/register/",
            {
                "email": "new.student@example.com",
                "first_name": "Іван",
                "last_name": "Новий",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "new.student@example.com")
        self.assertTrue(UserProfile.objects.filter(user__email="new.student@example.com").exists())
        cookie = response.cookies[REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        login = self.post(
            "/api/v1/auth/login/",
            {"email": "new.student@example.com", "password": PASSWORD},
        )
        self.assertEqual(login.status_code, 200)

    def test_register_rejects_case_insensitive_duplicate_email(self):
        response = self.post(
            "/api/v1/auth/register/",
            {
                "email": "STUDENT@example.com",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_login_rejects_wrong_password(self):
        response = self.login("incorrect-password-1!")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("access", response.data)

    def test_login_returns_access_and_sets_refresh_cookie(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], self.user.email)
        self.assertTrue(response.cookies[REFRESH_COOKIE_NAME]["httponly"])

    def test_refresh_rotates_cookie_and_never_returns_refresh_in_json(self):
        login = self.login()
        old_refresh = login.cookies[REFRESH_COOKIE_NAME].value
        self.client.cookies[REFRESH_COOKIE_NAME] = old_refresh

        response = self.post("/api/v1/auth/refresh/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        rotated_refresh = response.cookies[REFRESH_COOKIE_NAME].value
        self.assertNotEqual(rotated_refresh, old_refresh)
        self.client.cookies[REFRESH_COOKIE_NAME] = old_refresh
        replayed = self.post("/api/v1/auth/refresh/")
        self.assertEqual(replayed.status_code, 401)

    def test_refresh_rejects_token_with_stale_auth_version(self):
        login = self.login()
        self.client.cookies[REFRESH_COOKIE_NAME] = login.cookies[REFRESH_COOKIE_NAME].value
        self.user.auth_version += 1
        self.user.save(update_fields=("auth_version",))

        response = self.post("/api/v1/auth/refresh/")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.cookies[REFRESH_COOKIE_NAME]["max-age"], 0)

    def test_logout_blacklists_refresh_and_clears_cookie(self):
        login = self.login()
        refresh = login.cookies[REFRESH_COOKIE_NAME].value
        self.client.cookies[REFRESH_COOKIE_NAME] = refresh

        response = self.post("/api/v1/auth/logout/")

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.cookies[REFRESH_COOKIE_NAME]["max-age"], 0)
        self.client.cookies[REFRESH_COOKIE_NAME] = refresh
        expired = self.post("/api/v1/auth/refresh/")
        self.assertEqual(expired.status_code, 401)

    def test_private_profile_rejects_anonymous_user(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 401)

    def test_private_profile_returns_only_current_user_and_can_be_updated(self):
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.user.pk)
        self.assertEqual(response.data["profile"]["timezone"], "Europe/Kyiv")

        updated = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Марія", "timezone": "Europe/London", "max_daily_minutes": 300},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["first_name"], "Марія")
        self.assertEqual(updated.data["profile"]["timezone"], "Europe/London")
        self.assertEqual(updated.data["profile"]["max_daily_minutes"], 300)

    def test_profile_rejects_session_limit_above_daily_limit(self):
        login = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = self.client.patch(
            "/api/v1/auth/me/",
            {"max_daily_minutes": 60, "max_session_minutes": 90},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("max_session_minutes", response.data)

    def test_profile_saves_default_optimization_weights_only_when_they_sum_to_one(self):
        self.client.force_authenticate(self.user)
        valid = self.client.patch(
            "/api/v1/auth/me/",
            {"default_priority_weight": "0.700", "default_urgency_weight": "0.300"},
            format="json",
        )
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.data["profile"]["default_priority_weight"], "0.700")
        invalid = self.client.patch(
            "/api/v1/auth/me/",
            {"default_priority_weight": "0.700", "default_urgency_weight": "0.400"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)

    def test_change_password_invalidates_refresh_cookie(self):
        login = self.login()
        old_refresh = login.cookies[REFRESH_COOKIE_NAME].value
        self.client.cookies[REFRESH_COOKIE_NAME] = old_refresh
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        response = self.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": PASSWORD,
                "new_password": "Another-Unique-Strong-2026!",
                "new_password_confirm": "Another-Unique-Strong-2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[REFRESH_COOKIE_NAME]["max-age"], 0)
        user = get_user_model().objects.get(pk=self.user.pk)
        self.assertTrue(user.check_password("Another-Unique-Strong-2026!"))
        self.assertEqual(user.auth_version, 1)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.client.cookies[REFRESH_COOKIE_NAME] = old_refresh
        self.assertEqual(self.post("/api/v1/auth/refresh/").status_code, 401)

    def test_cookie_auth_endpoints_require_csrf_header(self):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post("/api/v1/auth/login/", {"email": self.user.email, "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_account_deletion_requires_correct_password_and_removes_owned_records(self):
        from datetime import timedelta

        from django.utils import timezone
        from apps.availability.models import AvailabilityRule
        from apps.planning.models import StudyPlan, StudySession
        from apps.subjects.models import Subject
        from apps.tasks.models import Task

        self.client.force_authenticate(self.user)
        profile = UserProfile.objects.create(user=self.user)
        subject = Subject.objects.create(user=self.user, name="Алгебра")
        task = Task.objects.create(user=self.user, subject=subject, title="Вправа", estimated_remaining_minutes=60)
        plan = StudyPlan.objects.create(
            user=self.user,
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=1),
            status=StudyPlan.Status.DRAFT,
        )
        start = timezone.now() + timedelta(days=1)
        StudySession.objects.create(
            user=self.user,
            task=task,
            plan=plan,
            start_at=start,
            end_at=start + timedelta(minutes=30),
        )
        AvailabilityRule.objects.create(user=self.user, weekday=0, start_time="09:00", end_time="10:00")

        self.client.raise_request_exception = False
        wrong_password = self.client.delete("/api/v1/auth/delete-account/", {"password": "wrong"}, format="json", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(wrong_password.status_code, 400)
        self.assertTrue(get_user_model().objects.filter(pk=self.user.pk).exists())

        deleted = self.client.delete("/api/v1/auth/delete-account/", {"password": PASSWORD}, format="json", HTTP_X_CSRFTOKEN=self.csrf)

        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(get_user_model().objects.filter(pk=self.user.pk).exists())
        self.assertFalse(UserProfile.objects.filter(pk=profile.pk).exists())
        self.assertFalse(StudySession.objects.filter(user_id=self.user.pk).exists())
        self.assertFalse(StudyPlan.objects.filter(user_id=self.user.pk).exists())
        self.assertFalse(Task.objects.filter(user_id=self.user.pk).exists())
        self.assertFalse(Subject.objects.filter(user_id=self.user.pk).exists())
        self.assertFalse(AvailabilityRule.objects.filter(user_id=self.user.pk).exists())


class UserProfileAndManagerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="profile@example.com", password=PASSWORD)

    def test_password_is_hashed(self):
        self.assertNotEqual(self.user.password, PASSWORD)
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_profile_is_one_to_one_and_uses_valid_timezone(self):
        profile = UserProfile.objects.create(user=self.user, timezone="Europe/Kyiv")
        self.assertEqual(self.user.profile, profile)
        self.assertEqual(profile.max_daily_minutes, 240)

    def test_profile_rejects_unknown_timezone(self):
        with self.assertRaises(ValidationError):
            UserProfile.objects.create(user=self.user, timezone="Not/A-Timezone")

    def test_profile_session_limit_cannot_exceed_daily_limit(self):
        profile = UserProfile(user=self.user, max_daily_minutes=60, max_session_minutes=90)
        with self.assertRaises(ValidationError):
            profile.save()

    def test_email_uniqueness_is_case_insensitive_in_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            get_user_model().objects.create_user(email="PROFILE@example.com", password=PASSWORD)

    def test_manager_creates_superuser_with_expected_flags(self):
        admin_user = get_user_model().objects.create_superuser(email="admin@example.com", password=PASSWORD)
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.check_password(PASSWORD))

    def test_manager_rejects_superuser_with_incorrect_staff_flag(self):
        with self.assertRaises(ValueError):
            get_user_model().objects.create_superuser(email="admin@example.com", password=PASSWORD, is_staff=False)
