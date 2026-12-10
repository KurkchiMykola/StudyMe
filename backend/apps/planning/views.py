from django.db.models import Count
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.planning.models import StudyPlan, StudySession, active_calendar_sessions
from apps.planning.serializers import (
    CalendarEventSerializer,
    CalendarRangeSerializer,
    PlanOptimizationRequestSerializer,
    SessionCompletionSerializer,
    SessionListFilterSerializer,
    StudyPlanDetailSerializer,
    StudyPlanListSerializer,
    StudySessionSerializer,
)
from apps.planning.services import (
    activate_study_plan,
    archive_study_plan,
    create_optimized_plan,
    delete_draft_plan,
)
from apps.planning.session_services import cancel_study_session, complete_study_session
from apps.common.pagination import DefaultResultsPagination


class StudyPlanViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = (IsAuthenticated,)
    pagination_class = DefaultResultsPagination
    serializer_class = StudyPlanDetailSerializer

    def get_queryset(self):
        return StudyPlan.objects.filter(user=self.request.user).annotate(
            session_count=Count("sessions")
        ).prefetch_related("sessions__task").order_by("-created_at", "-id")

    def get_serializer_class(self):
        if self.action == "list":
            return StudyPlanListSerializer
        return StudyPlanDetailSerializer

    @action(detail=False, methods=("post",), url_path="optimize")
    def optimize_plan(self, request):
        serializer = PlanOptimizationRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        plan = create_optimized_plan(
            request.user,
            start_date=serializer.validated_data["start_date"],
            end_date=serializer.validated_data["end_date"],
            settings=serializer.validated_data["optimization_settings"],
        )
        return Response(StudyPlanDetailSerializer(plan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",), url_path="activate")
    def activate(self, request, pk=None):
        plan = self.get_object()
        plan = activate_study_plan(request.user, plan.pk)
        return Response(StudyPlanDetailSerializer(plan).data)

    @action(detail=True, methods=("post",), url_path="archive")
    def archive(self, request, pk=None):
        plan = self.get_object()
        plan = archive_study_plan(request.user, plan.pk)
        return Response(StudyPlanDetailSerializer(plan).data)

    def destroy(self, request, *args, **kwargs):
        plan = self.get_object()
        delete_draft_plan(request.user, plan.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudySessionViewSet(viewsets.ModelViewSet):
    permission_classes = (IsAuthenticated,)
    serializer_class = StudySessionSerializer
    pagination_class = DefaultResultsPagination
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        return StudySession.objects.filter(user=self.request.user).select_related(
            "task__subject", "plan"
        ).order_by("start_at", "id")

    def list(self, request, *args, **kwargs):
        filters = SessionListFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        queryset = self.get_queryset()
        if "start" in values:
            queryset = queryset.filter(start_at__lt=values["end"], end_at__gt=values["start"])
        if "task" in values:
            queryset = queryset.filter(task_id=values["task"])
        if "status" in values:
            queryset = queryset.filter(status=values["status"])
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=("post",), url_path="complete")
    def complete(self, request, pk=None):
        session = self.get_object()
        body = SessionCompletionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        session = complete_study_session(
            request.user,
            session.pk,
            body.validated_data["actual_duration_minutes"],
        )
        return Response(self.get_serializer(session).data)

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel(self, request, pk=None):
        session = self.get_object()
        session = cancel_study_session(request.user, session.pk)
        return Response(self.get_serializer(session).data)

    def destroy(self, request, *args, **kwargs):
        session = self.get_object()
        cancel_study_session(request.user, session.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(("GET",))
@permission_classes((IsAuthenticated,))
def calendar_events(request):
    params = CalendarRangeSerializer(data=request.query_params)
    params.is_valid(raise_exception=True)
    start, end = params.validated_data["start"], params.validated_data["end"]
    sessions = active_calendar_sessions(request.user).filter(
        start_at__lt=end,
        end_at__gt=start,
    ).select_related("task__subject", "plan").order_by("start_at", "id")
    return Response(CalendarEventSerializer(sessions, many=True).data)
