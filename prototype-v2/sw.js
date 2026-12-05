// Service Worker: speichert App, Three.js, Schriften und alle Modelle für die Offline-Nutzung.
const VERSION = 'prinzessin-v7';
const CORE = [
  './app.html', './manifest.webmanifest', './icon-192.png', './icon-512.png',
  './assets/blue_eye.png',
  './assets/braid01_diffuse.png',
  './assets/damask.jpg',
  './assets/dress_aline.json',
  './assets/dress_ballgown.json',
  './assets/dress_empire.json',
  './assets/dress_mermaid.json',
  './assets/dress_summer.json',
  './assets/dress_tulle.json',
  './assets/embroidery.png',
  './assets/eye_blue.png',
  './assets/eye_brown.png',
  './assets/eye_green.png',
  './assets/eye_grey.png',
  './assets/eyebrow001.png',
  './assets/eyelashes01.png',
  './assets/hair_bun_strands.png',
  './assets/lace.png',
  './assets/long01_diffuse.png',
  './assets/place_ball.json',
  './assets/place_garden.json',
  './assets/place_night.json',
  './assets/place_throne.json',
  './assets/ponytail01_diffuse.png',
  './assets/princess.json',
  './assets/skin_dark.jpg',
  './assets/skin_light.jpg',
  './assets/skin_medium.jpg',
];
// Three.js von jsDelivr gleich mit speichern, sonst startet die App offline nicht
const THREE_BASE = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
const LIBS = ['build/three.module.js', 'examples/jsm/controls/OrbitControls.js', 'examples/jsm/loaders/GLTFLoader.js',
  'examples/jsm/environments/RoomEnvironment.js', 'examples/jsm/libs/meshopt_decoder.module.js', 'examples/jsm/utils/BufferGeometryUtils.js'].map(f => THREE_BASE + f);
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
