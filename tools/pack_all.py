"""Packt Figur und alle Kleider aus dem Blender-Export und kopiert die Haut- und Augenvarianten.
Aufruf: python3 tools/pack_all.py <exportordner> <zielordner>"""
import sys, os, glob, shutil, subprocess
src, dst = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
for g in sorted(glob.glob(os.path.join(src, '*.gltf'))):
    name = os.path.splitext(os.path.basename(g))[0]
    subprocess.run([sys.executable, os.path.join(here, 'pack_gltf.py'), src, dst, name], check=True, stdout=subprocess.DEVNULL)
for f in glob.glob(os.path.join(src, 'skin_*.jpg')) + glob.glob(os.path.join(src, 'eye_*.png')):
    shutil.copy(f, dst)
for f in sorted(os.listdir(dst)):
    print(f"{os.path.getsize(os.path.join(dst, f)) / 1e6:7.2f} MB  {f}")
