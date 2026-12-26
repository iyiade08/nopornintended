import { useEffect } from "react";

export const SITE_ORIGIN = "https://www.nopornintended.com";
const DEFAULT_DESCRIPTION =
  "Browse the nopornintended video library, discover videos, and save your favorites. For adults aged 18 and over.";

function setMeta(selector, attribute, value) {
  let element = document.head.querySelector(selector);
  if (!element) {
    element = document.createElement("meta");
    element.setAttribute(attribute[0], attribute[1]);
    document.head.appendChild(element);
  }
  element.setAttribute("content", value);
}

function updateStructuredData(data) {
  let element = document.getElementById("structured-data");
  if (!element) {
    element = document.createElement("script");
    element.id = "structured-data";
    element.type = "application/ld+json";
    document.head.appendChild(element);
  }
  const schema = data || {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "nopornintended",
    url: `${SITE_ORIGIN}/`,
  };
  element.textContent = JSON.stringify(schema).replace(
    /[<>&]/g,
    (character) => {
      const escaped = { "<": "\\u003c", ">": "\\u003e", "&": "\\u0026" };
      return escaped[character];
    },
  );
}

export default function usePageTitle(title, options = {}) {
  const {
    description = DEFAULT_DESCRIPTION,
    canonicalPath,
    imageUrl,
    pageType = "website",
    robots = "index,follow",
    publishedTime,
    structuredData,
  } = options;
  useEffect(() => {
    document.title = title ? `${title} | nopornintended` : "nopornintended";
    const pageDescription = description
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 160);
    setMeta(
      'meta[name="description"]',
      ["name", "description"],
      pageDescription,
    );
    setMeta('meta[name="robots"]', ["name", "robots"], robots);

    const canonicalUrl = new URL(
      canonicalPath || window.location.pathname,
      SITE_ORIGIN,
    ).href;
    let canonical = document.head.querySelector('link[rel="canonical"]');
    if (!canonical) {
      canonical = document.createElement("link");
      canonical.rel = "canonical";
      document.head.appendChild(canonical);
    }
    canonical.href = canonicalUrl;

    setMeta(
      'meta[property="og:title"]',
      ["property", "og:title"],
      document.title,
    );
    setMeta(
      'meta[property="og:description"]',
      ["property", "og:description"],
      pageDescription,
    );
    setMeta('meta[property="og:type"]', ["property", "og:type"], pageType);
    setMeta('meta[property="og:url"]', ["property", "og:url"], canonicalUrl);
    setMeta(
      'meta[property="og:site_name"]',
      ["property", "og:site_name"],
      "nopornintended",
    );
    setMeta(
      'meta[name="twitter:card"]',
      ["name", "twitter:card"],
      imageUrl ? "summary_large_image" : "summary",
    );
    setMeta(
      'meta[name="twitter:title"]',
      ["name", "twitter:title"],
      document.title,
    );
    setMeta(
      'meta[name="twitter:description"]',
      ["name", "twitter:description"],
      pageDescription,
    );
    for (const [selector, attribute, value] of [
      ['meta[property="og:image"]', ["property", "og:image"], imageUrl],
      ['meta[name="twitter:image"]', ["name", "twitter:image"], imageUrl],
      [
        'meta[property="article:published_time"]',
        ["property", "article:published_time"],
        publishedTime,
      ],
    ]) {
      if (value) {
        setMeta(selector, attribute, value);
      } else {
        document.head.querySelector(selector)?.remove();
      }
    }
    updateStructuredData(structuredData);
  }, [
    title,
    description,
    canonicalPath,
    imageUrl,
    pageType,
    robots,
    publishedTime,
    structuredData,
  ]);
}
