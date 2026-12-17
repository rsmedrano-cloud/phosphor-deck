// The face's service worker (#187): what makes it an app a browser installs,
// and how a notice reaches you while the face is in the background. It has
// no fetch handler and caches nothing: the deck's tabs never sit on the
// device, and a face that's offline says so instead of showing old state.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("notificationclick", (e) => {      // a tap on a notice: the face, on that tab
  e.notification.close();
  const tab = (e.notification.data || {}).tab || "";
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then((cs) => {
    const c = cs.find((c) => new URL(c.url).origin === self.location.origin);
    if (c) { c.postMessage({tab}); return c.focus(); }
    return self.clients.openWindow("/" + (tab ? "#" + encodeURIComponent(tab) : ""));
  }));
});
