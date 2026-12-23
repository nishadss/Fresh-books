const CACHE_NAME = 'freshbooks-erp-v14';
const SHARE_CACHE = 'freshbooks-shared-bills';
const CORE_ASSETS = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME && k !== SHARE_CACHE).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // Android Web Share Target (WhatsApp / Gallery / File Manager -> Share -> FreshBooks ERP)
  if (event.request.method === 'POST' && url.pathname.includes('share-bill')) {
    event.respondWith((async () => {
      const origin = self.location.origin;
      try {
        const formData = await event.request.formData();
        let files = formData.getAll('bill').filter((f) => f && typeof f === 'object' && typeof f.arrayBuffer === 'function');
        if (!files.length) {
          for (const val of formData.values()) {
            if (val && typeof val === 'object' && typeof val.arrayBuffer === 'function') files.push(val);
          }
        }
        const sharedText = String(formData.get('text') || formData.get('title') || '').trim();
        const cache = await caches.open(SHARE_CACHE);
        const oldKeys = await cache.keys();
        await Promise.all(oldKeys.map((k) => cache.delete(k)));

        const meta = [];
        for (let i = 0; i < files.length; i++) {
          const f = files[i];
          const buf = await f.arrayBuffer();
          const mime = f.type || (String(f.name || '').toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'image/jpeg');
          await cache.put(
            new Request(origin + '/__shared_bill_' + i),
            new Response(buf, { headers: { 'Content-Type': mime } })
          );
          meta.push({ idx: i, name: f.name || ('shared_bill_' + (i + 1) + (mime.includes('pdf') ? '.pdf' : '.jpg')), type: mime });
        }
        await cache.put(
          new Request(origin + '/__shared_bill_meta'),
          new Response(JSON.stringify({ files: meta, text: sharedText, ts: Date.now() }), {
            headers: { 'Content-Type': 'application/json' }
          })
        );
        const allClients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
        allClients.forEach((c) => { try { c.postMessage({ type: 'SHARED_BILL_READY' }); } catch (e) {} });
      } catch (e) {}
      return Response.redirect(origin + '/?shared_bill=1', 303);
    })());
    return;
  }

  if (event.request.method !== 'GET') return;
  if (url.origin !== self.location.origin) return;
  event.respondWith(
    fetch(event.request)
      .then((res) => {
        if (res && res.status === 200) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match('./index.html')))
  );
});
