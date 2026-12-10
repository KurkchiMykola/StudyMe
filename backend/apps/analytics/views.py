from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.analytics.services import build_activity_report, build_dashboard_summary


@api_view(("GET",))
@permission_classes((IsAuthenticated,))
def dashboard_summary(request):
    return Response(build_dashboard_summary(request.user))


@api_view(("GET",))
@permission_classes((IsAuthenticated,))
def activity_report(request):
    raw_days = request.query_params.get("days", "7")
    try:
        days = int(raw_days)
    except (TypeError, ValueError) as exc:
        raise ValidationError({"days": "Вкажіть 7, 30 або 90 днів."}) from exc
    if days not in (7, 30, 90):
        raise ValidationError({"days": "Вкажіть 7, 30 або 90 днів."})
    return Response(build_activity_report(request.user, days))
