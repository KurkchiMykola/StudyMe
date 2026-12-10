from rest_framework.routers import DefaultRouter

from apps.availability.views import AvailabilityExceptionViewSet, AvailabilityRuleViewSet, availability_slots
from apps.subjects.views import SubjectViewSet
from apps.tasks.views import TaskViewSet
from apps.planning.views import StudyPlanViewSet, StudySessionViewSet
from django.urls import include, path

router = DefaultRouter()
router.register("subjects", SubjectViewSet, basename="subject")
router.register("tasks", TaskViewSet, basename="task")
router.register("availability/rules", AvailabilityRuleViewSet, basename="availability-rule")
router.register("availability/exceptions", AvailabilityExceptionViewSet, basename="availability-exception")
router.register("plans", StudyPlanViewSet, basename="plan")
router.register("sessions", StudySessionViewSet, basename="study-session")

urlpatterns = [
    path("availability/slots/", availability_slots, name="availability-slots"),
    path("analytics/", include("apps.analytics.urls")),
    *router.urls,
]
