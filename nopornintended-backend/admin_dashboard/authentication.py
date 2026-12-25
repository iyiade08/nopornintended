import hashlib

from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import AdminDashboardSession


class AdminDashboardTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        authorization = get_authorization_header(request).split()
        if not authorization:
            return None
        if authorization[0].lower() != b"bearer":
            return None
        if len(authorization) != 2:
            raise AuthenticationFailed("Invalid admin session token.")

        try:
            token = authorization[1].decode("ascii")
        except UnicodeDecodeError as error:
            raise AuthenticationFailed("Invalid admin session token.") from error

        token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        session = (
            AdminDashboardSession.objects.select_related("user")
            .filter(
                token_digest=token_digest,
                expires_at__gt=timezone.now(),
                user__is_active=True,
                user__is_staff=True,
            )
            .first()
        )
        if session is None:
            raise AuthenticationFailed("Admin session is invalid or has expired.")
        return session.user, session

    def authenticate_header(self, request):
        return "Bearer"
