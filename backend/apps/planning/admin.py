from django.contrib import admin

from apps.planning.models import StudyPlan, StudySession


@admin.register(StudyPlan)
class StudyPlanAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "start_date",
        "end_date",
        "status",
        "optimizer_status",
        "objective_value",
        "created_at",
        "activated_at",
    )
    list_filter = ("status", "optimizer_status", "start_date", "created_at")
    search_fields = ("user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "activated_at")


@admin.register(StudySession)
class StudySessionAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "task",
        "plan",
        "start_at",
        "end_at",
        "actual_duration_minutes",
        "status",
        "source",
    )
    list_filter = ("status", "source", "start_at", "created_at")
    search_fields = ("user__email", "task__title", "notes")
    autocomplete_fields = ("user", "task", "plan")
    readonly_fields = ("created_at", "updated_at")
