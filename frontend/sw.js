/* SISCO – Shiny Skin | Service Worker PWA + Web Push Nativo (Android / iOS / Desktop) */

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (event) => {
  // Pass-through transparente para mantener datos de inventario y pedidos siempre en vivo
  if (event.request.method !== 'GET') return;
});

self.addEventListener('push', (event) => {
  let data = {};
  if (event.data) {
    try {
      data = event.data.json();
    } catch {
      data = { title: 'SISCO · Shiny Skin', body: event.data.text() || 'Tienes un pedido pendiente por confirmar.' };
    }
  }

  const title = data.title || 'Nuevo Pedido · Shiny Skin';
  const targetUrl = data.url || '/admin/pedidos.html';
  const options = {
    body: data.body || 'Tienes un pedido pendiente por confirmar.',
    icon: data.icon || '/img/icon-192.png',
    badge: data.badge || '/img/badge-96.png',
    tag: data.tag || 'sisco-order-alert',
    renotify: data.renotify !== false,
    requireInteraction: data.requireInteraction !== false,
    vibrate: Array.isArray(data.vibrate) ? data.vibrate : [240, 100, 240, 100, 320],
    timestamp: Date.now(),
    data: {
      url: targetUrl,
      order_id: data.order_id || null,
      type: data.type || 'new_order',
    },
    actions: [
      { action: 'open', title: 'Ver / Confirmar' },
    ],
  };

  event.waitUntil((async () => {
    await self.registration.showNotification(title, options);
    // Si el panel ya está abierto en alguna pestaña, avisarle para que actualice la lista al instante
    const clientsList = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of clientsList) {
      try {
        client.postMessage({ type: 'SISCO_PUSH_RECEIVED', payload: data });
      } catch {}
    }
  })());
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const rawPath = (event.notification.data && event.notification.data.url) || '/admin/pedidos.html';
  const targetUrl = new URL(rawPath, self.location.origin).href;

  event.waitUntil((async () => {
    const clientsList = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of clientsList) {
      if (client.url && client.url.includes('/admin/')) {
        try {
          if (typeof client.navigate === 'function') {
            await client.navigate(targetUrl);
          }
          await client.focus();
          return;
        } catch {}
      }
    }
    if (self.clients.openWindow) {
      await self.clients.openWindow(targetUrl);
    }
  })());
});
