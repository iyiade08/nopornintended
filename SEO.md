# SEO deployment

The frontend is a Vite single-page app, so video and category URLs are rewritten
through the Django service to receive page-specific metadata before the app
loads. The same app shell and age gate are used for visitors and crawlers.

## Included pages

- `/sitemap.xml` lists the homepage, public information pages, published videos,
  and active categories that contain published videos.
- `/videos/<slug>` is the canonical video URL. Existing `/downloads/<id>` links
  permanently redirect to it.
- `/categories/<slug>` is the crawlable category URL.
- `/robots.txt` points crawlers to the sitemap and excludes private/search
  routes.

Only published videos are exposed by the SEO routes or sitemap. Do not add
crawler-specific age-gate exceptions.

## Deployment and verification

1. Deploy the frontend from the existing Vercel project rooted at
   `nopornintended-frontend`, and deploy the backend using `render.yaml`.
2. Confirm the Render service has `FRONTEND_URL=https://www.nopornintended.com`.
   The value is in `render.yaml`; set it in the Render dashboard as well if the
   service does not sync Blueprint environment changes.
3. After both deployments are Ready, check these URLs:
   - `https://www.nopornintended.com/robots.txt`
   - `https://www.nopornintended.com/sitemap.xml`
   - A published video URL such as `https://www.nopornintended.com/videos/<slug>`
   - The old `/downloads/<id>` URL redirects to that slug URL.
4. Submit `https://www.nopornintended.com/sitemap.xml` in the verified Google
   Search Console property and monitor indexing and crawl errors.

The page rewrites use the free Render backend and can have a cold-start delay.
Adult-content visibility and indexing are also subject to each search engine's
policies; rankings or a rapid traffic increase are not guaranteed.
