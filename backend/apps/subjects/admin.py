from django.contrib import admin

from apps.subjects.models import Subject


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "teacher", "created_at", "updated_at")
    list_filter = ("created_at", "updated_at")
    search_fields = ("name", "teacher", "description", "user__email")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")
