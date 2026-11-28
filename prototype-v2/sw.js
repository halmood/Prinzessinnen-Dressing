// Service Worker: speichert App, Three.js, Schriften und alle Modelle für die Offline-Nutzung.
const VERSION = 'prinzessin-v3';
const CORE = [
  './app.html', './manifest.webmanifest', './icon-192.png', './icon-512.png',
  './assets/princess.json', './assets/skin.jpg', './assets/blue_eye.png', './assets/eyebrow001.png', './assets/eyelashes01.png',
  './assets/long01_diffuse.png', './assets/braid01_diffuse.png', './assets/ponytail01_diffuse.png', './assets/bob02_diffuse.png',
  './assets/damask.jpg', './assets/lace.png', './assets/embroidery.png',
  './assets/place_throne.json', './assets/place_garden.json', './assets/place_ball.json', './assets/place_night.json',
];
// Three.js von jsDelivr gleich mit speichern, sonst startet die App offline nicht
const THREE_BASE = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
const LIBS = ['build/three.module.js', 'examples/jsm/controls/OrbitControls.js', 'examples/jsm/loaders/GLTFLoader.js',
  'examples/jsm/environments/RoomEnvironment.js', 'examples/jsm/utils/BufferGeometryUtils.js'].map(f => THREE_BASE + f);
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll([...CORE, ...LIBS])).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
// Zuerst aus dem Speicher, sonst aus dem Netz (und dann merken). Gilt auch für jsDelivr und Google Fonts.
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(res => {
    if (res.ok || res.type === 'opaque') {
      const copy = res.clone();
      caches.open(VERSION).then(c => c.put(e.request, copy));
    }
    return res;
  })));
});
