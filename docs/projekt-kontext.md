# Projektkontext: Prinzessinnen-Dressing

Stand: 28.11.2026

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
| Prototyp 2 (MakeHuman-Figur aus Blender) | https://claude.ai/artifact/CdhYmt5pNdauHG34soi7k2 |

## Getroffene Entscheidungen

| Thema | Entscheidung |
|---|---|
| Grundfigur | MakeHuman über MPFB2 2.0.18. Die Assets stehen unter CC0. |
| Skelett | MPFB `game_engine`-Rig. Kleider, Frisuren und Schuhe hängen alle am selben Skelett. |
| 3D-Werkzeug | Blender 5.3 als Python-Modul (`bpy`), headless, ohne GPU |
| Kleider | Prozedural im Build-Skript: Mieder aus dem Körperumriss abgeleitet, Röcke als Rotationsflächen mit Faltenwurf, Ärmel als eigene Teile |
| Frisuren | MakeHuman-Frisuren `long01`, `braid01`, `ponytail01` und `bob02`. Die Textur liegt in Graustufen vor, die Farbe setzt der Browser. |
| Laufzeit | Three.js 0.170.0 (jsDelivr, Import-Map) mit WebGL2, Bildbeleuchtung über RoomEnvironment und Schatten |
| KI-3D | Nur für Accessoires vorgesehen. TRELLIS.2 läuft hier mangels GPU nicht. Hunyuan3D ist ausgeschlossen, weil seine Lizenz in der EU nicht gilt. |
| Hosting | Claude-Artifacts. Sie liefern kein `.glb`, deshalb liegt das Modell als `princess.json` (glTF mit eingebettetem Puffer) plus `.png`/`.jpg` vor. Grenze: 16 MB pro Datei. |
| Lizenzen | Jedes fremde Asset wird in `docs/LICENSES.md` eingetragen. Das Projekt selbst steht unter MIT. |

## Aufbau des Repositorys

| Pfad | Inhalt |
|---|---|
| `prototype-v1/index.html` | Prototyp 1, alles in einer Datei |
| `prototype-v2/index.html` | Prototyp 2: Oberfläche, Laden des Modells, Pose, Kronen, Schmuck und Orte im Code |
| `prototype-v2/assets/` | Build-Ergebnis: `princess.json`, Haut, Augen, Brauen, Wimpern und Haartexturen |
| `tools/blender/build_princess.py` | Erzeugt Figur, 4 Frisuren, 4 Kleider und Schuhe und exportiert sie als glTF |
| `tools/pack_gltf.py` | Bettet den Puffer ein und stellt die Haut auf JPEG um |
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

## Offene Punkte (Auswahl für die nächsten Schritte)

1. Gesicht märchenhafter machen: größere Augen, weichere Züge, wärmeres Haut-Shading
2. Kleider hochwertiger machen: Stoffsimulation, Spitze, Stickerei, Brokatmuster, mehr Schnitte
3. Kronen, Schmuck und Orte als echte Modelle aus Blender statt aus Code
4. Ladezeit senken: kleinere Texturen, weniger Geometrie, Kompression (Meshopt ohne fremde Dateien)
5. PWA mit Offline-Modus und gespeicherten Outfits
6. Test auf einem echten Android-Gerät mit Rückmeldung zu Leistung und Bedienung
