const CACHE_NAME = "finadvisor-shell-v1";
const OFFLINE_PAGES = {
  uz: "/uz/offline",
  ru: "/ru/offline",
  en: "/en/offline"
};

async function offlineResponse(pathname) {
  const locale = pathname.split("/")[1];
  const fallbackPath = OFFLINE_PAGES[locale] ?? OFFLINE_PAGES.en;
  const cachedFallback = await caches.match(fallbackPath);
  return cachedFallback ?? new Response(null, { status: 503 });
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(Object.values(OFFLINE_PAGES)))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter(
              (key) =>
                key.startsWith("finadvisor-shell-") && key !== CACHE_NAME
            )
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || request.mode !== "navigate") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    self.navigator.onLine
      ? fetch(request).catch(() => offlineResponse(url.pathname))
      : offlineResponse(url.pathname)
  );
});
