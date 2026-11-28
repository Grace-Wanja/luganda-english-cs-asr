// Keeps the page shell available offline. Network first, so an update shows up as soon as you are online.
// Calls to the transcription service are never cached or touched.
const CACHE = "csasr-shell-v7";
const SHELL = ["./", "index.html", "style.css", "app.js", "showcase.js", "pilot.js", "data/showcase.json", "data/pilot.json", "config.js", "manifest.webmanifest",
               "icons/favicon.svg", "icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  event.respondWith(
    fetch(req)
      .then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
        return res;
      })
      .catch(() => caches.match(req)));
});
