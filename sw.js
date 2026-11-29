// Amsterdam 26 service worker: app shell cache-first, weather network-first.
// OneSignal's worker handles push events; it shares this file and scope.
importScripts('https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js');
const CACHE = 'ams26-v10';
const SHELL = ['./', './index.html', './manifest.webmanifest', './bookings.ics', './plan.ics',
  './icons/icon-192.png', './icons/icon-512.png', './icons/apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Weather and fonts: network first, fall back to the last copy.
  // Map library and tiles too, so areas you've already viewed still show offline.
  if (url.hostname.endsWith('open-meteo.com') || url.hostname.includes('fonts.g') || url.hostname === 'unpkg.com' || url.hostname.endsWith('basemaps.cartocdn.com')) {
    e.respondWith(fetch(req).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(req, copy));
      return res;
    }).catch(() => caches.match(req)));
    return;
  }
  if (url.origin !== location.origin) return;
  if (url.hostname.includes('onesignal')) return;
  // Page: network first so updates arrive, cache when offline.
  if (req.mode === 'navigate') {
    // no-store: skip the browser's 10-minute GitHub Pages cache so edits show up on next open
    e.respondWith(fetch(new Request(req.url, { cache: 'no-store', credentials: 'same-origin' })).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put('./index.html', copy));
      return res;
    }).catch(() => caches.match('./index.html')));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
    const copy = res.clone();
    caches.open(CACHE).then(c => c.put(req, copy));
    return res;
  })));
});
