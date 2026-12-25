const cacheName = 'krik-12'
const shell = [
  '/', '/style.css', '/app.js', '/client.js', '/ui.js', '/match.js', '/fans.js', '/extras.js',
  '/radio.js', '/commentary.js',
  '/four.webp', '/six.webp', '/wicket.webp', '/playback.js',
  '/manifest.json', '/icon.svg', '/icons.svg', '/icon-192.png', '/icon-512.png',
  '/stadium.webp', '/chennai.svg', '/mumbai.svg', '/fonts/inter.woff2', '/fonts/barlow.woff2'
]
self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(c => c.addAll(shell)).then(() => self.skipWaiting()))
})
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys
    .filter(key => key.startsWith('krik-') && key !== cacheName)
    .map(key => caches.delete(key)))).then(() => self.clients.claim()))
})
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url)
  if (url.origin !== location.origin || event.request.method !== 'GET' || !shell.includes(url.pathname)) return
  event.respondWith(fetch(event.request).catch(() => caches.match(url.pathname)))
})
self.addEventListener('push', event => {
  if (!event.data) return
  const { title, body, seq } = event.data.json()
  event.waitUntil(self.registration.showNotification(title, {
    body, icon:'/icon-192.png', tag:'wicket-' + seq, timestamp:Date.now()
  }))
})
self.addEventListener('notificationclick', event => {
  event.notification.close()
  event.waitUntil(self.clients.matchAll({type:'window'}).then(windows => {
    const app = windows.find(w => new URL(w.url).pathname === '/')
    return app ? app.focus() : self.clients.openWindow('/')
  }))
})
