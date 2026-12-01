"""Macht aus dem Blender-Export (gltf + bin + Bilder) Dateien, die ein Artifact ausliefern darf:
princess.json (glTF mit eingebettetem Puffer) plus Bilder als .png/.jpg."""
import json, base64, sys, os, shutil
src, dst = sys.argv[1], sys.argv[2]
name = sys.argv[3] if len(sys.argv) > 3 else "princess"
os.makedirs(dst, exist_ok=True)
j = json.load(open(os.path.join(src, name + '.gltf')))
for b in j['buffers']:
    data = open(os.path.join(src, b['uri']), 'rb').read()
    b['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(data).decode()
for im in j.get('images', []):
    jpg = os.path.splitext(im['uri'])[0] + '.jpg'
    if im['uri'].endswith('.png') and os.path.exists(os.path.join(src, jpg)):   # Haut als JPEG ausliefern
        im['uri'] = jpg; im['mimeType'] = 'image/jpeg'
    shutil.copy(os.path.join(src, im['uri']), os.path.join(dst, im['uri']))
json.dump(j, open(os.path.join(dst, name + '.json'), 'w'), separators=(',', ':'))
print({f: os.path.getsize(os.path.join(dst, f)) for f in os.listdir(dst)})
