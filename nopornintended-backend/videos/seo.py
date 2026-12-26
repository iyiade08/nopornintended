import json
import logging
import re
import xml.etree.ElementTree as ElementTree
from html import escape
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404
from django.utils.html import strip_tags

from .models import Category, Video

logger = logging.getLogger(__name__)

SITE_NAME = "nopornintended"
DEFAULT_DESCRIPTION = (
    "Browse the nopornintended video library, discover videos, and save your "
    "favorites. For adults aged 18 and over."
)
FRONTEND_TIMEOUT_SECONDS = 8
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


def _absolute_site_url(path):
    if urlsplit(path).scheme:
        return path
    return f"{settings.FRONTEND_URL}/{path.lstrip('/')}"


def _frontend_shell():
    url = f"{settings.FRONTEND_URL}/index.html"
    request = Request(url, headers={"User-Agent": "nopornintended-seo-renderer"})
    with urlopen(request, timeout=FRONTEND_TIMEOUT_SECONDS) as response:
        shell = response.read().decode("utf-8")
    if "</head>" not in shell.lower() or 'id="root"' not in shell:
        raise ValueError("The frontend response is not a valid application shell.")
    return shell


def _description(text, fallback=DEFAULT_DESCRIPTION):
    clean_text = " ".join(strip_tags(text or "").split()) or fallback
    if len(clean_text) <= 160:
        return clean_text
    shortened = clean_text[:157].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{shortened}..."


def _json_ld_text(data):
    return (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def _replace_or_insert(shell, pattern, replacement):
    if re.search(pattern, shell, flags=re.IGNORECASE | re.DOTALL):
        return re.sub(
            pattern,
            lambda _: replacement,
            shell,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    return re.sub(
        r"</head>",
        lambda _: f"{replacement}\n</head>",
        shell,
        count=1,
        flags=re.IGNORECASE,
    )


def _remove_tag(shell, pattern):
    return re.sub(
        pattern,
        "",
        shell,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )


def _inject_metadata(
    shell,
    *,
    title,
    description,
    canonical_url,
    schema,
    image_url=None,
    page_type="website",
    robots="index,follow",
    published_time=None,
):
    description = _description(description)
    tags = [
        (
            r"<title\b[^>]*>.*?</title>",
            f"<title>{escape(title)}</title>",
        ),
        (
            r'<meta\s+name=["\']description["\'][^>]*>',
            f'<meta name="description" content="{escape(description, quote=True)}" />',
        ),
        (
            r'<meta\s+name=["\']robots["\'][^>]*>',
            f'<meta name="robots" content="{escape(robots, quote=True)}" />',
        ),
        (
            r'<link\s+rel=["\']canonical["\'][^>]*>',
            f'<link rel="canonical" href="{escape(canonical_url, quote=True)}" />',
        ),
        (
            r'<meta\s+property=["\']og:title["\'][^>]*>',
            f'<meta property="og:title" content="{escape(title, quote=True)}" />',
        ),
        (
            r'<meta\s+property=["\']og:description["\'][^>]*>',
            f'<meta property="og:description" content="{escape(description, quote=True)}" />',
        ),
        (
            r'<meta\s+property=["\']og:type["\'][^>]*>',
            f'<meta property="og:type" content="{escape(page_type, quote=True)}" />',
        ),
        (
            r'<meta\s+property=["\']og:url["\'][^>]*>',
            f'<meta property="og:url" content="{escape(canonical_url, quote=True)}" />',
        ),
        (
            r'<meta\s+property=["\']og:site_name["\'][^>]*>',
            f'<meta property="og:site_name" content="{SITE_NAME}" />',
        ),
        (
            r'<meta\s+name=["\']twitter:card["\'][^>]*>',
            f'<meta name="twitter:card" content="{"summary_large_image" if image_url else "summary"}" />',
        ),
        (
            r'<meta\s+name=["\']twitter:title["\'][^>]*>',
            f'<meta name="twitter:title" content="{escape(title, quote=True)}" />',
        ),
        (
            r'<meta\s+name=["\']twitter:description["\'][^>]*>',
            f'<meta name="twitter:description" content="{escape(description, quote=True)}" />',
        ),
    ]
    for pattern, tag in tags:
        shell = _replace_or_insert(shell, pattern, tag)

    image_patterns = (
        r'<meta\s+property=["\']og:image["\'][^>]*>',
        r'<meta\s+name=["\']twitter:image["\'][^>]*>',
    )
    if image_url:
        image_url = escape(image_url, quote=True)
        shell = _replace_or_insert(
            shell,
            image_patterns[0],
            f'<meta property="og:image" content="{image_url}" />',
        )
        shell = _replace_or_insert(
            shell,
            image_patterns[1],
            f'<meta name="twitter:image" content="{image_url}" />',
        )
    else:
        for pattern in image_patterns:
            shell = _remove_tag(shell, pattern)

    if published_time:
        shell = _replace_or_insert(
            shell,
            r'<meta\s+property=["\']article:published_time["\'][^>]*>',
            (
                '<meta property="article:published_time" '
                f'content="{escape(published_time, quote=True)}" />'
            ),
        )
    else:
        shell = _remove_tag(
            shell,
            r'<meta\s+property=["\']article:published_time["\'][^>]*>',
        )

    json_ld = (
        '<script type="application/ld+json" id="structured-data">'
        f"{_json_ld_text(schema)}</script>"
    )
    shell = _replace_or_insert(
        shell,
        r'<script\s+type=["\']application/ld\+json["\']\s+id=["\']structured-data["\'][^>]*>.*?</script>',
        json_ld,
    )
    return shell


def _render_page(
    *,
    title,
    description,
    canonical_path,
    schema,
    image_url=None,
    page_type="website",
    robots="index,follow",
    published_time=None,
):
    try:
        shell = _frontend_shell()
    except (OSError, UnicodeDecodeError, URLError, TimeoutError, ValueError):
        logger.exception("Unable to load the frontend shell for SEO page rendering.")
        return HttpResponse(
            "The page is temporarily unavailable.",
            status=503,
            content_type="text/plain; charset=utf-8",
        )

    html = _inject_metadata(
        shell,
        title=title,
        description=description,
        canonical_url=_absolute_site_url(canonical_path),
        schema=schema,
        image_url=image_url,
        page_type=page_type,
        robots=robots,
        published_time=published_time,
    )
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=600"
    return response


def _video_description(video):
    return _description(
        video.description,
        fallback=f"Watch {video.title} on {SITE_NAME}. For adults aged 18 and over.",
    )


def _video_schema(video, canonical_url, description):
    if not video.thumbnail:
        return {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": video.title,
            "description": description,
            "url": canonical_url,
        }
    published_at = video.published_at or video.created_at
    schema = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": video.title,
        "description": description,
        "uploadDate": published_at.isoformat(),
        "isFamilyFriendly": False,
        "mainEntityOfPage": canonical_url,
    }
    schema["thumbnailUrl"] = _absolute_site_url(video.thumbnail.url)
    if video.duration_seconds is not None:
        seconds = video.duration_seconds
        hours, seconds = divmod(seconds, 3600)
        minutes, seconds = divmod(seconds, 60)
        duration = "PT"
        if hours:
            duration += f"{hours}H"
        if minutes:
            duration += f"{minutes}M"
        if seconds or duration == "PT":
            duration += f"{seconds}S"
        schema["duration"] = duration
    if video.video_file:
        schema["contentUrl"] = _absolute_site_url(video.video_file.url)
    elif video.video_url:
        parsed = urlsplit(video.video_url)
        if parsed.scheme == "https" and any(
            part.lower() in {"embed", "e"} for part in parsed.path.split("/")
        ):
            schema["embedUrl"] = video.video_url
    return schema


def video_page(_request, slug):
    video = get_object_or_404(
        Video.objects.select_related("category").filter(is_published=True),
        slug=slug,
    )
    description = _video_description(video)
    canonical_path = f"/videos/{video.slug}"
    canonical_url = _absolute_site_url(canonical_path)
    image_url = _absolute_site_url(video.thumbnail.url) if video.thumbnail else None
    published_at = video.published_at or video.created_at
    return _render_page(
        title=f"{video.title} | {SITE_NAME}",
        description=description,
        canonical_path=canonical_path,
        schema=_video_schema(video, canonical_url, description),
        image_url=image_url,
        page_type="video.other",
        published_time=published_at.isoformat(),
    )


def legacy_video_page(request, pk):
    video = get_object_or_404(Video.objects.filter(is_published=True), pk=pk)
    return HttpResponsePermanentRedirect(_absolute_site_url(f"/videos/{video.slug}"))


def _category_schema(category, videos, canonical_url, description):
    return {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": category.name,
        "description": description,
        "url": canonical_url,
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": index,
                    "name": video.title,
                    "url": _absolute_site_url(f"/videos/{video.slug}"),
                }
                for index, video in enumerate(videos, start=1)
            ],
        },
    }


def category_page(_request, slug):
    category = get_object_or_404(Category, slug=slug, is_active=True)
    videos = list(
        Video.objects.filter(is_published=True, category=category)
        .order_by("-published_at", "-created_at")[:10]
    )
    description = _description(
        category.description,
        fallback=f"Browse videos in the {category.name} category on {SITE_NAME}.",
    )
    canonical_path = f"/categories/{category.slug}"
    canonical_url = _absolute_site_url(canonical_path)
    image_url = (
        _absolute_site_url(videos[0].thumbnail.url)
        if videos and videos[0].thumbnail
        else None
    )
    return _render_page(
        title=f"{category.name} videos | {SITE_NAME}",
        description=description,
        canonical_path=canonical_path,
        schema=_category_schema(category, videos, canonical_url, description),
        image_url=image_url,
        robots="index,follow" if videos else "noindex,follow",
    )


def sitemap(_request):
    ElementTree.register_namespace("", SITEMAP_NAMESPACE)
    root = ElementTree.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")

    def add_url(path, last_modified=None):
        entry = ElementTree.SubElement(
            root,
            f"{{{SITEMAP_NAMESPACE}}}url",
        )
        ElementTree.SubElement(
            entry,
            f"{{{SITEMAP_NAMESPACE}}}loc",
        ).text = _absolute_site_url(path)
        if last_modified:
            ElementTree.SubElement(
                entry,
                f"{{{SITEMAP_NAMESPACE}}}lastmod",
            ).text = last_modified.date().isoformat()

    for path in ("/", "/terms", "/privacy", "/contact"):
        add_url(path)

    for video in Video.objects.filter(is_published=True).only(
        "slug",
        "updated_at",
    ):
        add_url(f"/videos/{video.slug}", video.updated_at)

    categories = Category.objects.filter(
        is_active=True,
        videos__is_published=True,
    ).distinct()
    for category in categories.only("slug"):
        add_url(f"/categories/{category.slug}")

    xml = ElementTree.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
    response = HttpResponse(xml, content_type="application/xml; charset=utf-8")
    response["Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=600"
    return response
