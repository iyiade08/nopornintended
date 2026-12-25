import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from videos.models import Category, Performer, Video
from videos.serializers import CategorySerializer, PerformerSerializer

from .authentication import AdminDashboardTokenAuthentication
from .models import AdminDashboardSession
from .serializers import (
    AdminLoginSerializer,
    AdminVideoSummarySerializer,
    AdminVideoUploadSerializer,
)
from .throttles import AdminLoginThrottle


ADMIN_SESSION_TTL = timedelta(hours=8)


class AdminLoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AdminLoginThrottle]

    def post(self, request):
        serializer = AdminLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None or not user.is_active or not user.is_staff:
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        now = timezone.now()
        AdminDashboardSession.objects.filter(expires_at__lte=now).delete()
        token = secrets.token_urlsafe(32)
        expires_at = now + ADMIN_SESSION_TTL
        AdminDashboardSession.objects.create(
            user=user,
            token_digest=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            expires_at=expires_at,
        )
        return Response(
            {"token": token, "expires_at": expires_at.isoformat()},
            status=status.HTTP_200_OK,
        )


class AdminLogoutAPIView(APIView):
    authentication_classes = [AdminDashboardTokenAuthentication]
    permission_classes = [IsAdminUser]

    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminVideoDashboardAPIView(APIView):
    authentication_classes = [AdminDashboardTokenAuthentication]
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        videos = (
            Video.objects.select_related("category", "performer")
            .order_by("-created_at", "-pk")[:20]
        )
        return Response(
            {
                "categories": CategorySerializer(
                    Category.objects.filter(is_active=True).order_by("ordering", "name"),
                    many=True,
                ).data,
                "performers": PerformerSerializer(
                    Performer.objects.order_by("name"),
                    many=True,
                ).data,
                "videos": AdminVideoSummarySerializer(videos, many=True).data,
            }
        )

    def post(self, request):
        serializer = AdminVideoUploadSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        video = serializer.save()
        return Response(
            AdminVideoSummarySerializer(video).data,
            status=status.HTTP_201_CREATED,
        )
