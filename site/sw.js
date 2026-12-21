/* Clima Paraguay service worker — намеренно консервативный:
   кеширует ТОЛЬКО статику (/vendor/, /icons/, og-картинки, favicon).
   Весь HTML и все JSON (river.json, now.json, grid.json …) — всегда сеть, чтобы данные не протухали. */
var CACHE = "cp-v1";
var STATIC = [/^\/vendor\//, /^\/icons\//, /^\/og(-rio|-story)?\.(jpg|png)$/, /^\/favicon\.ico$/, /^\/manifest\.json$/, /^\/sw\.js$/];
self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(["/icons/icon-192.png", "/icons/icon-512.png", "/manifest.json"]); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (ks) { return Promise.all(ks.map(function (k) { if (k !== CACHE) return caches.delete(k); })); }).then(function () { return self.clients.claim(); }));
});
self.addEventListener("fetch", function (e) {
  var u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  if (STATIC.some(function (re) { return re.test(u.pathname); })) {
    e.respondWith(caches.match(e.request).then(function (hit) {
      return hit || fetch(e.request).then(function (r) { if (r.ok) { var c = r.clone(); caches.open(CACHE).then(function (cc) { cc.put(e.request, c); }); } return r; });
    }));
  }
  /* всё остальное — только сеть, без офлайн-фолбэка */
});
self.addEventListener("push", function (e) {
  var d = { title: "Clima Paraguay", body: "", url: "/" };
  try { if (e.data) { var j = e.data.json(); d.title = j.title || d.title; d.body = j.body || ""; d.url = j.url || "/"; } } catch (err) {}
  e.waitUntil(self.registration.showNotification(d.title, { body: d.body, icon: "/icons/icon-192.png", data: { url: d.url } }));
});
self.addEventListener("notificationclick", function (e) {
  e.notification.close();
  var u = (e.notification.data && e.notification.data.url) || "/";
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (cs) {
    for (var i = 0; i < cs.length; i++) { if (cs[i].url.indexOf(location.origin) === 0) { cs[i].focus(); cs[i].navigate(u); return; } }
    return clients.openWindow(u);
  }));
});
