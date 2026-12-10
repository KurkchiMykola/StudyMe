from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError

from apps.accounts.serializers import (
    ChangePasswordSerializer,
    CurrentUserSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegistrationSerializer,
)
from apps.accounts.services import (
    REFRESH_COOKIE_NAME,
    authenticate_email,
    blacklist_refresh_token,
    blacklist_user_refresh_tokens,
    clear_refresh_cookie,
    delete_user_account,
    ensure_user_profile,
    issue_token_pair,
    refresh_access_token,
    set_refresh_cookie,
)

@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
        except IntegrityError:
            return Response(
                {"email": ["Користувач із цією електронною поштою вже існує."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        body, refresh = issue_token_pair(user)
        body["user"] = CurrentUserSerializer(user).data
        return set_refresh_cookie(Response(body, status=status.HTTP_201_CREATED), refresh)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_email(request, serializer.validated_data["email"], serializer.validated_data["password"])
        if user is None:
            return Response(
                {"detail": "Неправильна електронна пошта або пароль."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        ensure_user_profile(user)
        body, refresh = issue_token_pair(user)
        body["user"] = CurrentUserSerializer(user).data
        return set_refresh_cookie(Response(body), refresh)


@method_decorator(csrf_protect, name="dispatch")
class RefreshTokenView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        raw_refresh = request.COOKIES.get(REFRESH_COOKIE_NAME)
        if not raw_refresh:
            return Response({"detail": "Refresh token відсутній або завершився."}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            body, rotated_refresh = refresh_access_token(raw_refresh)
        except (ValidationError, TokenError):
            response = Response({"detail": "Refresh token недійсний або завершився."}, status=status.HTTP_401_UNAUTHORIZED)
            clear_refresh_cookie(response)
            return response
        return set_refresh_cookie(Response(body), rotated_refresh)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        blacklist_refresh_token(request.COOKIES.get(REFRESH_COOKIE_NAME))
        return clear_refresh_cookie(Response(status=status.HTTP_204_NO_CONTENT))


class ProfileView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        ensure_user_profile(request.user)
        return Response(CurrentUserSerializer(request.user).data)

    def patch(self, request):
        profile = ensure_user_profile(request.user)
        serializer = ProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={"request": request, "profile": profile},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(CurrentUserSerializer(user).data)


@method_decorator(csrf_protect, name="dispatch")
class ChangePasswordView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if not user.check_password(serializer.validated_data["current_password"]):
                raise ValidationError({"current_password": "Поточний пароль неправильний."})
            user.set_password(serializer.validated_data["new_password"])
            user.auth_version += 1
            user.save(update_fields=("password", "auth_version"))
            blacklist_user_refresh_tokens(user)
        response = Response({"detail": "Пароль змінено. Увійдіть знову."})
        return clear_refresh_cookie(response)


@method_decorator(csrf_protect, name="dispatch")
class DeleteAccountView(APIView):
    permission_classes = (IsAuthenticated,)

    def delete(self, request):
        password = request.data.get("password", "")
        if not isinstance(password, str) or not request.user.check_password(password):
            return Response({"password": ["Введіть правильний пароль для підтвердження видалення."]}, status=status.HTTP_400_BAD_REQUEST)
        delete_user_account(request.user)
        return clear_refresh_cookie(Response(status=status.HTTP_204_NO_CONTENT))
