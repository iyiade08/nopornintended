// Only embed providers we explicitly support; other URLs remain file sources.
const DOOD_HOSTS = new Set([
  "playmogo.com",
  "www.playmogo.com",
  "doodstream.com",
  "www.doodstream.com",
]);
const STREAMTAPE_HOSTS = new Set(["streamtape.com", "www.streamtape.com"]);
const MYUPLOAD_HOSTS = new Set(["myupload.us"]);

export function hostedVideo(value) {
  if (typeof value !== "string" || !value.trim()) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || url.port)
      return null;
    if (DOOD_HOSTS.has(url.hostname)) {
      const match = url.pathname.match(/^\/(?:e|d)\/([a-zA-Z0-9]+)\/?$/);
      if (!match) return null;
      return {
        provider: "DoodStream",
        embedUrl: `${url.origin}/e/${match[1]}`,
        downloadUrl: `${url.origin}/d/${match[1]}`,
      };
    }
    if (STREAMTAPE_HOSTS.has(url.hostname)) {
      const match = url.pathname.match(
        /^\/(?:e\/([a-zA-Z0-9]+)\/?|v\/([a-zA-Z0-9]+)(?:\/[^/]+)?\/?)$/,
      );
      if (!match) return null;
      const id = match[1] || match[2];
      return {
        provider: "Streamtape",
        embedUrl: `https://streamtape.com/e/${id}`,
        downloadUrl: `https://streamtape.com/v/${id}`,
        downloadLabel: "Open on Streamtape",
      };
    }
    if (MYUPLOAD_HOSTS.has(url.hostname)) {
      const match = url.pathname.match(/^\/embed\/([a-zA-Z0-9]+)\/?$/);
      if (!match) return null;
      const embedUrl = `https://myupload.us/embed/${match[1]}`;
      return {
        provider: "MyUpload",
        embedUrl,
        downloadUrl: embedUrl,
        downloadLabel: "Open on MyUpload",
      };
    }
    return null;
  } catch {
    return null;
  }
}
