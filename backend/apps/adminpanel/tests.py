from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.services import REFRESH_COOKIE_NAME, delete_user_account, issue_token_pair
from apps.accounts.admin import StudyMeUserAdmin
from apps.adminpanel.models import AdminAuditLog
from apps.adminpanel.exceptions import AdminActionConflict
from apps.adminpanel.services import block_user, change_user_role, delete_user
from apps.subjects.models import Subject

User = get_user_model()


class AdminPanelAPITests(APITestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser("root@example.test", "Root-strong-password-42")
        self.admin = User.objects.create_user(
            "operator@example.test",
            "Operator-strong-password-42",
            first_name="Olena",
            is_staff=True,
        )
        self.regular = User.objects.create_user("person@example.test", "Person-strong-password-42")
        self.target = User.objects.create_user("target@example.test", "Target-strong-password-42")
        permissions = Permission.objects.filter(
            content_type__app_label="accounts",
            codename__in=("view_admin_dashboard", "view_users", "manage_users", "block_users", "delete_users", "view_audit_logs"),
        )
        self.admin.user_permissions.add(*permissions)

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def bearer(self, user):
        refresh = RefreshToken.for_user(user)
        refresh["auth_version"] = user.auth_version
        return str(refresh.access_token), str(refresh)

    def test_regular_user_has_no_admin_api_access(self):
        self.authenticate(self.regular)
        self.assertEqual(self.client.get("/api/admin/access/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/users/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/dashboard/").status_code, 403)

    def test_registration_and_profile_cannot_set_privileged_flags(self):
        payload = {
            "email": "self-promoted@example.test",
            "password": "Uncommon-password-482!",
            "password_confirm": "Uncommon-password-482!",
            "is_staff": True,
            "is_superuser": True,
        }
        response = self.client.post("/api/v1/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        created = User.objects.get(email=payload["email"])
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertFalse(response.data["user"]["is_staff"])
        self.assertFalse(response.data["user"]["is_superuser"])

        self.authenticate(self.regular)
        profile_response = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Updated", "is_staff": True, "is_superuser": True},
            format="json",
        )
        self.assertEqual(profile_response.status_code, 200)
        self.regular.refresh_from_db()
        self.assertFalse(self.regular.is_staff)
        self.assertFalse(self.regular.is_superuser)

    def test_block_revokes_already_issued_access_and_refresh_tokens(self):
        self.authenticate(self.admin)
        access, refresh = self.bearer(self.target)
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)

        self.client.force_authenticate(user=self.admin)
        self.client.credentials()
        response = self.client.post(
            f"/api/admin/users/{self.target.pk}/block/",
            {"reason": "Порушення правил тестування."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_active)
        self.assertEqual(self.target.auth_version, 1)
        self.assertTrue(AdminAuditLog.objects.filter(target_user_id=self.target.pk, action=AdminAuditLog.Action.USER_BLOCKED).exists())

        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        login = self.client.post(
            "/api/v1/auth/login/",
            {"email": self.target.email, "password": "Target-strong-password-42"},
            format="json",
        )
        self.assertEqual(login.status_code, 401)

        self.client.cookies[REFRESH_COOKIE_NAME] = refresh
        refresh_response = self.client.post("/api/v1/auth/refresh/", {}, format="json")
        self.assertEqual(refresh_response.status_code, 401)

        self.client.force_authenticate(user=self.admin)
        self.client.credentials()
        self.client.post(f"/api/admin/users/{self.target.pk}/unblock/", {"reason": "Перевірку завершено."}, format="json")
        self.target.refresh_from_db()
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        new_access, _ = issue_token_pair(self.target)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)

    def test_admin_can_block_and_unblock_with_audit_history(self):
        self.authenticate(self.admin)
        blocked = self.client.post(
            f"/api/admin/users/{self.target.pk}/block/",
            {"reason": "Обґрунтована причина."},
            format="json",
        )
        self.assertEqual(blocked.status_code, 200)
        unblocked = self.client.post(
            f"/api/admin/users/{self.target.pk}/unblock/",
            {"reason": "Перевірка пройдена."},
            format="json",
        )
        self.assertEqual(unblocked.status_code, 200)
        self.assertEqual(
            list(AdminAuditLog.objects.filter(target_user_id=self.target.pk).values_list("action", flat=True)),
            [AdminAuditLog.Action.USER_UNBLOCKED, AdminAuditLog.Action.USER_BLOCKED],
        )

    def test_admin_cannot_block_self_or_manage_superuser(self):
        self.authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/admin/users/{self.admin.pk}/block/", {"reason": "Self"}, format="json").status_code, 409)
        self.assertEqual(self.client.post(f"/api/admin/users/{self.superuser.pk}/block/", {"reason": "Root"}, format="json").status_code, 409)
        self.assertEqual(self.client.delete(f"/api/admin/users/{self.superuser.pk}/", {"confirmation_email": self.superuser.email, "reason": "Root"}, format="json").status_code, 409)

    def test_last_superuser_cannot_be_blocked_deleted_or_demoted(self):
        # Exercise the service guard directly: a valid superuser actor cannot be
        # the same row as the sole target, but the defensive check remains useful
        # if a privileged caller is introduced later.
        actor = self.admin
        actor.is_superuser = True
        with self.assertRaisesRegex(AdminActionConflict, "останнього активного суперкористувача"):
            block_user(actor, self.superuser.pk, "Test")
        with self.assertRaisesRegex(AdminActionConflict, "останнього суперкористувача"):
            delete_user(actor, self.superuser.pk, self.superuser.email, "Test")
        with self.assertRaisesRegex(AdminActionConflict, "останнього суперкористувача"):
            change_user_role(actor, self.superuser.pk, "admin", ["view_users"], "Test")
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_active)
        self.assertTrue(self.superuser.is_superuser)
        self.assertFalse(AdminAuditLog.objects.filter(target_user_id=self.superuser.pk).exists())

    def test_django_admin_keeps_role_controls_superuser_only(self):
        model_admin = StudyMeUserAdmin(User, AdminSite())
        request = RequestFactory().get("/admin/accounts/user/")
        request.user = self.admin
        admin_fields = [field for _title, options in model_admin.get_fieldsets(request, self.target) for field in options["fields"]]
        self.assertNotIn("is_staff", admin_fields)
        self.assertNotIn("is_superuser", admin_fields)
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
        request.user = self.superuser
        superuser_fields = [field for _title, options in model_admin.get_fieldsets(request, self.target) for field in options["fields"]]
        self.assertIn("is_staff", superuser_fields)
        self.assertIn("is_superuser", superuser_fields)

    def test_user_listing_search_filters_and_server_pagination(self):
        for index in range(12):
            User.objects.create_user(f"listed-{index:02d}@example.test", "Listed-strong-password-42")
        self.authenticate(self.admin)
        response = self.client.get("/api/admin/users/?page_size=5&search=listed-&status=active&ordering=email")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 12)
        self.assertEqual(len(response.data["results"]), 5)
        self.assertIsNotNone(response.data["next"])
        self.assertEqual(response.data["results"][0]["email"], "listed-00@example.test")

    def test_profile_edit_ignores_privilege_fields_and_is_audited(self):
        self.authenticate(self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.target.pk}/",
            {"first_name": "Changed", "is_staff": True, "is_superuser": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.target.refresh_from_db()
        self.assertEqual(self.target.first_name, "Changed")
        self.assertFalse(self.target.is_staff)
        self.assertFalse(self.target.is_superuser)
        audit = AdminAuditLog.objects.get(action=AdminAuditLog.Action.USER_UPDATED, target_user_id=self.target.pk)
        self.assertEqual(audit.details["changed_fields"], ["first_name"])

    def test_role_changes_are_superuser_only_and_preserve_last_superuser(self):
        self.authenticate(self.admin)
        denied = self.client.post(
            f"/api/admin/users/{self.target.pk}/role/",
            {"role": "admin", "permissions": ["view_users"], "reason": "Role"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)
        self.client.force_authenticate(user=self.superuser)
        promoted = self.client.post(
            f"/api/admin/users/{self.target.pk}/role/",
            {"role": "admin", "permissions": ["view_users"], "reason": "On-call administrator."},
            format="json",
        )
        self.assertEqual(promoted.status_code, 200)
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_staff)
        self.assertTrue(self.target.has_perm("accounts.view_users"))
        self.assertTrue(AdminAuditLog.objects.filter(target_user_id=self.target.pk, action=AdminAuditLog.Action.USER_ROLE_CHANGED).exists())
        self.assertEqual(
            self.client.post(
                f"/api/admin/users/{self.superuser.pk}/role/",
                {"role": "admin", "permissions": ["view_users"], "reason": "Keep the service available."},
                format="json",
            ).status_code,
            409,
        )

    def test_delete_is_permanent_but_audit_snapshot_survives(self):
        Subject.objects.create(user=self.target, name="Private subject")
        target_id, target_email = self.target.pk, self.target.email
        self.authenticate(self.admin)
        response = self.client.delete(
            f"/api/admin/users/{target_id}/",
            {"confirmation_email": target_email, "reason": "Account deletion request."},
            format="json",
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=target_id).exists())
        entry = AdminAuditLog.objects.get(action=AdminAuditLog.Action.USER_DELETED, target_user_id=target_id)
        self.assertEqual(entry.target_email, target_email)
        self.assertEqual(entry.actor_id, self.admin.pk)
        actor_id, actor_email = entry.actor_snapshot_id, entry.actor_email_snapshot
        delete_user_account(self.admin)
        entry.refresh_from_db()
        self.assertIsNone(entry.actor_id)
        self.assertEqual(entry.actor_snapshot_id, actor_id)
        self.assertEqual(entry.actor_email_snapshot, actor_email)

    def test_dashboard_returns_database_aggregates_and_daily_series(self):
        Subject.objects.create(user=self.target, name="Actual subject")
        AdminAuditLog.objects.create(
            actor=self.admin,
            actor_snapshot_id=self.admin.pk,
            actor_email_snapshot=self.admin.email,
            target_user_id=self.target.pk,
            target_email=self.target.email,
            action=AdminAuditLog.Action.USER_UPDATED,
            reason="Updated a profile.",
            details={"private_before_after_snapshot": {"email": "old@example.test"}},
        )
        self.authenticate(self.admin)
        response = self.client.get("/api/admin/dashboard/?days=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["period_days"], 7)
        self.assertEqual(response.data["stats"]["total"], User.objects.count())
        self.assertEqual(response.data["stats"]["subjects"], Subject.objects.count())
        self.assertEqual(len(response.data["registrations"]), 7)
        self.assertEqual(len(response.data["plan_usage"]), 7)
        self.assertNotIn("details", response.data["recent_actions"][0])

    def test_audit_entries_cannot_be_edited_and_api_has_no_mutation_route(self):
        self.authenticate(self.admin)
        self.client.post(f"/api/admin/users/{self.target.pk}/block/", {"reason": "Reason"}, format="json")
        entry = AdminAuditLog.objects.get(target_user_id=self.target.pk)
        entry.reason = "Tampered"
        with self.assertRaises(ValidationError):
            entry.save()
        self.assertEqual(self.client.patch(f"/api/admin/audit-log/{entry.pk}/", {"reason": "tamper"}, format="json").status_code, 404)

    def test_audit_log_filters_by_action_actor_target_email_and_date(self):
        old_event = AdminAuditLog.objects.create(
            actor=self.admin,
            actor_snapshot_id=self.admin.pk,
            actor_email_snapshot=self.admin.email,
            target_user_id=self.target.pk,
            target_email=self.target.email,
            action=AdminAuditLog.Action.USER_BLOCKED,
            reason="Earlier action",
        )
        matching = AdminAuditLog.objects.create(
            actor=self.admin,
            actor_snapshot_id=self.admin.pk,
            actor_email_snapshot=self.admin.email,
            target_user_id=self.target.pk,
            target_email=self.target.email,
            action=AdminAuditLog.Action.USER_UNBLOCKED,
            reason="Current action",
        )
        self.authenticate(self.admin)
        date = matching.created_at.date().isoformat()
        response = self.client.get(
            f"/api/admin/audit-log/?action=USER_UNBLOCKED&actor_id={self.admin.pk}&target_user_id={self.target.pk}&search=target&date_from={date}&date_to={date}&page_size=1"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], matching.pk)
        self.assertNotEqual(response.data["results"][0]["id"], old_event.pk)

    def test_authenticated_superuser_end_to_end_admin_lifecycle(self):
        login = self.client.post(
            "/api/v1/auth/login/",
            {"email": self.superuser.email, "password": "Root-strong-password-42"},
            format="json",
        )
        self.assertEqual(login.status_code, 200, login.data)
        admin_access = login.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_access}")

        self.assertEqual(self.client.get("/api/admin/access/").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/dashboard/?days=7").status_code, 200)
        users = self.client.get("/api/admin/users/?search=target@example.test&status=active&page=1&page_size=5")
        self.assertEqual(users.status_code, 200)
        self.assertEqual(users.data["count"], 1)
        self.assertEqual(users.data["results"][0]["id"], self.target.pk)
        self.assertEqual(self.client.get(f"/api/admin/users/{self.target.pk}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/admin/users/{self.target.pk}/activity/").status_code, 200)

        old_access, _ = self.bearer(self.target)
        blocked = self.client.post(
            f"/api/admin/users/{self.target.pk}/block/",
            {"reason": "Тестове блокування для перевірки сценарію."},
            format="json",
        )
        self.assertEqual(blocked.status_code, 200, blocked.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.client.credentials()
        blocked_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": self.target.email, "password": "Target-strong-password-42"},
            format="json",
        )
        self.assertEqual(blocked_login.status_code, 401)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_access}")
        unblocked = self.client.post(
            f"/api/admin/users/{self.target.pk}/unblock/",
            {"reason": "Тестове розблокування після перевірки."},
            format="json",
        )
        self.assertEqual(unblocked.status_code, 200, unblocked.data)

        target_id, target_email = self.target.pk, self.target.email
        deleted = self.client.delete(
            f"/api/admin/users/{target_id}/",
            {"confirmation_email": target_email, "reason": "Тестове остаточне видалення."},
            format="json",
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(User.objects.filter(pk=target_id).exists())
        audit = self.client.get(f"/api/admin/audit-log/?search={target_email}&page=1&page_size=10")
        self.assertEqual(audit.status_code, 200)
        self.assertGreaterEqual(audit.data["count"], 3)
        self.assertEqual(
            {entry["action"] for entry in audit.data["results"]},
            {"USER_BLOCKED", "USER_UNBLOCKED", "USER_DELETED"},
        )

        self.client.force_authenticate(user=self.regular)
        self.client.credentials()
        self.assertEqual(self.client.get("/api/admin/access/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/users/").status_code, 403)

    def test_admin_list_api_requires_its_specific_permission(self):
        limited = User.objects.create_user("limited@example.test", "Limited-strong-password-42", is_staff=True)
        limited.user_permissions.add(Permission.objects.get(content_type__app_label="accounts", codename="view_admin_dashboard"))
        self.authenticate(limited)
        self.assertEqual(self.client.get("/api/admin/access/").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/users/").status_code, 403)

    def test_account_activity_returns_counts_without_private_task_text(self):
        subject = Subject.objects.create(user=self.target, name="Private subject")
        from apps.tasks.models import Task

        Task.objects.create(user=self.target, subject=subject, title="Secret assignment title")
        self.authenticate(self.admin)
        response = self.client.get(f"/api/admin/users/{self.target.pk}/activity/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["subject_count"], 1)
        self.assertEqual(response.data["task_count"], 1)
        self.assertNotIn("Secret assignment title", str(response.data))

