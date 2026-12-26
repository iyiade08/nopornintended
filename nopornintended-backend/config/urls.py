from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from videos.seo import category_page, legacy_video_page, sitemap, video_page


def api_root(request):
    return JsonResponse(
        {
            "name": "nopornintended API",
            "endpoints": {
                "videos": "/api/videos/",
                "video_detail": "/api/videos/<id>/",
                "video_detail_by_slug": "/api/videos/slug/<slug>/",
                "related_videos": "/api/videos/<id>/related/",
                "categories": "/api/categories/",
                "search": "/api/videos/search/?q=<term>",
                "track_view": "/api/videos/<id>/view/",
                "track_download": "/api/videos/<id>/download/",
                "reactions": "/api/videos/<id>/reaction/",
                "comments": "/api/videos/<id>/comments/",
                "pages": "/api/pages/<slug>/",
                "contact": "/api/contact/",
                "reports": "/api/reports/",
            },
        }
    )

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [
    path("health/", health, name="health"),
    path("admin/", admin.site.urls),
    path("seo/videos/<slug:slug>/", video_page, name="seo-video"),
    path("seo/legacy-videos/<int:pk>/", legacy_video_page, name="seo-legacy-video"),
    path("seo/categories/<slug:slug>/", category_page, name="seo-category"),
    path("seo/sitemap.xml", sitemap, name="seo-sitemap"),
    path("api/", api_root, name="api-root"),
    path("api/admin/", include("admin_dashboard.urls")),
    path("api/", include("videos.urls")),
    path("api/", include("pages.urls")),
    path("api/", include("submissions.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
