"""Baut die vier Orte als eigene glTF-Dateien: Thronsaal, Schlossgarten, Ballsaal, Balkon bei Nacht.

Aufruf:  python build_places.py <ausgabeordner>
Die Prinzessin steht im Ursprung und blickt nach -Y (Blender). Kulissen liegen hinter ihr (+Y).
"""
import bpy, bmesh, sys, math, os, random
from mathutils import Vector

OUT = sys.argv[-1]
os.makedirs(OUT, exist_ok=True)
random.seed(3)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, color, rough=.6, metal=0., emit=None, strength=4.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m

def finish(o, m, smooth=True):
    o.data.materials.clear(); o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o

def apply_all(o):
    bpy.context.view_layer.objects.active = o
    for md in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)
    return o

def box(loc, size, m, bevel=.02, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("b", 'BEVEL'); b.width = bevel; b.segments = 2; apply_all(o)
    return finish(o, m, smooth=False)

def cyl(loc, r, h, m, n=32, r2=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=h, location=loc, rotation=rot)
    return finish(bpy.context.active_object, m)

def sph(loc, r, m, scale=(1, 1, 1), seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(6, seg // 2), radius=r, location=loc)
    o = bpy.context.active_object; o.scale = scale; bpy.ops.object.transform_apply(scale=True)
    return finish(o, m)

def torus(loc, R, r, m, rot=(0, 0, 0), arc=None, seg=48):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=10, location=loc, rotation=rot)
    o = bpy.context.active_object
    if arc:  # nur einen Bogen behalten (obere Hälfte)
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4 and arc == 'upper'], context='VERTS')
        bm.to_mesh(o.data); bm.free()
    return finish(o, m)

def lathe(profile, loc, m, n=48):
    """Rotationskörper aus [(radius, höhe)]."""
    bm = bmesh.new()
    rows = [[bm.verts.new((math.cos(2 * math.pi * i / n) * r, math.sin(2 * math.pi * i / n) * r, z)) for i in range(n)] for r, z in profile]
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    me = bpy.data.meshes.new("lathe"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("lathe", me); bpy.context.collection.objects.link(o); o.location = loc
    return finish(o, m)

def disk(r, z, m, n=96, loc=(0, 0)):
    bpy.ops.mesh.primitive_circle_add(vertices=n, radius=r, fill_type='NGON', location=(loc[0], loc[1], z))
    return finish(bpy.context.active_object, m, smooth=False)

def fluted_column(x, y, h, stone, gold, r=.2):
    bm = bmesh.new()
    n = 32
    ring = lambda z: [bm.verts.new((x + math.cos(2 * math.pi * i / n) * (r if i % 2 == 0 else r * .9),
                                     y + math.sin(2 * math.pi * i / n) * (r if i % 2 == 0 else r * .9), z)) for i in range(n)]
    a, b = ring(.3), ring(h - .3)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    me = bpy.data.meshes.new("col"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("col", me); bpy.context.collection.objects.link(o); finish(o, stone)
    box((x, y, .15), (r * 2.6, r * 2.6, .3), stone, .03)
    torus((x, y, .32), r * 1.02, .035, gold)
    box((x, y, h - .12), (r * 2.8, r * 2.8, .24), stone, .03)
    torus((x, y, h - .3), r * 1.02, .04, gold)
    lathe([(r * .95, h - .3), (r * 1.25, h - .2), (r * 1.3, h - .24)], (x, y, 0), gold)

def arch_window(x, y, w, h, z0, glass, frame):
    """Hohes Rundbogenfenster: leuchtende Scheibe mit Goldrahmen."""
    bm = bmesh.new()
    pts = [(-w / 2, 0), (w / 2, 0), (w / 2, h - w / 2)]
    pts += [(math.cos(t) * w / 2, h - w / 2 + math.sin(t) * w / 2) for t in [math.pi * k / 16 for k in range(1, 16)]]
    pts += [(-w / 2, h - w / 2)]
    vs = [bm.verts.new((x + px, y, z0 + pz)) for px, pz in pts]
    bm.faces.new(vs)
    me = bpy.data.meshes.new("win"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("win", me); bpy.context.collection.objects.link(o); finish(o, glass, smooth=False)
    cu = bpy.data.curves.new("fr", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .04
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1); sp.use_cyclic_u = True
    for p, (px, pz) in zip(sp.points, pts): p.co = (x + px, y - .02, z0 + pz, 1)
    fo = bpy.data.objects.new("frame", cu); bpy.context.collection.objects.link(fo); cu.materials.append(frame)
    # Sprossen
    box((x, y - .02, z0 + h / 2), (.04, .04, h), frame, 0)
    box((x, y - .02, z0 + h * .45), (w, .04, .04), frame, 0)

def banner(x, y, z, w, h, cloth, gold):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=24, size=1, location=(x, y, z), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.active_object; o.scale = (w, h, 1); bpy.ops.object.transform_apply(scale=True, rotation=True)
    for v in o.data.vertices:
        t = (v.co.z - (z - h / 2)) / h
        v.co.y += .04 * math.sin(v.co.x / w * 2 * math.pi * 2 + t * 3)
        if t < .12:   # Schwalbenschwanz unten
            v.co.z += (.12 - t) * h * (1 - abs(v.co.x - x) / (w / 2)) * .9
    finish(o, cloth)
    box((x, y - .03, z + h / 2 + .03), (w + .12, .05, .05), gold, .01)
    # Wappen: goldene Krone als Raute
    box((x, y - .05, z + .05), (w * .35, .02, w * .35), gold, .01, rot=(0, math.pi / 4, 0))

def candle(x, y, z, wax, flame):
    cyl((x, y, z + .1), .025, .2, wax, 12)
    sph((x, y, z + .23), .018, flame, (1, 1, 1.7), 10)

def chandelier(x, y, z, gold, flame, crystal):
    torus((x, y, z), .55, .02, gold)
    torus((x, y, z - .25), .3, .015, gold)
    for k in range(10):
        a = k / 10 * 2 * math.pi
        candle(x + math.cos(a) * .55, y + math.sin(a) * .55, z, mat("wax", (.98, .95, .88), .5), flame)
        sph((x + math.cos(a + .3) * .5, y + math.sin(a + .3) * .5, z - .1), .022, crystal, (1, 1, 1.6), 8)
    cyl((x, y, z + 1.2), .012, 2.4, gold, 8)

def hedge(loc, size, leaf):
    o = box(loc, size, leaf, .15)
    sub = o.modifiers.new("s", 'SUBSURF'); sub.levels = 2; apply_all(o)
    tex = bpy.data.textures.new("n", 'CLOUDS'); tex.noise_scale = .12
    d = o.modifiers.new("d", 'DISPLACE'); d.texture = tex; d.strength = .08; apply_all(o)
    for p in o.data.polygons: p.use_smooth = True
    return o

def rose_bush(x, y, s, leaf, colors):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=s, location=(x, y, s * .8))
    o = bpy.context.active_object
    tex = bpy.data.textures.new("n", 'CLOUDS'); tex.noise_scale = .15
    d = o.modifiers.new("d", 'DISPLACE'); d.texture = tex; d.strength = s * .25; apply_all(o)
    finish(o, leaf)
    for k in range(int(10 * s / .4)):
        a = random.uniform(0, 2 * math.pi); e = random.uniform(-.2, 1.1)
        p = Vector((x, y, s * .8)) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * s * 1.02
        sph(p, .045, random.choice(colors), (1, 1, .75), 10)

def export(name):
    path = os.path.join(OUT, f"place_{name}.gltf")
    bpy.ops.object.select_all(action='SELECT')
    # Kurven (Fensterrahmen) in Netze umwandeln
    for o in list(bpy.data.objects):
        if o.type == 'CURVE':
            bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target='MESH')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLTF_SEPARATE', export_apply=True, export_yup=True,
                              export_materials='EXPORT', export_texcoords=False)
    n = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == 'MESH')
    print("PLACE", name, n, "verts")

# ---------------- Thronsaal ----------------
reset()
stone = mat("stone", (.5, .43, .36), .75); stone2 = mat("stone_dark", (.33, .27, .22), .7)
gold = mat("gold", (1, .76, .33), .25, 1)
red = mat("velvet_red", (.5, .04, .1), .85)
glass = mat("window", (.7, .8, 1), .2, emit=(.75, .85, 1), strength=1.2)
flame = mat("flame", (1, .7, .3), .5, emit=(1, .65, .25), strength=12)
disk(9, 0, stone2)
for r_, m_ in ((7, stone), (5, stone2), (3.2, stone)):
    disk(r_, .002 + (7 - r_) * .0005, m_)
box((0, 1.8, .004), (1.3, 11, .008), red, 0)
for sx in (-1, 1):
    box((sx * .62, 1.8, .006), (.06, 11, .01), gold, 0)
box((0, 4.6, .12), (3.6, 1.6, .24), stone, .02)
box((0, 4.8, .3), (3.0, 1.2, .2), stone, .02)
box((0, 4.6, .245), (1.3, 1.6, .02), red, 0)
# Thron
box((0, 4.9, .62), (1.0, .8, .45), red, .06)
box((0, 5.3, 1.5), (1.1, .16, 2.0), gold, .03)
box((0, 5.2, 1.4), (.86, .08, 1.6), red, .04)
torus((0, 5.3, 2.5), .55, .06, gold, rot=(math.pi / 2, 0, 0), arc='upper')
sph((0, 5.28, 3.1), .1, gold)
for sx in (-1, 1):
    box((sx * .55, 4.85, .95), (.12, .8, .12), gold, .03)
    cyl((sx * .55, 4.55, .7), .05, .5, gold, 12)
for x in (-2.4, 2.4):
    for y in (0.0, 2.2, 4.4):
        fluted_column(x, y, 5.0, stone, gold)
box((0, 6.4, 3.5), (14, .3, 7), stone, 0)
for x in (-3.2, 0, 3.2):
    arch_window(x, 6.22, 1.4, 3.4, 1.4, glass, gold)
for x in (-2.4, 2.4):
    for y in (1.1, 3.3):
        banner(x, y, 3.2, .8, 2.2, red, gold)
for sx in (-1, 1):
    cyl((sx * 1.5, 4.2, .6), .04, 1.2, gold, 10)
    for k in (-1, 0, 1):
        candle(sx * 1.5 + k * .12, 4.2, 1.2, mat("wax", (.98, .95, .88), .5), flame)
export("throne")

# ---------------- Schlossgarten ----------------
reset()
grass = mat("grass", (.3, .55, .22), .9); leaf = mat("leaf", (.16, .38, .14), .85)
path = mat("path", (.62, .56, .46), .9); stone = mat("stone", (.68, .66, .62), .6)
water = mat("water", (.45, .65, .85), .05)
roses = [mat("rose_red", (.8, .1, .2), .5), mat("rose_pink", (1, .55, .7), .5), mat("rose_white", (1, .98, .95), .5)]
disk(12, 0, grass)
disk(1.3, .003, path)
box((0, 4.5, .003), (1.2, 7, .006), path, 0)
for sx in (-1, 1):
    hedge((sx * 2.6, 3.0, .6), (.9, 6, 1.2), leaf)
    hedge((sx * 4.5, 7.5, .9), (3, 1, 1.8), leaf)
    for y in (-.5, 1.5, 3.5):
        rose_bush(sx * 1.7, y, .35, leaf, roses)
    # Formschnitt-Bäumchen in Töpfen
    lathe([(.18, 0), (.25, .4), (.22, .45)], (sx * 1.5, 5.4, 0), stone)
    cyl((sx * 1.5, 5.4, .8), .03, .8, mat("wood", (.35, .22, .12), .8), 8)
    sph((sx * 1.5, 5.4, 1.35), .35, leaf)
# Brunnen
lathe([(1.2, 0), (1.25, .35), (1.15, .4), (1.1, .1)], (0, 6.5, 0), stone, 64)
disk(1.1, .3, water, 64, loc=(0, 6.5))
lathe([(.15, 0), (.12, 1.0), (.5, 1.1), (.55, 1.2), (.45, 1.25), (.1, 1.3), (.08, 1.8), (.25, 1.85), (.05, 2.0)], (0, 6.5, 0), stone)
disk(.48, 1.21, water, 48, loc=(0, 6.5))
# Rosenbogen hinter der Prinzessin
torus((0, 2.4, 1.6), 1.2, .05, stone, rot=(math.pi / 2, 0, 0), arc='upper')
for sx in (-1, 1):
    cyl((sx * 1.2, 2.4, .8), .05, 1.6, stone, 12)
for k in range(26):
    a = math.pi * k / 25
    p = Vector((math.cos(a) * 1.2, 2.4, 1.6 + math.sin(a) * 1.2))
    sph(p + Vector((random.uniform(-.05, .05), -.06, random.uniform(-.05, .05))), .07, leaf, (1, .7, 1), 8)
    sph(p + Vector((random.uniform(-.06, .06), -.1, random.uniform(-.06, .06))), .05, random.choice(roses), (1, 1, .75), 10)
export("garden")

# ---------------- Ballsaal ----------------
reset()
m1 = mat("marble_light", (.78, .72, .7), .15); m2 = mat("marble_rose", (.55, .36, .4), .15)
pil = mat("pillar", (.8, .7, .72), .35); gold = mat("gold", (1, .76, .33), .25, 1)
curtain = mat("curtain", (.55, .12, .3), .8)
flame = mat("flame", (1, .75, .35), .5, emit=(1, .7, .3), strength=12)
crystal = mat("crystal", (.95, .97, 1), .02, emit=(1, .95, .85), strength=.6)
bm = bmesh.new()
T = .7
for i in range(-12, 13):
    for j in range(-10, 16):
        if (i * T) ** 2 + (j * T) ** 2 > 81: continue
        vs = [bm.verts.new((i * T + dx, j * T + dy, 0)) for dx, dy in ((0, 0), (T, 0), (T, T), (0, T))]
        f = bm.faces.new(vs); f.material_index = (i + j) % 2
me = bpy.data.meshes.new("floor"); bm.to_mesh(me); bm.free()
fl = bpy.data.objects.new("floor", me); bpy.context.collection.objects.link(fl)
me.materials.append(m1); me.materials.append(m2)
for k in range(9):
    a = math.pi * (.08 + .84 * k / 8)
    x, y = math.cos(a) * 4.2, math.sin(a) * 4.2 + .8
    fluted_column(x, y, 5.5, pil, gold, .18)
    if k < 8:
        a2 = math.pi * (.08 + .84 * (k + .5) / 8)
        cx, cy = math.cos(a2) * 4.35, math.sin(a2) * 4.35 + .8
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=6, size=1, location=(cx, cy, 2.75), rotation=(math.pi / 2, 0, a2 - math.pi / 2))
        o = bpy.context.active_object; o.scale = (1.5, 5.2, 1); bpy.ops.object.transform_apply(scale=True, rotation=True)
        for v in o.data.vertices:
            off = .08 * math.sin(len(o.data.vertices) and (v.co.x * 9 + v.co.y * 9))
            v.co.x += off * math.cos(a2); v.co.y += off * math.sin(a2)
        finish(o, curtain)
# Freitreppe hinten
for s_ in range(6):
    box((0, 4.2 + s_ * .35, .09 + s_ * .18), (3.2 - s_ * .1, .36, .18), m1, .01)
for sx in (-1, 1):
    box((sx * 1.7, 5.0, .7), (.15, 2.2, .1), gold, .02, rot=(-.45, 0, 0))
chandelier(0, 1.5, 3.6, gold, flame, crystal)
chandelier(-2.2, 3.2, 3.9, gold, flame, crystal)
chandelier(2.2, 3.2, 3.9, gold, flame, crystal)
export("ball")

# ---------------- Balkon bei Nacht ----------------
reset()
stone = mat("stone_night", (.36, .36, .44), .7); dark = mat("castle", (.12, .12, .2), .9)
win = mat("lit_window", (1, .8, .45), .5, emit=(1, .75, .4), strength=6)
lamp = mat("lantern", (1, .85, .5), .4, emit=(1, .8, .45), strength=10)
iron = mat("iron", (.1, .1, .12), .4, .8)
disk(3.2, 0, stone, 96)
disk(14, -.4, mat("night_ground", (.06, .08, .14), .95))
# Balustrade im Halbkreis hinter und neben der Prinzessin
R = 3.0
for k in range(40):
    a = math.pi * (-.15 + 1.3 * k / 39)
    x, y = math.cos(a) * R, math.sin(a) * R
    lathe([(.05, 0), (.07, .1), (.045, .25), (.075, .5), (.05, .72), (.06, .8)], (x, y, 0), stone, 12)
pts = [(math.cos(math.pi * (-.15 + 1.3 * k / 60)) * R, math.sin(math.pi * (-.15 + 1.3 * k / 60)) * R) for k in range(61)]
for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
    box(((x0 + x1) / 2, (y0 + y1) / 2, .86), (math.hypot(x1 - x0, y1 - y0) + .02, .16, .1), stone, .01,
        rot=(0, 0, math.atan2(y1 - y0, x1 - x0)))
for a in (-.15, .5, 1.15):
    a *= math.pi
    x, y = math.cos(a) * R, math.sin(a) * R
    box((x, y, .5), (.22, .22, 1.0), stone, .02)
    cyl((x, y, 1.15), .02, .3, iron, 8)
    sph((x, y, 1.38), .09, lamp, (1, 1, 1.3), 12)
# Schloss in der Ferne
for (x, y, w, h) in [(-6, 14, 3, 6), (-2, 16, 2.4, 9), (2.5, 15, 3.2, 7), (6.5, 13, 2, 5), (0, 18, 5, 5)]:
    box((x, y, h / 2 - .4), (w, w, h), dark, 0)
    cyl((x, y, h - .4 + 1.2), w * .62, 2.4, dark, 16, r2=0)
    for wz in range(2, int(h) - 1, 2):
        box((x + random.uniform(-.4, .4) * w / 2, y - w / 2 - .01, wz), (.25, .02, .45), win, 0)
export("night")
