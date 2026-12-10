from django.urls import path

from apps.analytics.views import activity_report, dashboard_summary


urlpatterns = [
    path("dashboard/", dashboard_summary, name="analytics-dashboard"),
    path("activity/", activity_report, name="analytics-activity"),
]
