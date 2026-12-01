# Projektkontext: Prinzessinnen-Dressing

Stand: 01.12.2026

## Ziel

Ein 3D-Ankleidespiel, in dem eine Prinzessin frei umgestylt wird: Kleid, Kleiderfarbe, Frisur, Haarfarbe, Krone, Schmuck und Ort. Angestrebt ist ein märchenhafter Look in Richtung Animationsfilm, der aber glaubwürdig und hochwertig wirkt.

- **Plattform:** Single-Page-Web-App, die zuerst auf Android-Handys in Chrome läuft. Später soll sie als PWA installierbar und offline nutzbar sein.
- **Entwicklung:** Ausschließlich in Claude-Code-Cloud-Sessions, gesteuert vom Android-Gerät. Es gibt keinen lokalen Linux-Rechner und keine GPU.

## Links

| Was | Link |
|---|---|
| GitHub-Repository | https://github.com/halmood/prinzessinnen-dressing |
| Phase-1-Analyse (Architektur, Werkzeuge, Lizenzen) | https://claude.ai/artifact/HjHtshTMEwwvnoxDPod8sU |
| Prototyp 1 (Figur aus Grundformen) | https://claude.ai/artifact/Js8V5sqsJNiqYynAampVUC |
| Prototyp 2 (MakeHuman-Figur, simulierte Kleider, Blender-Orte) | https://claude.ai/artifact/CdhYmt5pNdauHG34soi7k2 |

## Getroffene Entscheidungen

| Thema | Entscheidung |
|---|---|
| Grundfigur | MakeHuman über MPFB2 2.0.18. Die Assets stehen unter CC0. |
| Skelett | MPFB `game_engine`-Rig. Kleider, Frisuren und Schuhe hängen alle am selben Skelett. |
| 3D-Werkzeug | Blender 5.3 als Python-Modul (`bpy`), headless, ohne GPU |
| Kleider | Im Build-Skript: Mieder als glatte Hülle um den Rumpf, Röcke per Blender-Stoffsimulation über einem unsichtbaren Reifrock (Normalen nach außen!), Spitzenkante und Goldstickerei als eigene Netze. 6 Schnitte: Ballkleid, A-Linie, Meerjungfrau, Empire, Tüllkleid, Sommerkleid. Stoffe im Browser: Satin, Brokat (Damast-Textur), Samt |
| Gesicht | MPFB-Regler für größere Augen, kleinere Nase, weiches Kinn, vollere Lippen; Lippen- und Wangenfarbe werden in die Hauttextur gemalt |
| Kronen und Schmuck | In Blender gebaut (Krone, Diadem, Blumenkranz, Perlenkette, Herzkette), sitzen elliptisch auf dem Haar bzw. per Raycast auf der Haut, am Kopf- bzw. Brustknochen |
| Orte | In Blender gebaut, je eine Datei `place_*.json`, werden erst beim Auswählen geladen. Im Browser werden ihre Farben einmal pro Material abgedunkelt |
| Gespeicherte Outfits | Bis zu 24 Outfits mit Vorschaubild im `localStorage` des Geräts (Reiter „Meine Outfits“) |
| Frisuren | MakeHuman-Frisuren `long01`, `braid01`, `ponytail01` und `bob02`. Die Textur liegt in Graustufen vor, die Farbe setzt der Browser. |
| Laufzeit | Three.js 0.170.0 (jsDelivr, Import-Map) mit WebGL2, Bildbeleuchtung über RoomEnvironment und Schatten |
| KI-3D | Nur für Accessoires vorgesehen. TRELLIS.2 läuft hier mangels GPU nicht. Hunyuan3D ist ausgeschlossen, weil seine Lizenz in der EU nicht gilt. |
| Hosting | Claude-Artifacts. Sie liefern kein `.glb`, deshalb liegt das Modell als `princess.json` (glTF mit eingebettetem Puffer) plus `.png`/`.jpg` vor. Grenze: 16 MB pro Datei. |
| Lizenzen | Jedes fremde Asset wird in `docs/LICENSES.md` eingetragen. Das Projekt selbst steht unter MIT. |

## Aufbau des Repositorys

| Pfad | Inhalt |
|---|---|
| `prototype-v1/index.html` | Prototyp 1, alles in einer Datei |
| `prototype-v2/index.html` | Prototyp 2: Oberfläche, Laden der Modelle, Pose, Materialien, Outfit-Speicher |
| `prototype-v2/assets/` | Build-Ergebnis: `princess.json`, Haut, Augen, Brauen, Wimpern und Haartexturen |
| `tools/blender/build_princess.py` | Erzeugt Figur, 4 Frisuren, 4 Kleider und Schuhe und exportiert sie als glTF |
| `tools/pack_gltf.py` | Bettet den Puffer ein und stellt die Haut auf JPEG um (Aufruf mit Name für Orte) |
| `tools/blender/build_places.py` | Baut die vier Orte |
| `tools/textures/make_textures.py` | Erzeugt Damast, Spitze, Stickerei |
| `docs/LICENSES.md` | Herkunft und Lizenz aller Assets |

## Build-Ablauf

```bash
/opt/princess-bl/bin/python tools/blender/build_princess.py build/princess.gltf
python3 tools/pack_gltf.py build prototype-v2/assets
```

Danach wird `prototype-v2/index.html` zusammen mit allen Dateien unter `assets/` als Artifact veröffentlicht. Beim Update eines bestehenden Artifacts wird dessen URL angegeben.

## Cloud-Umgebung „Prinzessin 3D“

- **Erlaubte Hosts:** `extensions.blender.org`, `static.makehumancommunity.org`, `files.makehumancommunity.org`, `dl.polyhaven.org` und `api.polyhaven.com`, dazu die Paketregister
- **Setup-Skript:** Installiert `bpy` 5.3.0 nach `/opt/princess-bl`, dazu MPFB2 und die MakeHuman System Assets
- **Ressourcen:** 4 CPU-Kerne, 15 GB RAM, keine GPU
- **GitHub:** Die Session kann keine neuen Repositories anlegen und nur auf das verbundene Repository zugreifen.

## Wichtige Erkenntnisse aus dem Bau

- **Arme:** Die Figur steht in der Ruhe in A-Pose. Die Arme werden im Browser per `aim()` auf die Knochen gedreht, sodass die Hände gefaltet vor der Taille liegen.
- **Mieder:** Eine einfache Kopie der Körperoberfläche ergab einen unruhigen Rand und eine sichtbare Brustform. Besser funktioniert eine Hülle pro Höhenschicht, mit gleitendem Maximum und anschließendem Glätten.
- **Augen:** Die Augentextur hat Alpha für die Hornhaut. Ohne `alphaTest` wirken die Augen weiß.
- **Laden im Artifact:** Der Viewer blockiert `fetch` auf `data:`-Adressen. Darum dekodiert die Seite den eingebetteten Puffer selbst und setzt im Speicher ein GLB zusammen (`toGLB()` in `prototype-v2/index.html`). Tests laufen deshalb mit einem nachgestellten CSP-Header `connect-src 'self'`.
- **Tests:** Playwright mit SwiftShader im emulierten Pixel 7. Das Laden dauert dort rund 30 Sekunden, auf echten Geräten deutlich weniger.

## Feedback der Tochter (01.12.2026) und Umsetzung

| Feedback | Umsetzung |
|---|---|
| Prinzessin wirkt traurig, soll wie ein echtes Mädchen mit 15 bis 16 aussehen | Alter 0.30, Grundausdruck „Lächeln“, Reiter Gesicht (6 Ausdrücke aus MPFB-Expression-Units als Morph-Targets), Augenfarbe, Hautton, Blinzeln |
| Hände wie die „Merkel-Raute“ | Arme hängen locker; der Abstand zum Körper richtet sich nach der Rockweite auf Handhöhe |
| Soll sich bewegen | Reiter Bewegen: Winken, Drehen, Knicks, Tanzen (prozedural über die Knochen) |
| Kleider wirken knittrig; die frühere glatte Version war schöner | Keine Stoffsimulation mehr; glatte Röcke mit wenigen großen Falten |
| Mehr Details, „wie eine richtige Prinzessin“ | Rüschen, Raffungen, Schleifen, Rosen, Perlen, Glitzer, Schleppe, Umhang |
| Lieblingsfarbe Königsblau | Startfarbe Königsblau |

Technik: Jedes Kleid ist eine eigene Datei (`dress_*.json`) und wird beim Auswählen geladen und per Knochennamen an das Skelett der Figur gebunden. Bauen: `build_princess.py`, dann `tools/pack_all.py`.

## Offene Punkte (Auswahl für die nächsten Schritte)

1. GitHub Pages einschalten (Repository öffentlich, Pages aus `main` / Root). Die App-Dateien (`app.html`, `manifest.webmanifest`, `sw.js`, Icons) sind fertig und lokal offline getestet. Nach jeder Änderung an `index.html` `tools/make_pages.py` ausführen und bei neuen Assets `VERSION` in `sw.js` erhöhen.
2. Rückmeldung der Tochter zur neuen Version einholen (Gesicht, Hände, Kleider, Bewegungen).
3. Ränder der simulierten Röcke wirken an den Seiten noch ausgefranst. Abhilfe: Saum glätten oder eine Unterteilungsstufe nur für den Saum.
4. Test auf einem echten Android-Gerät mit Rückmeldung zu Leistung und Bedienung
