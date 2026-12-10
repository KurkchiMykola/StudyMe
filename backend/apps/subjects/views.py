from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.pagination import DefaultResultsPagination
from apps.subjects.models import Subject
from apps.subjects.serializers import SubjectSerializer
from apps.tasks.models import Task


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = DefaultResultsPagination
    filter_backends = (SearchFilter, OrderingFilter)
    search_fields = ("name", "teacher", "description")
    ordering_fields = ("name", "created_at", "updated_at")
    ordering = ("name", "id")

    def get_queryset(self):
        return Subject.objects.filter(user=self.request.user).annotate(
            task_count=Count("tasks", distinct=True),
            active_task_count=Count(
                "tasks",
                filter=~Q(tasks__status=Task.Status.ARCHIVED),
                distinct=True,
            ),
            completed_task_count=Count(
                "tasks",
                filter=Q(tasks__status=Task.Status.COMPLETED),
                distinct=True,
            ),
        )

    def perform_create(self, serializer):
        try:
            serializer.save(user=self.request.user)
        except IntegrityError as exc:
            raise ValidationError({"name": "Предмет із такою назвою вже існує."}) from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict) from exc

    def perform_update(self, serializer):
        try:
            serializer.save()
        except IntegrityError as exc:
            raise ValidationError({"name": "Предмет із такою назвою вже існує."}) from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict) from exc

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {"detail": "Неможливо видалити предмет, доки він містить завдання. Спершу перемістіть або видаліть їх."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
