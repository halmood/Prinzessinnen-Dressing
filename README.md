# Prinzessinnen-Dressing

3D-Ankleidespiel als Single-Page-Web-App, zuerst für Android-Handys (Chrome).

## Inhalt

| Ordner | Inhalt |
|---|---|
| `prototype-v1/` | Erster Prototyp: Figur und Kleider prozedural aus Grundformen in Three.js |
| `prototype-v2/` | Zweiter Prototyp: MakeHuman-Figur aus Blender, Kleider und Frisuren am gemeinsamen Skelett |
| `prototype-v2/assets/` | Build-Ergebnis: `princess.json` (glTF mit eingebettetem Puffer) und Texturen |
| `tools/blender/build_princess.py` | Erzeugt Figur (märchenhafte Gesichtsregler, Lippen- und Wangenfarbe), 4 Frisuren, 6 Kleider mit Stoffsimulation, Spitze und Stickerei, Schuhe, 3 Kopfschmuck-Varianten und 2 Ketten |
| `tools/blender/build_places.py` | Baut die vier Orte (Thronsaal, Schlossgarten, Ballsaal, Balkon bei Nacht) als eigene glTF-Dateien |
| `tools/textures/make_textures.py` | Erzeugt Damast-, Spitzen- und Stickereimuster |
| `tools/pack_gltf.py` | Wandelt den glTF-Export in Dateitypen um, die Claude-Artifacts ausliefern |
| `docs/LICENSES.md` | Herkunft und Lizenz aller Assets |

## Modell neu bauen

Voraussetzungen: Python 3.13, Blender als Python-Modul (`pip install bpy`, getestet mit 5.3.0),
die MPFB2-Erweiterung (2.0.18) und die MakeHuman System Assets (CC0), entpackt in
`~/.config/blender/5.3/extensions/.user/user_default/mpfb/data/`.

In der Cloud-Umgebung „Prinzessin 3D“ richtet ein Setup-Skript das alles automatisch ein
(Blender-Modul unter `/opt/princess-bl`). Danach:

```bash
/opt/princess-bl/bin/python tools/blender/build_princess.py build/princess.gltf
```

```bash
python3 tools/pack_gltf.py build prototype-v2/assets
```

Orte und Stoffmuster:

```bash
/opt/princess-bl/bin/python tools/blender/build_places.py build/places
```

```bash
for n in throne garden ball night; do python3 tools/pack_gltf.py build/places prototype-v2/assets place_$n; done
```

```bash
python3 tools/textures/make_textures.py prototype-v2/assets
```

## Als App auf GitHub Pages

`prototype-v2/app.html` ist dieselbe Seite wie das Artifact, mit eigenem HTML-Gerüst, App-Manifest und Service Worker
(`sw.js`, speichert App, Three.js und alle Modelle für die Offline-Nutzung). Nach Änderungen an `prototype-v2/index.html`:

```bash
python3 tools/make_pages.py
```

Bei geänderten Assets die Konstante `VERSION` in `prototype-v2/sw.js` hochzählen, damit installierte Apps neu laden.
Adresse nach dem Einschalten von Pages: https://halmood.github.io/prinzessinnen-dressing/

## Veröffentlichte Prototypen

- Prototyp 1: https://claude.ai/artifact/Js8V5sqsJNiqYynAampVUC
- Prototyp 2: https://claude.ai/artifact/CdhYmt5pNdauHG34soi7k2
- Phase-1-Analyse: https://claude.ai/artifact/HjHtshTMEwwvnoxDPod8sU
