from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import UserProfile

User = get_user_model()
REFRESH_COOKIE_NAME = "studyme_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth/"


def ensure_user_profile(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def issue_token_pair(user):
    refresh = RefreshToken.for_user(user)
    refresh["auth_version"] = user.auth_version
    return {"access": str(refresh.access_token)}, str(refresh)


def set_refresh_cookie(response, token):
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path=REFRESH_COOKIE_PATH,
    )
    return response


def clear_refresh_cookie(response):
    response.delete_cookie(REFRESH_COOKIE_NAME, path=REFRESH_COOKIE_PATH, samesite="Lax")
    return response


def refresh_access_token(raw_refresh):
    # Refresh tokens are cookie-only, but still validate the live account state
    # and credential version before asking Simple JWT to rotate the token.
    token = RefreshToken(raw_refresh)
    user_id = token.get(api_settings.USER_ID_CLAIM)
    if user_id is None:
        raise TokenError("Refresh token has no user identifier")
    user = User.objects.filter(**{api_settings.USER_ID_FIELD: user_id}).first()
    if user is None or not user.is_active:
        raise TokenError("Refresh token belongs to an inactive or missing account")
    if token.get("auth_version", 0) != user.auth_version:
        raise TokenError("Refresh token has been revoked")

    serializer = TokenRefreshSerializer(data={"refresh": raw_refresh})
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    return {"access": data["access"]}, data.get("refresh", raw_refresh)


def blacklist_refresh_token(raw_refresh):
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        # Logout remains idempotent for absent, expired, or malformed cookies.
        return


@transaction.atomic
def blacklist_user_refresh_tokens(user):
    outstanding = OutstandingToken.objects.filter(user=user)
    for token in outstanding:
        BlacklistedToken.objects.get_or_create(token=token)


def authenticate_email(request, email, password):
    from django.contrib.auth import authenticate

    return authenticate(request, email=email.strip().lower(), password=password)


@transaction.atomic
def delete_user_account(user):
    """Permanently remove an account and its owner-scoped records in dependency order."""
    from apps.availability.models import AvailabilityException, AvailabilityRule
    from apps.planning.models import StudyPlan, StudySession
    from apps.subjects.models import Subject
    from apps.tasks.models import Task

    User.objects.select_for_update().get(pk=user.pk)
    StudySession.objects.filter(user_id=user.pk).delete()
    StudyPlan.objects.filter(user_id=user.pk).delete()
    Task.objects.filter(user_id=user.pk).delete()
    Subject.objects.filter(user_id=user.pk).delete()
    AvailabilityException.objects.filter(user_id=user.pk).delete()
    AvailabilityRule.objects.filter(user_id=user.pk).delete()
    blacklist_user_refresh_tokens(user)
    user.delete()
