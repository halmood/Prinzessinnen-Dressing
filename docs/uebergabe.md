# Übergabe: Prinzessinnen-Dressing

Stand: 02.12.2026. Diese Datei fasst den Arbeitsstand für eine neue Claude-Code-Session zusammen. Ausführlicher Hintergrund steht in `docs/projekt-kontext.md`.

## Start in der neuen Session

- **Umgebung:** „Prinzessin 3D“ wählen. Das Setup-Skript installiert Blender 5.3 (`bpy`) nach `/opt/princess-bl`, dazu MPFB2 2.0.18 und die MakeHuman System Assets (CC0).
- **Repository:** `halmood/prinzessinnen-dressing` auswählen, Branch `main`.
- **Prototyp (Artifact):** https://claude.ai/artifact/CdhYmt5pNdauHG34soi7k2 (Version 5). Beim Aktualisieren die URL als `url` angeben und vorher einmal mit `action: read` lesen.
- **Weitere Links:** Prototyp 1 https://claude.ai/artifact/Js8V5sqsJNiqYynAampVUC, Phase-1-Analyse https://claude.ai/artifact/HjHtshTMEwwvnoxDPod8sU

## Was die App heute kann

- **Figur:** MakeHuman-Figur mit dem Aussehen eines etwa 15-jährigen Mädchens. Sie lächelt, blinzelt und hat 6 Ausdrücke (Lächeln, Fröhlich, Verträumt, Überrascht, Zwinkern, Ruhig) als Morph-Targets aus den MPFB-Expression-Units.
- **Gesicht:** Augenfarbe (Blau, Grün, Braun, Grau) und Hautton (Hell, Mittel, Dunkel) wählbar
- **Frisuren:** Lange Haare (`long01`), Zopf (`braid01`) und ein eigener Dutt (`tools/blender/hairstyles.py`) mit Schläfenlocken und Perlenkranz, jeweils in 8 Haarfarben. Der Bob ist entfallen.
- **Kleider:** Ballkleid, A-Linie, Meerjungfrau, Empire, Tüllkleid und Sommerkleid. Die Röcke sind glatt und weich fallend. Dazu kommen Rüschen, Raffungen, Schleifen, Rosen, Perlen, Glitzer, Schleppe und Umhang.
- **Stoffe und Farben:** Satin, Brokat oder Samt in 8 Farben, Startfarbe ist Königsblau.
- **Kopfschmuck und Ketten:** Krone, Diadem und Blumenkranz; Perlenkette und Herzkette. Alles ist in Blender gebaut und hängt am Skelett.
- **Orte:** Thronsaal, Schlossgarten, Ballsaal und Sternennacht, in Blender gebaut und als eigene Dateien nachgeladen
- **Haltung und Bewegung:** Die Arme hängen locker, der Abstand richtet sich nach der Rockweite. Bewegungen: Winken, Drehen, Knicks und Tanzen.
- **Meine Outfits:** Bis zu 24 Outfits mit Vorschaubild, gespeichert im Browser des Geräts
- **App-Fassung:** `prototype-v2/app.html` mit Manifest und Service Worker, offline lokal getestet. GitHub Pages ist vorbereitet. Ob der Nutzer Pages eingeschaltet hat, ist unbekannt. Dazu muss das Repository öffentlich sein und Pages auf `main` / Root stehen. Die Session selbst kann Repository-Einstellungen nicht ändern.

## Build-Ablauf

```bash
/opt/princess-bl/bin/python tools/blender/build_princess.py build/princess.gltf
```

```bash
python3 tools/pack_all.py build prototype-v2/assets
```

```bash
/opt/princess-bl/bin/python tools/blender/build_places.py build/places
```

```bash
for n in throne garden ball night; do python3 tools/pack_gltf.py build/places prototype-v2/assets place_$n; done
```

```bash
python3 tools/textures/make_textures.py prototype-v2/assets
```

```bash
python3 tools/make_pages.py
```

`pack_gltf.py` (auch über `pack_all.py`) komprimiert jedes Modell vorher mit gltfpack 1.3 (Meshopt, Quantisierung). gltfpack kommt aus `GLTFPACK=<pfad>`, aus dem `PATH` oder per `npx --yes gltfpack@1.3`. Die Seite entpackt die Modelle mit dem `MeshoptDecoder` von Three.js.

`build_princess.py` schreibt `princess.gltf` (Figur, Haare, Kronen, Schmuck) und je Kleid eine Datei `dress_<id>.gltf`, außerdem `skin_*.jpg` und `eye_*.png`. Nach Änderungen an Assets die Konstante `VERSION` in `prototype-v2/sw.js` erhöhen und die Dateiliste `CORE` prüfen.

## Wichtige Fallstricke

- **Dateitypen:** Artifacts liefern kein `.glb`/`.gltf`/`.bin` aus. Modelle liegen deshalb als `.json` mit eingebettetem Base64-Puffer vor. Grenze: 16 MB pro Datei.
- **CSP:** Der Viewer blockiert `fetch` auf `data:`-Adressen. Die Seite dekodiert den Puffer deshalb selbst und baut im Speicher ein GLB (`toGLB()`), danach `loader.parse`. Tests immer mit CSP-Header `connect-src 'self'` laufen lassen.
- **Laden (05.12.2026):** Alle Modelle zusammen sind von 26,5 MB auf 3,7 MB geschrumpft. Das Startkleid wird gleichzeitig mit der Figur geholt, der Ladebildschirm verschwindet erst, wenn es sitzt. Danach lädt die Seite still alle übrigen Kleider, Orte, Augen- und Hauttexturen vor. Beim Kleiderwechsel bleibt das alte Kleid sichtbar, bis das neue fertig ist. Haut und Augen werden erst getauscht, wenn das Bild geladen ist.
- **gltfpack-Eigenheiten:** gltfpack hängt jedes Netz an einen neuen, namenlosen Knoten. `pack_gltf.py` gibt dem Netz deshalb seinen Namen zurück, der Elternknoten heißt `<name>_grp`. Texturkoordinaten bleiben Gleitkommazahlen (`-vtf`). Sonst bräuchten ausgetauschte Haut- und Augentexturen die Texturverschiebung von gltfpack, und die Augen wären leer.
- **Dutt (hairstyles.py):** Haarkappe per Raycast vom Haaransatz (Tabelle `HAIRLINE`, Höhe relativ zu den Brauen je Azimut, Ohr bei etwa 75° bis 90°) zum Dutt. Textur-v läuft entlang der Strähne, darum muss der Auslauf am Ansatz in der Textur sehr kurz sein (v < 0,02). Perlen am Dutt sind ein eigenes Objekt `hair_bun_pearls`, die Seite blendet alle `hair_<frisur>_*`-Schmuckteile mit der Frisur ein. Vorschau ohne Browser: `tools/blender/dev/preview_hair.py` (Cycles, etwa 5 Sekunden für 4 Ansichten, braucht `build/princess.blend`). Der Haaransatz hinten folgt der dunkleren Kopfhaut der MakeHuman-Hauttextur, sonst wirken Stellen kahl. Die Fülle der Kappe wächst nach Zentimetern ab dem Ansatz, die Kappe wird danach geglättet.
- **Kronen je Frisur:** Die Kronen sind für die langen Haare gebaut. Für den Dutt setzt die Seite sie tiefer und neigt sie hinten ab (`CROWN_FIT` in `index.html`, Werte mit `tools/blender/dev/crown_fit.py` abgestimmt). Weil die Modelle quantisiert sind, rechnet `fitCrowns()` über die Knochenmatrizen in Modellkoordinaten um.
- **Kleider:** Sie werden nachgeladen und per Knochennamen neu an das Skelett der Figur gebunden (`loadDress()`).
- **Kleider an der Taille:** Der Rumpf liegt nicht mittig auf y = 0, der Bauch ragt weiter vor als der Rücken. `ring_ellipse(z)` misst deshalb Breite, Tiefe und Mitte (`WAIST_CY`, etwa −4 cm) des Rumpfquerschnitts. Rockbund, Gürtel, Perlen, Schleifen und Rosen sitzen um diese Mitte, der Rock blendet nach unten auf die Achse über. Ohne das stand der Rock hinten ab und von oben war der Po zu sehen. Die Kleider bekommen ihre Gewichte von den 6 nächsten Körperpunkten (`skin_weights()`, ohne Unterarm und Hand), damit sie Becken und Beinen folgen.
- **Gesichtsausdrücke:** Starke Mundwinkel-Werte und `mouth-open` wirken albern, weil Zähne fehlen. Die Werte in `EXPRESSIONS` klein halten.
- **Wimpern und Brauen:** Jeder Streifen folgt starr dem Hautpunkt an seiner Wurzel, sonst entstehen beim Zwinkern abstehende Striche.
- **Haartexturen:** Sie werden in Graustufen umgewandelt und an den deckenden Pixeln normiert (5. und 95. Perzentil). Sonst wirken helle Haarfarben kahl.
- **Stoffsimulation:** Sie wird nicht mehr verwendet, weil die Tochter die Röcke damit „knittrig“ fand. Die Funktionen stehen noch im Skript.
- **Leistung:** Keine `transmission` in Materialien verwenden, sie verdoppelt die Renderkosten.
- **Tests:** Playwright mit SwiftShader schafft nur etwa 2 Bilder pro Sekunde. Bewegungen und Ausdrücke deshalb über die Test-Hooks `window.__moveU` und `window.__exprTest` einfrieren. Skripte, die dafür Three.js von jsDelivr auf `node_modules/three@0.170.0` umleiten, lagen im Scratchpad und sind in einer neuen Session neu zu schreiben.
- **Netz und GitHub:** jsDelivr ist aus der Session nicht erreichbar, im Browser des Nutzers schon. Neue GitHub-Repositories oder Repository-Einstellungen kann die Session nicht anlegen bzw. ändern.

## Offene Punkte

1. Rückmeldung von Nutzer und Tochter zu den sanfteren Ausdrücken und zur Version 5 einholen.
2. Weitere eigene Frisuren nach dem Muster des Dutts: Flechtkrone und lange Locken. Rückmeldung der Tochter zum Dutt abwarten (Locken an den Schläfen, Perlen, Haaransatz).
3. Rötliche Augenlider der MakeHuman-Hauttextur abmildern; Hautton „Mittel“ ist kaum dunkler als „Hell“.
4. Die Rüschen am Ballkleid wirken noch etwas steif.
5. Prüfen, ob GitHub Pages aktiv ist und die installierte App offline startet: https://halmood.github.io/prinzessinnen-dressing/
6. Optional ein Vorschaubild für die Artifact-Galerie.

## Arbeitsweise mit dem Nutzer

- Alles auf Deutsch. Rückfragen immer nur eine auf einmal stellen. Keine Formulierungen nach dem Muster „nicht X, sondern Y“.
- Der Nutzer arbeitet vom Android-Handy. Ergebnisse als Artifact-Link liefern und jeden Stand auf GitHub pushen.
- Die Tochter gibt das ästhetische Feedback. Dafür kurze, schriftlich beantwortbare Fragen formulieren.

## Startprompt für die neue Session

> Wir arbeiten am Projekt Prinzessinnen-Dressing im Repository halmood/prinzessinnen-dressing. Lies zuerst docs/uebergabe.md und docs/projekt-kontext.md. Der aktuelle Prototyp ist https://claude.ai/artifact/CdhYmt5pNdauHG34soi7k2. Prüfe, ob die Blender-Umgebung unter /opt/princess-bl bereit ist, und frag mich dann, woran wir weitermachen.
