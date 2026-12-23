'use strict';
// Cache only the offline fallback and its public static assets. Never cache
// signed-in pages, API requests, payment data, answer keys, or third-party URLs.
const CACHE='spardha-offline-0.14.18';
const OFFLINE=['/static/offline.html','/static/offline.js','/static/mentrix-icon-192.png'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(OFFLINE))));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('spardha-offline-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==self.location.origin||url.pathname.startsWith('/api/'))return;
  if(OFFLINE.includes(url.pathname)&&!url.search){event.respondWith(caches.open(CACHE).then(async c=>(await c.match(req))||fetch(req)));return}
  // Browser navigation uses network first. Never replace billing/legal routes
  // with offline content; only the two entry pages fall back to the study screen.
  if(req.mode==='navigate'&&['/','/daily'].includes(url.pathname))event.respondWith(fetch(req).catch(()=>caches.match('/static/offline.html')));
});
