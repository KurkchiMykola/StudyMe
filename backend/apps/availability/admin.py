from django.contrib import admin

from apps.availability.models import AvailabilityException, AvailabilityRule


@admin.register(AvailabilityRule)
class AvailabilityRuleAdmin(admin.ModelAdmin):
    list_display = ("user", "weekday", "start_time", "end_time", "is_active")
    list_filter = ("weekday", "is_active")
    search_fields = ("user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)


@admin.register(AvailabilityException)
class AvailabilityExceptionAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "start_time", "end_time", "type", "is_all_day", "description")
    list_filter = ("type", "is_all_day", "date")
    search_fields = ("user__email", "description")
    autocomplete_fields = ("user",)
