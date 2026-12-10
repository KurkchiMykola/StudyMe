from django.contrib import admin

from apps.tasks.models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "subject",
        "status",
        "priority",
        "estimated_remaining_minutes",
        "deadline",
    )
    list_filter = ("status", "priority", "deadline", "created_at")
    search_fields = ("title", "description", "user__email", "subject__name")
    autocomplete_fields = ("user", "subject")
    readonly_fields = ("created_at", "updated_at", "actual_minutes_spent")
