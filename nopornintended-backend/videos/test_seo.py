import json
from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree

from django.test import TestCase, override_settings

from .models import Category, Video


FRONTEND_SHELL = """<!doctype html>
<html lang="en">
  <head>
    <meta name="description" content="Default description">
    <meta name="robots" content="index,follow">
    <link rel="canonical" href="https://www.nopornintended.com/">
    <meta property="og:site_name" content="nopornintended">
    <meta property="og:title" content="Default title">
    <meta property="og:description" content="Default description">
    <meta property="og:type" content="website">
    <meta property="og:url" content="https://www.nopornintended.com/">
    <meta name="twitter:card" content="summary">
    <meta name="twitter:title" content="Default title">
    <meta name="twitter:description" content="Default description">
    <script type="application/ld+json" id="structured-data">{}</script>
  </head>
  <body><div id="root"></div></body>
</html>"""


@override_settings(FRONTEND_URL="https://www.nopornintended.com")
class SEOPageTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name="Featured",
            description="A hand-picked collection.",
        )
        self.video = Video.objects.create(
            title="Sample <film>",
            description="A description with & characters.",
            category=self.category,
            thumbnail="thumbnails/sample.jpg",
            video_url="https://myupload.us/embed/Abc123",
            duration="9:59",
        )

    def _frontend_response(self):
        return BytesIO(FRONTEND_SHELL.encode("utf-8"))

    @patch("videos.seo.urlopen")
    def test_video_page_injects_safe_metadata_and_schema(self, mock_urlopen):
        mock_urlopen.return_value = self._frontend_response()

        response = self.client.get(f"/seo/videos/{self.video.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/html; charset=utf-8")
        self.assertIn(
            "<title>Sample &lt;film&gt; | nopornintended</title>",
            response.content.decode(),
        )
        self.assertIn(
            'content="A description with &amp; characters."',
            response.content.decode(),
        )
        self.assertIn(
            'href="https://www.nopornintended.com/videos/sample-film"',
            response.content.decode(),
        )
        self.assertIn('<div id="root"></div>', response.content.decode())
        self.assertEqual(
            response["Cache-Control"],
            "public, s-maxage=300, stale-while-revalidate=600",
        )

        schema_text = response.content.decode().split(
            '<script type="application/ld+json" id="structured-data">',
            1,
        )[1].split("</script>", 1)[0]
        schema = json.loads(schema_text)
        self.assertEqual(schema["@type"], "VideoObject")
        self.assertEqual(schema["name"], "Sample <film>")
        self.assertEqual(schema["duration"], "PT9M59S")
        self.assertEqual(
            schema["embedUrl"],
            "https://myupload.us/embed/Abc123",
        )
        mock_urlopen.assert_called_once()

    @patch("videos.seo.urlopen")
    def test_video_without_thumbnail_uses_webpage_schema(self, mock_urlopen):
        video = Video.objects.create(
            title="Video without thumbnail",
            video_url="https://example.com/watch",
        )
        mock_urlopen.return_value = self._frontend_response()

        response = self.client.get(f"/seo/videos/{video.slug}/")

        schema_text = response.content.decode().split(
            '<script type="application/ld+json" id="structured-data">',
            1,
        )[1].split("</script>", 1)[0]
        schema = json.loads(schema_text)
        self.assertEqual(schema["@type"], "WebPage")
        self.assertNotIn("thumbnailUrl", schema)

    @patch("videos.seo.urlopen")
    def test_unpublished_video_has_no_seo_page_or_shell_request(self, mock_urlopen):
        hidden = Video.objects.create(
            title="Private film",
            is_published=False,
        )

        response = self.client.get(f"/seo/videos/{hidden.slug}/")

        self.assertEqual(response.status_code, 404)
        mock_urlopen.assert_not_called()

    @patch("videos.seo.urlopen", side_effect=TimeoutError("Frontend unavailable"))
    def test_frontend_shell_failure_returns_service_unavailable(self, mock_urlopen):
        with self.assertLogs("videos.seo", level="ERROR") as captured:
            response = self.client.get(f"/seo/videos/{self.video.slug}/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.content,
            b"The page is temporarily unavailable.",
        )
        self.assertIn(
            "Unable to load the frontend shell",
            captured.output[0],
        )
        mock_urlopen.assert_called_once()

    @patch("videos.seo.urlopen")
    def test_legacy_video_url_redirects_to_slug_url(self, mock_urlopen):
        response = self.client.get(f"/seo/legacy-videos/{self.video.pk}/")

        self.assertEqual(response.status_code, 301)
        self.assertEqual(
            response["Location"],
            f"https://www.nopornintended.com/videos/{self.video.slug}",
        )
        mock_urlopen.assert_not_called()

    @patch("videos.seo.urlopen")
    def test_category_page_has_collection_metadata(self, mock_urlopen):
        mock_urlopen.return_value = self._frontend_response()

        response = self.client.get(f"/seo/categories/{self.category.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            f'https://www.nopornintended.com/categories/{self.category.slug}',
            response.content.decode(),
        )
        thumbnail_url = self.video.thumbnail.url
        if not urlsplit(thumbnail_url).scheme:
            thumbnail_url = (
                f"https://www.nopornintended.com/{thumbnail_url.lstrip('/')}"
            )
        self.assertIn(f'content="{thumbnail_url}"', response.content.decode())
        schema_text = response.content.decode().split(
            '<script type="application/ld+json" id="structured-data">',
            1,
        )[1].split("</script>", 1)[0]
        schema = json.loads(schema_text)
        self.assertEqual(schema["@type"], "CollectionPage")
        self.assertEqual(
            schema["mainEntity"]["itemListElement"][0]["url"],
            f"https://www.nopornintended.com/videos/{self.video.slug}",
        )

    @patch("videos.seo.urlopen")
    def test_empty_category_is_available_but_not_indexable(self, mock_urlopen):
        empty = Category.objects.create(name="Empty")
        mock_urlopen.return_value = self._frontend_response()

        response = self.client.get(f"/seo/categories/{empty.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            '<meta name="robots" content="noindex,follow" />',
            response.content.decode(),
        )

    def test_sitemap_includes_only_published_video_and_active_categories(self):
        hidden_category = Category.objects.create(
            name="Hidden category",
            is_active=False,
        )
        unpublished = Video.objects.create(
            title="Private film",
            category=hidden_category,
            is_published=False,
        )

        response = self.client.get("/seo/sitemap.xml")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/xml; charset=utf-8")
        root = ElementTree.fromstring(response.content)
        locations = {
            node.text
            for node in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        }
        self.assertIn(
            f"https://www.nopornintended.com/videos/{self.video.slug}",
            locations,
        )
        self.assertIn(
            f"https://www.nopornintended.com/categories/{self.category.slug}",
            locations,
        )
        self.assertNotIn(
            f"https://www.nopornintended.com/videos/{unpublished.slug}",
            locations,
        )
        self.assertNotIn(
            f"https://www.nopornintended.com/categories/{hidden_category.slug}",
            locations,
        )
