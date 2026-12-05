"""Vorschau einer eigenen Frisur ohne Browser (Cycles, etwa 5 Sekunden für 4 Ansichten).
Voraussetzung: build/princess.blend aus build_princess.py.
Aufruf: /opt/princess-bl/bin/python tools/blender/dev/preview_hair.py <ausgabe-prefix>
Umgebung: AZS=0,45,100,180 (Blickwinkel), DIST=.62, SOLID=1 (Volltonfarbe statt Textur), MARK=1 (Haaransatz-Punkte rot)."""
import bpy, sys, math, os
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import hairstyles
OUT = sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "build", "princess.blend"))
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
body = bpy.data.objects['body']
brow = max((bpy.data.objects['eyebrows'].matrix_world @ v.co).z for v in bpy.data.objects['eyebrows'].data.vertices)
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in ('body', 'eyes', 'eyebrows', 'eyelashes'):
        o.hide_render = True
ob = hairstyles.build_bun(body, rig, brow, (0, -.022, 1.43))
import os
m = ob.data.materials[0]; nt = m.node_tree
tex = [n for n in nt.nodes if n.type == 'TEX_IMAGE'][0]; p = nt.nodes.get("Principled BSDF")
if os.environ.get("SOLID"):
    for l in list(nt.links):
        if l.to_node == p: nt.links.remove(l)
    p.inputs["Base Color"].default_value = (0, .3, 1, 1)
else:
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1
    mix.inputs[7].default_value = (.85, .62, .28, 1)
    nt.links.new(tex.outputs["Color"], mix.inputs[6]); nt.links.new(mix.outputs[2], p.inputs["Base Color"])
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = 360
if not sc.world: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), 0, math.radians(30))); bpy.context.active_object.data.energy = 3
cam_d = bpy.data.cameras.new("c"); cam_d.lens = 85; cam = bpy.data.objects.new("c", cam_d); sc.collection.objects.link(cam); sc.camera = cam
tgt = Vector((0, -.02, 1.42))
AZS = [int(x) for x in os.environ.get("AZS", "0,45,100,180").split(",")]
D = float(os.environ.get("DIST", ".62"))
if os.environ.get("MARK"):
    for azd in range(0, 181, 15):
        a = math.radians(azd); z = brow + hairstyles.interp(hairstyles.HAIRLINE, azd)
        hh = hairstyles.Head(body, (0, -.022, 1.43)); pp, _ = hh.hit(hh.dir_at_height(a, z))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.002, location=pp)
        mm = bpy.data.materials.new("r"); mm.diffuse_color = (1, 0, 0, 1); mm.use_nodes = True
        mm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 0, 0, 1)
        mm.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 0, 0, 1)
        mm.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2
        bpy.context.active_object.data.materials.append(mm)
for k, az in enumerate(AZS):
    a = math.radians(az); d = D
    cam.location = tgt + Vector((math.sin(a) * d, -math.cos(a) * d, .06))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f"{OUT}_{k}.png"; bpy.ops.render.render(write_still=True)
