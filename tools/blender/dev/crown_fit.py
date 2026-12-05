"""Lage einer Krone auf dem Dutt abstimmen: rendert Varianten (Absenkung:Neigung) von der Seite und von vorne.
Aufruf: CROWN=crown_crown CANDS="0:0,0.01:-0.2" /opt/princess-bl/bin/python tools/blender/dev/crown_fit.py <prefix>
Die gewählten Werte kommen in index.html nach CROWN_FIT."""
import bpy, sys, math, os
from mathutils import Vector, Matrix
OUT = sys.argv[-1]
CROWN = os.environ.get("CROWN", "crown_crown")
CANDS = [tuple(float(x) for x in c.split(":")) for c in os.environ["CANDS"].split(",")]   # dz:phi
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "build", "princess.blend"))
keep = {'body', 'eyes', 'eyebrows', 'eyelashes', 'hair_bun', 'hair_bun_pearls', CROWN}
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in keep: o.hide_render = True
cr = bpy.data.objects[CROWN]
cr.modifiers.clear()
cv = [cr.matrix_world @ v.co for v in cr.data.vertices]; c = sum(cv, Vector()) / len(cv)
base = cr.matrix_world.copy()
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = 300
if not sc.world: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), 0, math.radians(30))); bpy.context.active_object.data.energy = 3
cam_d = bpy.data.cameras.new("c"); cam_d.lens = 85; cam = bpy.data.objects.new("c", cam_d); sc.collection.objects.link(cam); sc.camera = cam
tgt = Vector((0, -.01, 1.45))
k = 0
for dz, phi in CANDS:
    T = Matrix.Translation(c - Vector((0, 0, dz))) @ Matrix.Rotation(phi, 4, 'X') @ Matrix.Translation(-c)
    cr.matrix_world = T @ base
    for az in (90, 30):
        a = math.radians(az); cam.location = tgt + Vector((math.sin(a) * .6, -math.cos(a) * .6, .1))
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = f"{OUT}_{k}.png"; bpy.ops.render.render(write_still=True); k += 1
