const CACHE_NAME = "puro-nails-cache-v1";
const urlsToCache = [
  "/",
  "/static/logo.png",
  "/static/manifest.json",
  // agrega otras rutas que quieras cachear
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(urlsToCache))
  );
});

self.addEventListener("fetch", event => {
  event.respondWith(
    caches.match(event.request).then(response => response || fetch(event.request))
  );
});