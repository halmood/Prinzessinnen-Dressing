"""Macht aus dem Blender-Export (gltf + bin + Bilder) Dateien, die ein Artifact ausliefern darf:
<name>.json (glTF mit eingebettetem Puffer) plus Bilder als .png/.jpg.

Vorher wird das Modell mit gltfpack komprimiert (Quantisierung + EXT_meshopt_compression).
Das macht Figur und Kleider etwa sechsmal kleiner. Die Seite entpackt das mit dem
MeshoptDecoder von Three.js. Namen von Knoten und Materialien bleiben erhalten (-kn -km),
ebenso die Namen der Morph-Targets (-ke). Texturkoordinaten bleiben Gleitkommazahlen (-vtf),
weil die Seite Haut- und Augentexturen austauscht und sonst die Texturverschiebung fehlen würde.

gltfpack: GLTFPACK=/pfad/zu/gltfpack, sonst `gltfpack` im PATH, sonst `npx --yes gltfpack@1.3`.
Mit --raw wird nicht komprimiert."""
import json, base64, sys, os, shutil, subprocess, tempfile

args = [a for a in sys.argv[1:] if not a.startswith('--')]
raw = '--raw' in sys.argv
src, dst = args[0], args[1]
name = args[2] if len(args) > 2 else "princess"
os.makedirs(dst, exist_ok=True)


def gltfpack_cmd():
    if os.environ.get('GLTFPACK'):
        return [os.environ['GLTFPACK']]
    if shutil.which('gltfpack'):
        return ['gltfpack']
    return ['npx', '--yes', 'gltfpack@1.3']


src_gltf = os.path.join(src, name + '.gltf')
with tempfile.TemporaryDirectory() as tmp:
    if raw:
        j = json.load(open(src_gltf))
        base = src
    else:
        out = os.path.join(tmp, name + '.gltf')
        subprocess.run(gltfpack_cmd() + ['-i', src_gltf, '-o', out, '-cc', '-kn', '-km', '-ke', '-vtf'],
                       check=True, stdout=subprocess.DEVNULL)
        j = json.load(open(out))
        base = tmp
        # gltfpack hängt jedes Netz an einen neuen, namenlosen Knoten unter dem benannten.
        # Die Seite sucht Netze aber über ihren Namen (body, eyes, hair_*, dress_*_skirt …):
        # Name zurück an das Netz, der leere Elternknoten heißt dann <name>_grp.
        for n in j['nodes']:
            kids = n.get('children', [])
            if n.get('name') and 'mesh' not in n and len(kids) == 1:
                c = j['nodes'][kids[0]]
                if 'mesh' in c and not c.get('name'):
                    c['name'] = n['name']; n['name'] = n['name'] + '_grp'
    # gltfpack legt zusätzlich einen leeren Ersatzpuffer ohne uri an (fallback); der bleibt, wie er ist.
    # Der Puffer mit den Daten ist immer der erste, so erwartet es toGLB() in der Seite.
    for b in j['buffers']:
        if 'uri' not in b:
            continue
        data = open(os.path.join(base, b['uri']), 'rb').read()
        b['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(data).decode()
    for im in j.get('images', []):
        jpg = os.path.splitext(im['uri'])[0] + '.jpg'
        if im['uri'].endswith('.png') and os.path.exists(os.path.join(src, jpg)):   # Haut als JPEG ausliefern
            im['uri'] = jpg; im['mimeType'] = 'image/jpeg'
        shutil.copy(os.path.join(src, im['uri']), os.path.join(dst, im['uri']))
json.dump(j, open(os.path.join(dst, name + '.json'), 'w'), separators=(',', ':'))
print(name, round(os.path.getsize(os.path.join(dst, name + '.json')) / 1e6, 2), 'MB')
