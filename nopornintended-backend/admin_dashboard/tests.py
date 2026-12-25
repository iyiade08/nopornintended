import hashlib
import tempfile
from pathlib import Path
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from videos.models import Category, Performer, Video

from .models import AdminDashboardSession


class AdminDashboardAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

        self.client = APIClient()
        self.staff = get_user_model().objects.create_user(
            username="uploader",
            password="a-long-test-password",
            is_staff=True,
        )
        self.category = Category.objects.create(name="Featured")
        self.performer = Performer.objects.create(name="Test performer")

    def login(self):
        response = self.client.post(
            "/api/admin/login/",
            {"username": "uploader", "password": "a-long-test-password"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['token']}")
        return response.data["token"]

    def test_dashboard_endpoints_require_staff_authentication(self):
        self.assertEqual(self.client.get("/api/admin/videos/").status_code, 401)
        response = self.client.post(
            "/api/admin/videos/",
            {"title": "Unauthorized"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(Video.objects.exists())

    def test_login_rejects_non_staff_and_bad_passwords(self):
        non_staff = get_user_model().objects.create_user(
            username="visitor",
            password="a-long-test-password",
        )
        for username, password in [
            ("visitor", "a-long-test-password"),
            ("uploader", "wrong-password"),
        ]:
            with self.subTest(username=username):
                response = self.client.post(
                    "/api/admin/login/",
                    {"username": username, "password": password},
                    format="json",
                )
                self.assertEqual(response.status_code, 401)
        self.assertFalse(AdminDashboardSession.objects.filter(user=non_staff).exists())

    def test_login_issues_hashed_session_and_logout_revokes_it(self):
        token = self.login()
        session = AdminDashboardSession.objects.get(user=self.staff)
        self.assertEqual(
            session.token_digest,
            hashlib.sha256(token.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(self.client.get("/api/admin/videos/").status_code, 200)

        self.assertEqual(self.client.post("/api/admin/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/admin/videos/").status_code, 401)

    def test_expired_session_is_rejected(self):
        self.login()
        AdminDashboardSession.objects.filter(user=self.staff).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        self.assertEqual(self.client.get("/api/admin/videos/").status_code, 401)

    def test_dashboard_lists_active_categories_and_recent_videos(self):
        Category.objects.create(name="Hidden", is_active=False)
        Video.objects.create(
            title="Unpublished clip",
            video_url="https://example.com/video.mp4",
            is_published=False,
        )
        self.login()

        response = self.client.get("/api/admin/videos/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["name"] for item in response.data["categories"]], ["Featured"])
        self.assertEqual(len(response.data["videos"]), 1)
        self.assertFalse(response.data["videos"][0]["is_published"])

    def test_staff_can_upload_video_to_configured_storage(self):
        self.login()
        upload = SimpleUploadedFile(
            "sample.mp4",
            b"video-content",
            content_type="video/mp4",
        )

        response = self.client.post(
            "/api/admin/videos/",
            {
                "title": "Uploaded clip",
                "description": "A short test upload.",
                "category": str(self.category.pk),
                "performer": str(self.performer.pk),
                "video_file": upload,
                "duration": "1:20",
                "is_published": "true",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        video = Video.objects.get(title="Uploaded clip")
        self.assertEqual(video.category, self.category)
        self.assertEqual(video.performer, self.performer)
        self.assertEqual(video.duration_seconds, 80)
        self.assertTrue(video.is_published)
        self.assertTrue(Path(self.media_directory.name, video.video_file.name).is_file())

    def test_upload_requires_exactly_one_video_source_and_valid_duration(self):
        self.login()
        cases = [
            ({"title": "No source"}, "video_file"),
            (
                {
                    "title": "Two sources",
                    "video_file": SimpleUploadedFile("clip.mp4", b"video"),
                    "video_url": "https://example.com/clip.mp4",
                },
                "video_file",
            ),
            (
                {
                    "title": "Bad duration",
                    "video_url": "https://example.com/clip.mp4",
                    "duration": "5:70",
                },
                "duration",
            ),
        ]
        for payload, field in cases:
            with self.subTest(field=field, title=payload["title"]):
                response = self.client.post(
                    "/api/admin/videos/",
                    payload,
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertFalse(Video.objects.exists())

    def test_staff_can_add_hosted_video_without_uploading_a_file(self):
        self.login()

        response = self.client.post(
            "/api/admin/videos/",
            {
                "title": "Hosted clip",
                "video_url": "https://streamtape.com/e/example",
                "is_published": "false",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        video = Video.objects.get(title="Hosted clip")
        self.assertEqual(video.video_url, "https://streamtape.com/e/example")
        self.assertFalse(video.is_published)
