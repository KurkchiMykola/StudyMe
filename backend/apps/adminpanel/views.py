from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.adminpanel.models import AdminAuditLog
from apps.adminpanel.permissions import HasAdminPermission
from apps.adminpanel.serializers import (
    AdminAccessSerializer,
    AdminDashboardAuditSerializer,
    AdminAuditLogSerializer,
    AdminAuditQuerySerializer,
    AdminBlockSerializer,
    AdminDeleteSerializer,
    AdminPeriodSerializer,
    AdminRoleSerializer,
    AdminUnblockSerializer,
    AdminUserActivitySerializer,
    AdminUserDetailSerializer,
    AdminUserListQuerySerializer,
    AdminUserListSerializer,
    AdminUserUpdateSerializer,
)
from apps.adminpanel.services import (
    block_user,
    build_admin_dashboard,
    build_user_activity,
    change_user_role,
    delete_user,
    unblock_user,
    update_user,
)

User = get_user_model()


class AdminPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AdminAPIView(APIView):
    permission_classes = (IsAuthenticated, HasAdminPermission)


class AdminAccessView(AdminAPIView):
    def get(self, request):
        return Response(AdminAccessSerializer(request.user).data)


class AdminDashboardView(AdminAPIView):
    admin_permission = "view_admin_dashboard"

    def get(self, request):
        query = AdminPeriodSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = build_admin_dashboard(query.validated_data["days"])
        data["recent_actions"] = AdminDashboardAuditSerializer(data["recent_actions"], many=True).data
        return Response(data)


class AdminUserListView(AdminAPIView):
    admin_permission = "view_users"

    def get(self, request):
        query = AdminUserListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        values = query.validated_data
        users = User.objects.all()
        if values.get("status") == "active":
            users = users.filter(is_active=True)
        elif values.get("status") == "blocked":
            users = users.filter(is_active=False)
        role = values.get("role")
        if role == "user":
            users = users.filter(is_staff=False, is_superuser=False)
        elif role == "admin":
            users = users.filter(is_staff=True, is_superuser=False)
        elif role == "superuser":
            users = users.filter(is_superuser=True)
        if values.get("date_from"):
            users = users.filter(date_joined__date__gte=values["date_from"])
        if values.get("date_to"):
            users = users.filter(date_joined__date__lte=values["date_to"])
        search = values.get("search", "").strip()
        if search:
            user_search = Q(email__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search)
            if search.isdecimal():
                user_search |= Q(pk=int(search))
            users = users.filter(user_search)
        users = users.order_by(values["ordering"], "id")
        paginator = AdminPagination()
        page = paginator.paginate_queryset(users, request, view=self)
        return paginator.get_paginated_response(AdminUserListSerializer(page, many=True).data)


class AdminUserDetailView(AdminAPIView):
    permission_by_method = {"GET": "view_users", "PATCH": "manage_users", "DELETE": "delete_users"}

    def get(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        return Response(AdminUserDetailSerializer(target).data)

    def patch(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminUserUpdateSerializer(target, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_user(
            request.user,
            target.pk,
            {key: value for key, value in serializer.validated_data.items() if key != "reason"},
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(AdminUserDetailSerializer(updated).data)

    def delete(self, request, user_id):
        serializer = AdminDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            delete_user(
                request.user,
                user_id,
                confirmation_email=serializer.validated_data["confirmation_email"],
                reason=serializer.validated_data["reason"],
            )
        except User.DoesNotExist as exc:
            from django.http import Http404

            raise Http404 from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminUserActivityView(AdminAPIView):
    admin_permission = "view_users"

    def get(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        return Response(AdminUserActivitySerializer(build_user_activity(target.pk)).data)


class AdminUserBlockView(AdminAPIView):
    admin_permission = "block_users"

    def post(self, request, user_id):
        get_object_or_404(User, pk=user_id)
        serializer = AdminBlockSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = block_user(request.user, user_id, serializer.validated_data["reason"])
        return Response(AdminUserDetailSerializer(target).data)


class AdminUserUnblockView(AdminAPIView):
    admin_permission = "block_users"

    def post(self, request, user_id):
        get_object_or_404(User, pk=user_id)
        serializer = AdminUnblockSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = unblock_user(request.user, user_id, serializer.validated_data.get("reason", ""))
        return Response(AdminUserDetailSerializer(target).data)


class AdminUserRoleView(AdminAPIView):
    admin_permission = "manage_admin_roles"
    superuser_only = True

    def post(self, request, user_id):
        get_object_or_404(User, pk=user_id)
        serializer = AdminRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = change_user_role(
            request.user,
            user_id,
            serializer.validated_data["role"],
            serializer.validated_data.get("permissions", []),
            serializer.validated_data["reason"],
        )
        return Response(AdminUserDetailSerializer(target).data)


class AdminAuditLogView(AdminAPIView):
    admin_permission = "view_audit_logs"

    def get(self, request):
        query = AdminAuditQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        values = query.validated_data
        entries = AdminAuditLog.objects.select_related("actor").all()
        if values.get("action"):
            entries = entries.filter(action=values["action"])
        if values.get("actor_id"):
            entries = entries.filter(actor_snapshot_id=values["actor_id"])
        if values.get("target_user_id"):
            entries = entries.filter(target_user_id=values["target_user_id"])
        if values.get("search"):
            entries = entries.filter(target_email__icontains=values["search"].strip())
        if values.get("date_from"):
            entries = entries.filter(created_at__date__gte=values["date_from"])
        if values.get("date_to"):
            entries = entries.filter(created_at__date__lte=values["date_to"])
        paginator = AdminPagination()
        page = paginator.paginate_queryset(entries, request, view=self)
        return paginator.get_paginated_response(AdminAuditLogSerializer(page, many=True).data)

