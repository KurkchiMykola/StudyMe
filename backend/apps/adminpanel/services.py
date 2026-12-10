from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.accounts.services import delete_user_account
from apps.adminpanel.exceptions import AdminActionConflict
from apps.adminpanel.models import AdminAuditLog
from apps.adminpanel.permissions import ADMIN_PERMISSION_CODENAMES
from apps.planning.models import StudyPlan, StudySession
from apps.subjects.models import Subject
from apps.tasks.models import Task

User = get_user_model()


def build_admin_dashboard(days=30):
    now = timezone.now()
    today = timezone.localdate(now)
    start_date = today - timedelta(days=days - 1)
    end_date = today + timedelta(days=1)

    user_stats = User.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        blocked=Count("id", filter=Q(is_active=False)),
        administrators=Count("id", filter=Q(is_staff=True)),
    )
    user_stats["new_registrations_7_days"] = User.objects.filter(date_joined__gte=now - timedelta(days=7)).count()
    user_stats["subjects"] = Subject.objects.count()
    user_stats["tasks"] = Task.objects.count()
    user_stats["plans"] = StudyPlan.objects.count()

    registration_counts = {
        row["day"].isoformat(): row["count"]
        for row in User.objects.filter(date_joined__date__gte=start_date, date_joined__date__lt=end_date)
        .annotate(day=TruncDate("date_joined"))
        .values("day")
        .annotate(count=Count("id"))
    }
    plan_created_counts = {
        row["day"].isoformat(): row["count"]
        for row in StudyPlan.objects.filter(created_at__date__gte=start_date, created_at__date__lt=end_date)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
    }
    plan_activated_counts = {
        row["day"].isoformat(): row["count"]
        for row in StudyPlan.objects.filter(activated_at__date__gte=start_date, activated_at__date__lt=end_date)
        .annotate(day=TruncDate("activated_at"))
        .values("day")
        .annotate(count=Count("id"))
    }
    cumulative = User.objects.filter(date_joined__date__lt=start_date).count()
    registrations = []
    plan_usage = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        key = day.isoformat()
        new_users = registration_counts.get(key, 0)
        cumulative += new_users
        registrations.append({"date": key, "registrations": new_users, "cumulative_users": cumulative})
        plan_usage.append({
            "date": key,
            "created_plans": plan_created_counts.get(key, 0),
            "activated_plans": plan_activated_counts.get(key, 0),
        })

    plan_statuses = list(StudyPlan.objects.values("status").annotate(count=Count("id")).order_by("status"))
    recent_actions = list(AdminAuditLog.objects.select_related("actor").order_by("-created_at", "-id")[:8])
    return {
        "period_days": days,
        "start_date": start_date.isoformat(),
        "end_date": today.isoformat(),
        "stats": user_stats,
        "account_status": {"active": user_stats["active"], "blocked": user_stats["blocked"]},
        "registrations": registrations,
        "plan_usage": plan_usage,
        "plan_statuses": plan_statuses,
        "recent_actions": recent_actions,
    }


def build_user_activity(user_id):
    return {
        "subject_count": Subject.objects.filter(user_id=user_id).count(),
        "task_count": Task.objects.filter(user_id=user_id).count(),
        "completed_task_count": Task.objects.filter(user_id=user_id, status=Task.Status.COMPLETED).count(),
        "plan_count": StudyPlan.objects.filter(user_id=user_id).count(),
        "session_count": StudySession.objects.filter(user_id=user_id).count(),
        "actual_study_minutes": StudySession.objects.filter(
            user_id=user_id,
            status=StudySession.Status.COMPLETED,
        ).aggregate(total=Sum("actual_duration_minutes"))["total"] or 0,
    }


def _role_snapshot(user):
    direct_permissions = set(
        user.user_permissions.filter(
            content_type__app_label="accounts",
            codename__in=ADMIN_PERMISSION_CODENAMES,
        ).values_list("codename", flat=True)
    )
    group_permissions = set(
        Permission.objects.filter(
            group__user=user,
            content_type__app_label="accounts",
            codename__in=ADMIN_PERMISSION_CODENAMES,
        ).values_list("codename", flat=True)
    )
    return {
        "role": "superuser" if user.is_superuser else "admin" if user.is_staff else "user",
        "permissions": sorted(direct_permissions | group_permissions),
        "direct_permissions": sorted(direct_permissions),
        "group_permissions": sorted(group_permissions),
    }


def _write_audit(actor, target, action, reason="", details=None):
    return AdminAuditLog.objects.create(
        actor=actor,
        actor_snapshot_id=actor.pk if actor else None,
        actor_email_snapshot=actor.email if actor else "",
        target_user_id=target.pk if not isinstance(target, dict) else target["id"],
        target_email=target.email if not isinstance(target, dict) else target["email"],
        action=action,
        reason=reason,
        details=details or {},
    )


def update_user(actor, user_id, changes, reason=""):
    with transaction.atomic():
        target = User.objects.select_for_update().get(pk=user_id)
        _ensure_target_manageable(actor, target)
        old_values = {field: getattr(target, field) for field in changes}
        changed = {field: value for field, value in changes.items() if old_values[field] != value}
        if changed:
            for field, value in changed.items():
                setattr(target, field, value)
            target.save(update_fields=tuple(changed))
        _write_audit(actor, target, AdminAuditLog.Action.USER_UPDATED, reason, {
            "before": old_values,
            "after": {field: getattr(target, field) for field in old_values},
            "changed_fields": sorted(changed),
        })
        return target


def block_user(actor, user_id, reason):
    with transaction.atomic():
        superusers = _lock_superuser_accounts()
        User.objects.select_for_update().get(pk=actor.pk)
        target = User.objects.select_for_update().get(pk=user_id)
        _ensure_target_manageable(actor, target)
        if target.pk == actor.pk:
            raise AdminActionConflict("Не можна заблокувати власний обліковий запис.")
        if target.is_superuser and sum(user.is_active for user in superusers) <= 1:
            raise AdminActionConflict("Не можна заблокувати останнього активного суперкористувача.")
        if not target.is_active:
            raise AdminActionConflict("Обліковий запис уже заблокований.")
        target.is_active = False
        target.auth_version += 1
        target.save(update_fields=("is_active", "auth_version"))
        from apps.accounts.services import blacklist_user_refresh_tokens

        blacklist_user_refresh_tokens(target)
        _write_audit(actor, target, AdminAuditLog.Action.USER_BLOCKED, reason)
        return target


def unblock_user(actor, user_id, reason=""):
    with transaction.atomic():
        User.objects.select_for_update().get(pk=actor.pk)
        target = User.objects.select_for_update().get(pk=user_id)
        _ensure_target_manageable(actor, target)
        if not target.is_active:
            target.is_active = True
            target.save(update_fields=("is_active",))
        else:
            raise AdminActionConflict("Обліковий запис уже активний.")
        _write_audit(actor, target, AdminAuditLog.Action.USER_UNBLOCKED, reason)
        return target


def delete_user(actor, user_id, confirmation_email, reason):
    with transaction.atomic():
        superusers = _lock_superuser_accounts()
        User.objects.select_for_update().get(pk=actor.pk)
        target = User.objects.select_for_update().get(pk=user_id)
        _ensure_target_manageable(actor, target)
        if target.pk == actor.pk:
            raise AdminActionConflict("Не можна видалити власний обліковий запис з адмінпанелі.")
        if target.email.casefold() != confirmation_email.strip().casefold():
            raise AdminActionConflict("Email для підтвердження не збігається з email цільового користувача.")
        if target.is_superuser and len(superusers) <= 1:
            raise AdminActionConflict("Не можна видалити останнього суперкористувача.")
        snapshot = {"id": target.pk, "email": target.email}
        _write_audit(actor, snapshot, AdminAuditLog.Action.USER_DELETED, reason, {"deleted_user_id": target.pk})
        delete_user_account(target)


def change_user_role(actor, user_id, role, permissions, reason):
    with transaction.atomic():
        superusers = _lock_superuser_accounts()
        User.objects.select_for_update().get(pk=actor.pk)
        target = User.objects.select_for_update().get(pk=user_id)
        if not actor.is_superuser:
            raise AdminActionConflict("Змінювати адміністративні ролі може лише суперкористувач.")
        if target.pk == actor.pk:
            raise AdminActionConflict("Не можна змінювати власну адміністративну роль.")
        old_role = _role_snapshot(target)
        if target.is_superuser and role != "superuser" and len(superusers) <= 1:
            raise AdminActionConflict("Не можна забрати права останнього суперкористувача.")

        target.groups.clear()
        if role == "user":
            target.is_staff = False
            target.is_superuser = False
            target.user_permissions.clear()
        elif role == "admin":
            target.is_staff = True
            target.is_superuser = False
            permission_rows = Permission.objects.filter(
                content_type__app_label="accounts",
                codename__in=permissions,
            )
            if permission_rows.count() != len(permissions):
                raise AdminActionConflict("Один із адміністративних permissions не знайдено.")
            target.user_permissions.set(permission_rows)
        else:
            target.is_staff = True
            target.is_superuser = True
            target.user_permissions.clear()
        target.save(update_fields=("is_staff", "is_superuser"))
        new_role = _role_snapshot(target)
        _write_audit(actor, target, AdminAuditLog.Action.USER_ROLE_CHANGED, reason, {"before": old_role, "after": new_role})
        return target


def _ensure_target_manageable(actor, target):
    if not actor.is_superuser and target.is_superuser:
        raise AdminActionConflict("Звичайний адміністратор не може керувати обліковим записом суперкористувача.")


def _lock_superuser_accounts():
    """Serialize concurrent removals/demotions of the system's superusers."""
    return list(User.objects.select_for_update().filter(is_superuser=True).order_by("pk"))
