const cacheName='krik-1'
self.oninstall=e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(['/','/style.css','/field.svg','/app.js','/manifest.json','/icon.svg'])))
self.onfetch=e=>{
 if(e.request.method==='GET'&&!new URL(e.request.url).pathname.startsWith('/api/'))
 e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))
}
