"""Baut die Prinzessin headless mit MPFB2 und exportiert ein GLB.

Aufruf:  python build_princess.py <ausgabe.glb>
Enthält: Körper (Haut, Augen, Wimpern, Brauen), 3 MakeHuman-Frisuren und den eigenen Dutt, 4 Kleider, Schuhe.
Alles hängt am selben game_engine-Skelett; der Browser blendet Varianten ein und aus.
"""
import bpy, bmesh, addon_utils, sys, math, os, time
from mathutils import Vector

addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.exportservice import ExportService
from bl_ext.user_default.mpfb.services.assetservice import AssetService

OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- Grundfigur ----------
info = HumanService._create_default_human_info_dict()
info["phenotype"].update(gender=0.0, age=0.30, muscle=0.3, weight=0.38, proportions=1.0, height=0.6, cupsize=0.42, firmness=0.6)
info["phenotype"]["race"] = {"asian": 0.1, "caucasian": 0.9, "african": 0.0}
info.update(rig="game_engine", eyes="high-poly/high-poly.mhclo", eyebrows="eyebrow001/eyebrow001.mhclo",
            eyelashes="eyelashes01/eyelashes01.mhclo", hair="",
            skin_mhmat="young_caucasian_female/young_caucasian_female.mhmat",
            skin_material_type="MAKESKIN", eyes_material_type="MAKESKIN")
# Gesicht etwas weicher und märchenhafter (Ziel-Namen aus MPFB data/targets)
FACE = {  # Regler -> Stärke (0..1); märchenhafter: größere, offenere Augen, weiches Kinn, kleine Nase
    "eye-scale-incr": .55, "eye-height2-incr": .45, "eye-corner2-up": .3, "eye-trans-up": .1,
    "cheek-volume-incr": .35, "cheek-bones-decr": .2,
}
info["targets"] = [{"target": side + k, "value": v} for k, v in FACE.items() for side in ("l-", "r-")] + [
    {"target": t, "value": v} for t, v in {
        "head-age-decr": .35, "head-oval": .45, "head-scale-vert-decr": .1,
        "chin-width-decr": .35, "chin-prominent-decr": .25, "chin-height-decr": .2, "chin-bones-decr": .3,
        "nose-scale-horiz-decr": .35, "nose-scale-depth-decr": .3, "nose-point-up": .35, "nose-point-width-decr": .3,
        "mouth-lowerlip-volume-incr": .3, "mouth-upperlip-volume-incr": .25, "mouth-cupidsbow-incr": .45, "mouth-angles-up": .35,
        "mouth-scale-horiz-decr": .15, "measure-neck-height-incr": .25, "measure-neck-circ-decr": .25,
    }.items()]
s = HumanService.get_default_deserialization_settings()
s["subdiv_levels"] = 0
s["load_clothes"] = False
body = HumanService.deserialize_from_dict(info, s)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]

HAIRS = ["long01", "braid01", "ponytail01"]   # Bob ersetzt durch den eigenen Dutt (hairstyles.py)
for h in HAIRS:
    p = AssetService.find_asset_absolute_path(f"{h}/{h}.mhclo", asset_subdir="hair")
    HumanService.add_mhclo_asset(p, body, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN")

for img in bpy.data.images:
    if img.name.startswith("brown_eye"):
        img.filepath = img.filepath.replace("brown_eye.png", "blue_eye.png"); img.reload()
# Gesichtsbewegungen (MPFB-Expression-Units, CC0) als spätere Morph-Targets laden
from bl_ext.user_default.mpfb.services.targetservice import TargetService
EXPR = ["eye-left-closure", "eye-right-closure", "eye-left-opened-up", "eye-right-opened-up", "eye-left-slit", "eye-right-slit",
        "eyebrows-left-up", "eyebrows-right-up", "eyebrows-left-inner-up", "eyebrows-right-inner-up",
        "eyebrows-left-down", "eyebrows-right-down", "mouth-corner-puller", "mouth-upward-retraction",
        "mouth-open", "mouth-elevation", "mouth-pursing", "mouth-depression"]
EXPR_DIR = os.path.join(os.path.dirname(AssetService.find_asset_absolute_path("long01/long01.mhclo", asset_subdir="hair")), "..", "..")
import glob
for e in EXPR:
    hits = glob.glob(os.path.expanduser("~/.config/blender/5.3/extensions/user_default/mpfb/data/targets/expression/units/caucasian/" + e + ".target.gz"))
    TargetService.load_target(body, hits[0], weight=0.0, name="x_" + e)

ExportService.bake_modifiers_remove_helpers(body, bake_masks=True, bake_subdiv=False, remove_helpers=True)
import numpy as np
def flatten_keep_expressions(o):
    """Alle Körperform-Regler einbacken, nur die x_-Gesichtsbewegungen als relative Shape Keys behalten."""
    kbs = o.data.shape_keys.key_blocks
    n = len(o.data.vertices)
    keep = {}
    for kb in kbs:
        if kb.name.startswith("x_"):
            kb.value = 0.0
    bpy.context.view_layer.objects.active = o
    o.shape_key_add(name="final", from_mix=True)
    F = np.empty(n * 3, dtype=np.float32); kbs["final"].data.foreach_get("co", F)
    for kb in kbs:
        if kb.name.startswith("x_"):
            a = np.empty(n * 3, dtype=np.float32); kb.data.foreach_get("co", a)
            b = np.empty(n * 3, dtype=np.float32); kb.relative_key.data.foreach_get("co", b)
            keep[kb.name] = a - b
    o.shape_key_clear()
    o.data.vertices.foreach_set("co", F); o.data.update()
    o.shape_key_add(name="Basis", from_mix=False)
    for name, d in keep.items():
        k = o.shape_key_add(name=name, from_mix=False); k.data.foreach_set("co", F + d); k.value = 0.0
    return keep
EXPR_DELTAS = flatten_keep_expressions(body)

# Übrige Formschlüssel (Shape Keys) einbacken, damit die Datei schlank bleibt
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.data.shape_keys and o != body:
        bpy.context.view_layer.objects.active = o
        o.shape_key_add(name="final", from_mix=True)
        for kb in list(o.data.shape_keys.key_blocks):
            if kb.name != "final":
                o.shape_key_remove(kb)
        o.shape_key_remove(o.data.shape_keys.key_blocks["final"])

body.name = "body"
for o in bpy.data.objects:
    if o.type != 'MESH' or o == body:
        continue
    for h in HAIRS:
        if h in o.name:
            o.name = f"hair_{h}"
    for k in ("high-poly", "eyelashes", "eyebrow"):
        if k in o.name:
            o.name = {"high-poly": "eyes", "eyelashes": "eyelashes", "eyebrow": "eyebrows"}[k]

# ---------- Lippen- und Wangenfarbe direkt in die Hauttextur malen ----------
import numpy as np
def paint_makeup(skin):
    W, Hh = skin.size
    px = np.empty(W * Hh * 4, dtype=np.float32); skin.pixels.foreach_get(px); px = px.reshape(Hh, W, 4)
    me = body.data; uvl = me.uv_layers.active.data
    lips = body.vertex_groups.get("lips")
    lip_set = {v.index for v in me.vertices if lips and any(g.group == lips.index and g.weight > .5 for g in v.groups)}
    mask = np.zeros((Hh, W), dtype=np.float32)
    for poly in me.polygons:
        if not all(vi in lip_set for vi in poly.vertices):
            continue
        uvs = [uvl[li].uv for li in poly.loop_indices]
        for k in range(1, len(uvs) - 1):
            tri = np.array([[uvs[0].x * W, uvs[0].y * Hh], [uvs[k].x * W, uvs[k].y * Hh], [uvs[k + 1].x * W, uvs[k + 1].y * Hh]])
            x0, y0 = np.floor(tri.min(0)).astype(int); x1, y1 = np.ceil(tri.max(0)).astype(int)
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            P = np.stack([xs + .5, ys + .5], -1)
            a_, b_, c_ = tri
            v0, v1, v2 = b_ - a_, c_ - a_, P - a_
            d = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(d) < 1e-9: continue
            u = (v2[..., 0] * v1[1] - v1[0] * v2[..., 1]) / d
            w = (v0[0] * v2[..., 1] - v2[..., 0] * v0[1]) / d
            inside = (u >= 0) & (w >= 0) & (u + w <= 1)
            mask[ys[inside].clip(0, Hh - 1), xs[inside].clip(0, W - 1)] = 1
    # weiche Kante
    for _ in range(4):
        mask = (mask + np.roll(mask, 1, 0) + np.roll(mask, -1, 0) + np.roll(mask, 1, 1) + np.roll(mask, -1, 1)) / 5
    rose = np.array([.78, .32, .38], dtype=np.float32)
    k = (mask * .3)[..., None]
    px[..., :3] = px[..., :3] * (1 - k) + (px[..., :3] * rose * 1.25) * k
    # Wangen: Punkt unter dem äußeren Augenwinkel, weich verlaufend
    eyes = bpy.data.objects.get("eyes")
    ev = [eyes.matrix_world @ v.co for v in eyes.data.vertices]
    bw = body.matrix_world
    for side in (1, -1):
        sv = [v for v in ev if v.x * side > 0]
        c = sum(sv, Vector()) / len(sv)
        target = c + Vector((side * .014, -.014, -.045))
        best = min(range(len(me.vertices)), key=lambda i: ((bw @ me.vertices[i].co) - target).length)
        loops = [l for l in me.loops if l.vertex_index == best]
        uv = uvl[loops[0].index].uv
        cx, cy = uv.x * W, uv.y * Hh
        r = W * .013
        yy, xx = np.mgrid[0:Hh, 0:W]
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))).astype(np.float32)[..., None] * .1
        px[..., :3] = px[..., :3] * (1 - g) + np.array([.95, .55, .58], dtype=np.float32) * g
    skin.pixels.foreach_set(px.ravel()); skin.update()
SKIN_MAIN = [i for i in bpy.data.images if "female" in i.name][0]
paint_makeup(SKIN_MAIN)
# Weitere Hauttöne (gleiche UVs) und Augenfarben als eigene Dateien für den Browser
SKDIR = os.path.expanduser("~/.config/blender/5.3/extensions/.user/user_default/mpfb/data/skins")
EXTRA_IMG = {}
for key, sub in (("skin_medium", "young_asian_female"), ("skin_dark", "young_african_female")):
    f = sorted(glob.glob(os.path.join(SKDIR, sub, "*diffuse*.png")))[0]
    im = bpy.data.images.load(f); paint_makeup(im); EXTRA_IMG[key] = im
EYDIR = os.path.expanduser("~/.config/blender/5.3/extensions/.user/user_default/mpfb/data/eyes/materials")
for c in ("blue", "green", "brown", "grey"):
    EXTRA_IMG["eye_" + c] = bpy.data.images.load(os.path.join(EYDIR, c + "_eye.png"))

# Wimpern und Brauen folgen den Gesichtsbewegungen des nächstgelegenen Hautpunkts
from mathutils.kdtree import KDTree
bco = [body.matrix_world @ v.co for v in body.data.vertices]
kd = KDTree(len(bco))
for i, c in enumerate(bco): kd.insert(c, i)
kd.balance()
import bmesh as _bm
def islands(me):
    # zusammenhängende Teile (einzelne Wimpern- und Brauenstreifen)
    bm = _bm.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    seen, out = set(), []
    for v in bm.verts:
        if v.index in seen: continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop(); comp.append(x.index)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen: seen.add(o.index); stack.append(o)
        out.append(comp)
    bm.free(); return out
for pname in ("eyelashes", "eyebrows"):
    po = bpy.data.objects[pname]
    # Jeder Streifen bewegt sich als Ganzes mit dem Hautpunkt an seiner Wurzel (verhindert abstehende Striche)
    idx = [0] * len(po.data.vertices)
    for comp in islands(po.data):
        pts = [po.matrix_world @ po.data.vertices[i].co for i in comp]
        # Wurzel = Punkt mit dem kleinsten Abstand zur Haut
        root = min(pts, key=lambda p: kd.find(p)[2])
        k = kd.find(root)[1]
        for i in comp: idx[i] = k
    base = np.array([v.co[:] for v in po.data.vertices], dtype=np.float32).ravel()
    if not po.data.shape_keys: po.shape_key_add(name="Basis", from_mix=False)
    for name, d in EXPR_DELTAS.items():
        d3 = d.reshape(-1, 3)[idx].ravel()
        k = po.shape_key_add(name=name, from_mix=False); k.data.foreach_set("co", base + d3); k.value = 0.0

# ---------- Maße am Skelett ablesen ----------
bones = rig.data.bones
def bpos(name, tail=False):
    b = bones[name]
    return rig.matrix_world @ (b.tail_local if tail else b.head_local)

pelvis = bpos("pelvis"); sp1 = bpos("spine_01"); sp2 = bpos("spine_02"); sp3 = bpos("spine_03")
neck = bpos("neck_01"); ua_l = bpos("upperarm_l"); ua_r = bpos("upperarm_r")
mw = body.matrix_world
verts = [mw @ v.co for v in body.data.vertices]
zs = [v.z for v in verts]
print("HEIGHT", max(zs) - min(zs), "pelvis", pelvis.z, "spine1", sp1.z, "spine3", sp3.z, "neck", neck.z, "shoulder", ua_l.z)

vg_index = {g.name: g.index for g in body.vertex_groups}
def weight(v, names):
    w = 0.0
    for g in v.groups:
        if g.group < len(body.vertex_groups) and body.vertex_groups[g.group].name in names:
            w += g.weight
    return w

# Taille: schmalste Stelle des Rumpfs zwischen Becken und Brust
def ring_radius(z, tol=0.008):
    pts = [v for v in verts if abs(v.z - z) < tol and abs(v.x) < 0.2]
    if not pts:
        return 0.1, 0.08
    return max(abs(p.x) for p in pts), max(abs(p.y) for p in pts)
best = None
z = pelvis.z + 0.02
while z < sp3.z:
    rx, ry = ring_radius(z)
    if best is None or rx < best[1]:
        best = (z, rx, ry)
    z += 0.005
WAIST_Z = best[0]
def ring_ellipse(z, tol=0.008):
    """Querschnitt des Rumpfs: halbe Breite, Mitte von vorne nach hinten, halbe Tiefe.
    Die Taille liegt nicht mittig auf y = 0 (Bauch vorne weiter vorn als der Rücken hinten),
    darum müssen Rockbund, Gürtel und Schmuck um die echte Mitte gelegt werden."""
    pts = [v for v in verts if abs(v.z - z) < tol and abs(v.x) < 0.2]
    lo, hi = min(p.y for p in pts), max(p.y for p in pts)
    return max(abs(p.x) for p in pts), (lo + hi) / 2, (hi - lo) / 2
WAIST_RX, WAIST_CY, WAIST_RY = ring_ellipse(WAIST_Z)
print("WAIST", WAIST_Z, WAIST_RX, WAIST_CY, WAIST_RY)

def new_mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    return m

M_MAIN = new_mat("dress_main", (1, 1, 1), 0.5)
M_UNDER = new_mat("dress_under", (1, 1, 1), 0.6)
M_TRIM = new_mat("dress_trim", (1.0, 0.8, 0.4), 0.3, 1.0)
M_SHOE = new_mat("shoe", (1, 1, 1), 0.35)
M_LACE = new_mat("dress_lace", (1, 1, 1), 0.6)
M_EMB = new_mat("dress_embroidery", (1, .8, .4), 0.3, 1.0)
M_TULLE = new_mat("dress_tulle", (1, 1, 1), 0.6)
M_GOLD = new_mat("acc_gold", (1.0, .78, .34), .22, 1.0)
M_GEM = new_mat("acc_gem", (.9, .3, .5), .05)
M_PEARL = new_mat("acc_pearl", (.97, .95, .9), .2)
M_PETAL = new_mat("acc_petal", (1, .75, .82), .5)
M_PETAL2 = new_mat("acc_petal2", (1, 1, .97), .5)
M_LEAF = new_mat("acc_leaf", (.3, .55, .25), .6)


def copy_region(src, name, keep, offset, mat, solid=0.0):
    """Kopiert einen Bereich des Körpers (behält UVs und Skin-Gewichte) und schiebt ihn nach außen."""
    me = src.data.copy()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.matrix_world = src.matrix_world
    for g in src.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    bm = bmesh.new(); bm.from_mesh(me)
    dl = bm.verts.layers.deform.active
    names = {g.index: g.name for g in src.vertex_groups}
    kill = []
    for v in bm.verts:
        co = src.matrix_world @ v.co
        ws = {names[i]: w for i, w in v[dl].items()} if dl else {}
        if not keep(co, ws):
            kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset(src.matrix_world @ v.co)
    bm.to_mesh(me); bm.free()
    me.materials.clear(); me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    if solid:
        m = ob.modifiers.new("solid", 'SOLIDIFY'); m.thickness = solid; m.offset = 1
    ob.parent = rig
    am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def bone_w(ws, *names):
    return sum(ws.get(n, 0.0) for n in names)

ARM = ("upperarm_l", "upperarm_r", "clavicle_l", "clavicle_r", "lowerarm_l", "lowerarm_r")

def bodice(name, top_offset=0.075, sweet=0.03, zb=None, lace=True, embroidery=True):
    """Glattes Mieder: pro Höhe der äußere Umriss des Rumpfs (ohne Arme), wie ein Korsett."""
    zb = zb if zb is not None else WAIST_Z - 0.045
    zt = ua_l.z - top_offset
    n_ang, n_h = 72, 26
    torso = []
    for v, co in zip(body.data.vertices, verts):
        if co.z < zb - 0.02 or co.z > zt + 0.03:
            continue
        w = 0.0
        for g in v.groups:
            nm = body.vertex_groups[g.group].name
            if nm in ARM or nm.startswith(("hand", "thumb", "index", "middle", "ring", "pinky")):
                w += g.weight
        if w < 0.05 and abs(co.x) < 0.2:
            torso.append(co)
    rings = []
    for j in range(n_h + 1):
        z = zb + (zt - zb) * j / n_h
        sl = [c for c in torso if abs(c.z - z) < 0.012]
        cy = sum(c.y for c in sl) / len(sl)
        rad = [0.0] * n_ang
        for c in sl:
            a = math.atan2(c.x, -(c.y - cy)) % (2 * math.pi)
            k = int(a / (2 * math.pi) * n_ang) % n_ang
            rad[k] = max(rad[k], math.hypot(c.x, c.y - cy))
        # Lücken füllen und glätten (Konvexität annähern)
        for _ in range(3):
            for k in range(n_ang):
                if rad[k] == 0:
                    rad[k] = max(rad[k - 1], rad[(k + 1) % n_ang])
        for _ in range(4):
            rad = [max(rad[k], (rad[k - 1] + rad[(k + 1) % n_ang]) / 2) * 0.5 + (rad[k - 1] + rad[(k + 1) % n_ang]) / 4 for k in range(n_ang)]
        rings.append((z, cy, rad))
    # vertikal: erst Hülle (gleitendes Maximum), dann weich glätten -> keine Streifen
    L = len(rings)
    env = []
    for j in range(L):
        lo, hi = max(0, j - 2), min(L - 1, j + 2)
        env.append([max(rings[q][2][k] for q in range(lo, hi + 1)) for k in range(n_ang)])
    for _ in range(12):
        env = [[(env[max(0, j - 1)][k] + 2 * env[j][k] + env[min(L - 1, j + 1)][k]) / 4 for k in range(n_ang)] for j in range(L)]
        env = [[(e[k - 1] + 2 * e[k] + e[(k + 1) % n_ang]) / 4 for k in range(n_ang)] for e in env]
    cys = [r[1] for r in rings]
    for _ in range(6):
        cys = [(cys[max(0, j - 1)] + 2 * cys[j] + cys[min(L - 1, j + 1)]) / 4 for j in range(L)]
    rings = [(rings[j][0], cys[j], env[j]) for j in range(L)]
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    rows = []
    for j, (z, cy, rad) in enumerate(rings):
        row = []
        for k in range(n_ang):
            a = k / n_ang * 2 * math.pi
            r = rad[k] + 0.007
            zz = z
            if j == len(rings) - 1:
                front = math.cos(a)
                # Herzausschnitt: vorne in der Mitte tiefer, über der Brust leicht gewölbt
                zz = z + 0.01 * max(0, front) ** 2
            row.append(bm.verts.new((math.sin(a) * r, cy - math.cos(a) * r, zz)))
        rows.append(row)
    for j in range(len(rows) - 1):
        for k in range(n_ang):
            k2 = (k + 1) % n_ang
            f = bm.faces.new((rows[j][k], rows[j][k2], rows[j + 1][k2], rows[j + 1][k]))
            for loop, (uu, vv) in zip(f.loops, ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1))):
                loop[uv].uv = (uu / n_ang * 4, vv / n_h)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(M_MAIN)
    skin_weights(ob)
    sm = ob.modifiers.new("solid", 'SOLIDIFY'); sm.thickness = 0.002; sm.offset = 1
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    co = [v.co.copy() for v in me.vertices]
    L = len(rings)
    def P(j, k): return co[j * n_ang + (k % n_ang)]
    def radial(p, cy, d):
        r = Vector((p.x, p.y - cy, 0)); 
        return p + (r.normalized() * d if r.length > 0 else Vector())
    extras = []
    if lace:  # Spitzenkante, die über den Ausschnitt hinausragt
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
        cy = rings[-1][1]
        lo = [bm.verts.new(radial(P(L - 1, k), cy, .0035) + Vector((0, 0, -.004))) for k in range(n_ang)]
        hi = [bm.verts.new(radial(P(L - 1, k), cy, .007) + Vector((0, 0, .024))) for k in range(n_ang)]
        for k in range(n_ang):
            k2 = (k + 1) % n_ang
            f = bm.faces.new((lo[k], lo[k2], hi[k2], hi[k]))
            for loop, (uu, vv) in zip(f.loops, ((k, 0), (k + 1, 0), (k + 1, 1), (k, 1))):
                loop[uvl].uv = (uu / n_ang * 28, vv)
        extras.append(mesh_from_bm(bm, name + "_lace", M_LACE))
    if embroidery:  # Goldstickerei vorne auf dem Mieder
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
        K = int(n_ang * 0.13)
        grid = [[bm.verts.new(radial(P(j, k), rings[j][1], .0018)) for k in range(-K, K + 1)] for j in range(L)]
        for j in range(L - 1):
            for i in range(2 * K):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                for loop, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    loop[uvl].uv = (uu / (2 * K), vv / (L - 1))
        extras.append(mesh_from_bm(bm, name + "_embroidery", M_EMB))
    for e in extras:
        skin_weights(e)
        e.parent = rig; am = e.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def mesh_from_bm(bm, name, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    return ob

from mathutils.kdtree import KDTree
_SKIN_KD = KDTree(len(verts))
for _i, _co in enumerate(verts): _SKIN_KD.insert(_co, _i)
_SKIN_KD.balance()
_BONE_NAMES = {b.name for b in rig.data.bones}
_SKIN_W = [{body.vertex_groups[g.group].name: g.weight for g in v.groups
            if g.group < len(body.vertex_groups) and body.vertex_groups[g.group].name in _BONE_NAMES}
           for v in body.data.vertices]
_NO_COPY = ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
def skin_weights(ob):
    """Gewichte von der Haut darunter übernehmen (6 nächste Hautpunkte, nach Abstand gewichtet, höchstens 4 Knochen).
    So bewegt sich das Mieder bei Knicks, Tanzen und Winken genau wie der Körper und steht nicht ab."""
    groups = {}
    mw = ob.matrix_world
    for v in ob.data.vertices:
        acc = {}
        for co, i, d in _SKIN_KD.find_n(mw @ v.co, 6):
            w = 1.0 / (d + .002)
            for n, x in _SKIN_W[i].items():
                if not n.startswith(_NO_COPY):
                    acc[n] = acc.get(n, 0.0) + w * x
        top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(x for _, x in top) or 1.0
        for n, x in top:
            if n not in groups: groups[n] = ob.vertex_groups.new(name=n)
            groups[n].add([v.index], x / tot, 'REPLACE')

def skirt(name, profile, folds, amp, mat, gap=0.0, scale=1.0, lift=0.0, low_only=False, ztop=None,
          n_ang=128, n_h=40, solid=True, rigged=True, ellipse=None, center=None):
    """Rock als Rotationsfläche; profile = [(Anteil der Höhe 0..1 von unten, Radius)]."""
    ztop = ztop if ztop is not None else WAIST_Z + 0.025
    zbot = 0.01 + lift
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rows = []
    for j in range(n_h + 1):
        t = j / n_h                         # 0 oben, 1 Saum
        z = ztop + (zbot - ztop) * t
        # Profil interpolieren
        hfrac = 1 - t
        r = None
        for k in range(len(profile) - 1):
            (h0, r0), (h1, r1) = profile[k], profile[k + 1]
            if h0 <= hfrac <= h1:
                u = (hfrac - h0) / (h1 - h0)
                u = u * u * (3 - 2 * u)
                r = r0 + (r1 - r0) * u
                break
        if r is None:
            r = profile[-1][1] if hfrac > profile[-1][0] else profile[0][1]
        r *= scale
        # oben elliptisch wie die Taille, unten rund
        ex, ey = ellipse if ellipse else (WAIST_RX + 0.012, WAIST_RY + 0.012)
        blend = min(1, t * 4)
        row = []
        a0 = gap / 2; a1 = 2 * math.pi - gap / 2
        cnt = n_ang if gap == 0 else n_ang + 1
        for i in range(cnt):
            a = a0 + (a1 - a0) * i / (n_ang if gap else n_ang)
            ft = t if not low_only else max(0, (t - 0.55) / 0.45)
            f = 1 + amp * (ft ** 1.3) * (0.75 * math.sin(folds * a) + 0.25 * math.sin(folds * 2.3 * a + 1.7))
            rx = (ex * (1 - blend) + r * blend) * f
            ry = (ey * (1 - blend) + r * blend) * f
            # a=0 zeigt nach vorne (-Y in Blender, MakeHuman blickt nach -Y)
            cyy = (WAIST_CY if center is None else center) * (1 - blend)
            row.append(bm.verts.new((math.sin(a) * rx, cyy - math.cos(a) * ry, z)))
        rows.append(row)
    for j in range(n_h):
        rng = range(n_ang) if gap == 0 else range(n_ang)
        for i in rng:
            i2 = (i + 1) % n_ang if gap == 0 else i + 1
            f = bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
            for loop, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uv_layer].uv = (uu / n_ang * 6, vv / n_h * 3)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    if rigged:
        finish_skirt(ob, solid)
    return ob

def finish_skirt(ob, solid=True, bone="pelvis"):
    g = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
    g.add(range(len(ob.data.vertices)), 1.0, 'REPLACE')
    if solid:
        sm = ob.modifiers.new("solid", 'SOLIDIFY'); sm.thickness = 0.003
    ob.parent = rig
    am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig

import random
random.seed(7)
FLOOR = None
def floor_collider():
    global FLOOR
    if FLOOR is None:
        bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, 0.002))
        FLOOR = bpy.context.active_object; FLOOR.name = "_floor"
        FLOOR.modifiers.new("col", 'COLLISION')
    return FLOOR

def collider(profile, gap=0.0, lift=0.0, ztop=None, ellipse=None):
    c = skirt("_petticoat", profile, 0, 0, M_UNDER, lift=lift, ztop=ztop, n_ang=64, n_h=24, rigged=False, ellipse=ellipse)
    # Flächennormalen nach außen drehen, sonst rutscht der Stoff durch
    me = c.data
    me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
    out = sum((p.normal.x * p.center.x + p.normal.y * p.center.y) for p in me.polygons)
    if out < 0:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free(); me.update()
    m = c.modifiers.new("col", 'COLLISION')
    c.collision.thickness_outer = 0.01
    c.collision.cloth_friction = 8
    return c

def simulate(ob, frames=50, pin_z=None, bending=0.4, mass=0.25, stretch=1.0):
    """Stoffsimulation: oberer Rand festgenagelt, Rest fällt mit Schwerkraft über Reifrock/Beine."""
    t0 = time.time()
    floor_collider()
    pin = ob.vertex_groups.new(name="pin")
    top = max(v.co.z for v in ob.data.vertices)
    pin.add([v.index for v in ob.data.vertices if v.co.z > top - (pin_z or 0.015)], 1.0, 'REPLACE')
    for v in ob.data.vertices:  # kleine Unregelmäßigkeiten lassen natürliche Falten entstehen
        if v.co.z < top - 0.05:
            f = 1 + random.uniform(-.012, .012)
            v.co.x *= f; v.co.y *= f
    cl = ob.modifiers.new("Cloth", 'CLOTH')
    st = cl.settings
    st.quality = 6; st.mass = mass; st.air_damping = 2.0
    st.tension_stiffness = 12 * stretch; st.compression_stiffness = 12 * stretch; st.shear_stiffness = 6
    st.bending_stiffness = bending
    st.vertex_group_mass = "pin"
    cl.collision_settings.distance_min = 0.006
    cl.collision_settings.collision_quality = 3
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    sc = bpy.context.scene
    sc.frame_start = 1; sc.frame_end = frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=cl.name)
    sc.frame_set(1)
    if ob.vertex_groups.get("pin"): ob.vertex_groups.remove(ob.vertex_groups["pin"])
    print("SIM", ob.name, len(ob.data.vertices), round(time.time() - t0, 1), "s")

def cloth_skirt(name, profile, mat, slack=1.14, gap=0.0, lift=0.0, colliders=(), frames=50, ztop=None, ellipse=None,
                bending=0.4, mass=0.25, n_ang=128, n_h=40):
    ob = skirt(name, [(h, r * slack) for h, r in profile], 0, 0, mat, gap=gap, lift=lift, ztop=ztop,
               n_ang=n_ang, n_h=n_h, rigged=False, ellipse=ellipse)
    simulate(ob, frames=frames, bending=bending, mass=mass)
    finish_skirt(ob)
    return ob

def remove(*obs):
    for o in obs:
        bpy.data.objects.remove(o, do_unlink=True)

def band(name, z, rx, ry, thick, mat, bone="spine_01", cy=None):
    cy = WAIST_CY if cy is None else cy
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=thick, major_segments=64, minor_segments=8, location=(0, cy, z))
    ob = bpy.context.active_object; ob.name = name
    ob.scale = (rx, ry, 1); bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    for p in ob.data.polygons: p.use_smooth = True
    g = ob.vertex_groups.new(name=bone); g.add(range(len(ob.data.vertices)), 1.0, 'REPLACE')
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def puff(name, side, mat, kind="puff"):
    b = "upperarm_" + side
    h = bpos(b); tl = bpos(b, tail=True)
    axis = (tl - h).normalized()
    if kind == "puff":
        c = h + axis * 0.045
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1, location=c)
        ob = bpy.context.active_object
        ob.scale = (0.062, 0.062, 0.058)
        ob.rotation_euler = axis.to_track_quat('Z', 'Y').to_euler()
    else:
        c = h + axis * 0.075
        bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.018, major_segments=48, minor_segments=10, location=c)
        ob = bpy.context.active_object
        ob.rotation_euler = axis.to_track_quat('Z', 'Y').to_euler()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Raffung
    for v in ob.data.vertices:
        a = math.atan2(v.co.x, v.co.y)
        v.co *= 1 + 0.07 * math.sin(a * 9)
    ob.name = name; ob.data.materials.append(mat)
    for p in ob.data.polygons: p.use_smooth = True
    g = ob.vertex_groups.new(name=b); g.add(range(len(ob.data.vertices)), 1.0, 'REPLACE')
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def rigid(ob, bone):
    for p in ob.data.polygons: p.use_smooth = True
    g = ob.vertex_groups.new(name=bone); g.add(range(len(ob.data.vertices)), 1.0, 'REPLACE')
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob


def join(obs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object; ob.name = name
    return ob


def sphere(loc, r, mat, scale=(1, 1, 1), seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc)
    o = bpy.context.active_object; o.scale = scale; o.data.materials.append(mat)
    bpy.ops.object.transform_apply(scale=True)
    return o


knee_z = bpos("calf_l").z
M_BOW = new_mat("dress_bow", (1, 1, 1), .45)
M_GLITTER = new_mat("dress_glitter", (1, 1, 1), .5)

def prof_r(profile, hfrac):
    for k in range(len(profile) - 1):
        (h0, r0), (h1, r1) = profile[k], profile[k + 1]
        if h0 <= hfrac <= h1:
            u = (hfrac - h0) / (h1 - h0); u = u * u * (3 - 2 * u)
            return r0 + (r1 - r0) * u
    return profile[-1][1] if hfrac > profile[-1][0] else profile[0][1]

def soft_skirt(name, profile, mat, folds=9, amp=.035, gap=0.0, lift=0.0, ztop=None, ellipse=None,
               hem_lift=None, train=0.0, n_ang=160, n_h=56, solid=.003, bone="pelvis", center=None):
    """Glatter, weich fallender Rock: wenige große Falten, die erst nach unten hin entstehen.
    hem_lift(a) hebt den Saum an einzelnen Stellen an (Raffungen), train verlängert hinten (Schleppe)."""
    ztop = ztop if ztop is not None else WAIST_Z + 0.025
    zbot = 0.012 + lift
    ex, ey = ellipse if ellipse else (WAIST_RX + 0.012, WAIST_RY + 0.012)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    a0, a1 = (gap / 2, 2 * math.pi - gap / 2)
    cnt = n_ang if gap == 0 else n_ang + 1
    rows = []
    for j in range(n_h + 1):
        t = j / n_h
        row = []
        for i in range(cnt):
            a = a0 + (a1 - a0) * i / n_ang
            back = max(0.0, -math.cos(a)) ** 2            # 1 hinten, 0 vorne
            hl = hem_lift(a) if hem_lift else 0.0
            zb = zbot + hl
            z = ztop + (zb - ztop) * t
            hfrac = (z - zbot) / (ztop - zbot)
            r = prof_r(profile, max(0, min(1, hfrac)))
            r *= 1 + train * back * t ** 2
            # Falten: sanft, groß, nach unten stärker; zusätzlich Schwung an den Raffpunkten
            ft = t ** 1.6
            f = 1 + amp * ft * (0.8 * math.sin(folds * a) + 0.2 * math.sin(folds * 2 * a + 1.3))
            if hem_lift: f *= 1 - 0.25 * hl * ft
            blend = min(1, t * 5)
            rx = (ex * (1 - blend) + r * blend) * f
            ry = (ey * (1 - blend) + r * blend) * f
            zz = z
            if train and t > .85:   # Schleppe liegt am Boden auf
                zz = max(0.006, z - train * back * (t - .85) * .3)
            cyy = (WAIST_CY if center is None else center) * (1 - blend)
            row.append(bm.verts.new((math.sin(a) * rx, cyy - math.cos(a) * ry, zz)))
        rows.append(row)
    for j in range(n_h):
        for i in range(n_ang):
            i2 = (i + 1) % n_ang if gap == 0 else i + 1
            f = bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
            for loop, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uvl].uv = (uu / n_ang * 6, vv / n_h * 3)
    ob = mesh_from_bm(bm, name, mat)
    finish_skirt(ob, solid=False, bone=bone)
    if solid:
        sm = ob.modifiers.new("solid", 'SOLIDIFY'); sm.thickness = solid
    return ob

def ruffle(name, profile, hfrac, mat, height=.06, waves=38, amp=.008, out=.008, lift=0.0, ztop=None, bone="pelvis", flare=.02):
    """Gekräuselte Rüsche rund um den Rock auf einer bestimmten Höhe."""
    ztop = ztop if ztop is not None else WAIST_Z + 0.025
    zbot = 0.012 + lift
    z0 = zbot + hfrac * (ztop - zbot)
    n = 240
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    rows = []
    for j in range(5):
        v = j / 4
        z = z0 + height * (1 - v) - height
        r0 = prof_r(profile, max(0, min(1, (z - zbot) / (ztop - zbot)))) + out + flare * v ** 2
        rows.append([bm.verts.new((math.sin(a) * r0 * (1 + amp / r0 * v * math.sin(waves * a)),
                                   -math.cos(a) * r0 * (1 + amp / r0 * v * math.sin(waves * a)), z + height))
                     for a in [2 * math.pi * i / n for i in range(n)]])
    for j in range(4):
        for i in range(n):
            i2 = (i + 1) % n
            f = bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
            for loop, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uvl].uv = (uu / n * 20, vv / 4)
    ob = mesh_from_bm(bm, name, mat)
    finish_skirt(ob, solid=False, bone=bone)
    return ob

def bow(name, loc, normal, size, mat, bone="pelvis"):
    """Schleife: zwei Schlaufen, Knoten und zwei Bänder."""
    q = normal.to_track_quat('Z', 'Y')
    parts = []
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=size * .55, minor_radius=size * .17, major_segments=24, minor_segments=8)
        lp = bpy.context.active_object
        lp.scale = (1, .45, 1); lp.location = (sx * size * .55, 0, 0); lp.rotation_euler = (0, sx * .25, 0)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        parts.append(lp)
        bpy.ops.mesh.primitive_cube_add(size=1)
        tl = bpy.context.active_object
        tl.scale = (size * .28, size * .05, size * 1.3); tl.location = (sx * size * .3, 0, -size * .8); tl.rotation_euler = (0, sx * .35, 0)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        sub = tl.modifiers.new("s", 'SUBSURF'); sub.levels = 1; apply_all(tl)
        parts.append(tl)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=size * .22, segments=16, ring_count=8)
    parts.append(bpy.context.active_object)
    o = join(parts, name)
    o.data.materials.clear(); o.data.materials.append(mat)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = q @ Vector((1, 0, 0)).rotation_difference(Vector((1, 0, 0))) if False else q
    o.location = loc
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True)
    return rigid(o, bone)

def apply_all(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    return o

def rose_at(name, loc, normal, size, mat, bone="pelvis"):
    q = normal.to_track_quat('Z', 'Y'); parts = []
    for (r_p, sz, h) in [(1.0, .55, 0), (.73, .7, .23), (.5, .85, .42), (.27, 1.2, .58)]:
        cup = sphere((0, 0, 0), size * r_p, mat, scale=(1, 1, sz), seg=14)
        for v in cup.data.vertices:
            ang = math.atan2(v.co.y, v.co.x); v.co.x *= 1 + .12 * math.sin(5 * ang); v.co.y *= 1 + .12 * math.sin(5 * ang)
        cup.location = (0, 0, size * h); parts.append(cup)
    for sx in (-1, 1):
        lf = sphere((sx * size * 1.1, 0, -size * .2), size * .8, M_LEAF, scale=(1.5, .7, .3), seg=8); parts.append(lf)
    o = join(parts, name)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = q; o.location = loc
    bpy.context.view_layer.objects.active = o; bpy.ops.object.transform_apply(location=True, rotation=True)
    return rigid(o, bone)

def pearl_strand(name, pts, r=.004, step=.011, bone="pelvis"):
    out, acc, last = [], 0.0, None
    for p in pts:
        if last is None or (p - last).length >= step:
            out.append(sphere(p, r, M_PEARL, seg=8)); last = p
    return rigid(join(out, name), bone)

def skirt_point(profile, a, hfrac, off=.01, lift=0.0, ztop=None, fold=(9, .035)):
    ztop = ztop if ztop is not None else WAIST_Z + 0.025
    zbot = 0.012 + lift
    z = zbot + hfrac * (ztop - zbot)
    t = 1 - hfrac
    r = prof_r(profile, hfrac) * (1 + fold[1] * t ** 1.6 * .8 * math.sin(fold[0] * a)) + off
    n = Vector((math.sin(a), -math.cos(a), .25)).normalized()
    cyy = WAIST_CY * (1 - min(1, t * 5))      # wie soft_skirt: oben um die Taillenmitte
    return Vector((math.sin(a) * r, cyy - math.cos(a) * r, z)), n

def cape(name, mat):
    """Umhang: von den Schultern nach hinten bis zum Boden, weich gewellt."""
    sh_l, sh_r = bpos("upperarm_l"), bpos("upperarm_r")
    back_y = max(v.y for v in verts if abs(v.z - sh_l.z) < .02 and abs(v.x) < .12) + .02
    nu, nv = 40, 50
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); g = []
    for j in range(nv + 1):
        v = j / nv; row = []
        for i in range(nu + 1):
            u = i / nu * 2 - 1
            w = .17 + .45 * v ** .8
            x = u * w
            z = (sh_l.z + .01) * (1 - v) + .012 * v
            y = back_y + .05 * v + .38 * v ** 1.5 + .05 * (u * u) * (1 - v) - .02 * (1 - u * u) * (1 - v) ** 3
            y += .025 * v * math.sin(u * 7 * math.pi / 2 + 1)
            if v > .92: y += (v - .92) * 1.2   # liegt hinten auf dem Boden auf
            row.append(bm.verts.new((x, y, max(.008, z))))
        g.append(row)
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for loop, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uvl].uv = (uu / nu * 3, vv / nv * 4)
    ob = mesh_from_bm(bm, name, mat)
    gs = ob.vertex_groups.new(name="spine_03"); gp = ob.vertex_groups.new(name="pelvis")
    for vtx in ob.data.vertices:
        w = max(0.0, min(1.0, (vtx.co.z - WAIST_Z) / (sh_l.z - WAIST_Z)))
        gs.add([vtx.index], w, 'REPLACE'); gp.add([vtx.index], 1 - w, 'REPLACE')
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    # Goldene Spange vorne an den Schultern
    for sx in (-1, 1):
        rigid(sphere((sx * .13, back_y - .07, sh_l.z + .01), .012, M_GOLD, seg=12), "spine_03").name = name + ("_clasp%d" % (sx + 1))
    return ob

def waist_pearls(name, z=None, rx=None, ry=None, bone="spine_01"):
    z = z if z is not None else WAIST_Z + .02
    rx = rx or WAIST_RX + .02; ry = ry or WAIST_RY + .02
    pts = [Vector((math.sin(a) * rx, WAIST_CY - math.cos(a) * ry, z - .004)) for a in [2 * math.pi * k / 90 for k in range(90)]]
    return pearl_strand(name, pts, r=.0042, step=.0095, bone=bone)

SASH = lambda n, t=.008: band(n, WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, t, M_TRIM)
DRESSES = {}

# ---- Ballkleid: Unterrock mit drei Rüschen, gerafter Überrock mit Schleifen und Rosen, Schleppe ----
BG = [(0, .6), (.22, .56), (.5, .43), (.8, .23), (1, .14)]
SW = lambda a: .11 * abs(math.sin(3 * (a - math.pi))) ** 1.5 if abs(math.cos(a)) < .999 else 0
L = []
L.append(bodice("dress_ballgown_bodice"))
L.append(soft_skirt("dress_ballgown_under", BG, M_GLITTER, folds=10, amp=.03))
for k, hf in enumerate((.03, .12, .21)):
    L.append(ruffle("dress_ballgown_ruffle%d" % k, BG, hf, M_UNDER, height=.075, out=.012 + k * .002))
OV = [(h, r * 1.06 + .01) for h, r in BG]
L.append(soft_skirt("dress_ballgown_over", OV, M_MAIN, folds=8, amp=.045, gap=1.05, hem_lift=SW, train=.35))
for k in range(6):
    a = .525 + (2 * math.pi - 1.05) * (k + .5) / 6
    lift = SW(a)
    hf = (lift + .05) / (WAIST_Z + .025 - .012)
    p, n = skirt_point(OV, a, min(.9, hf + .06), off=.02)
    L.append(bow("dress_ballgown_bow%d" % k, p, n, .05, M_BOW))
    p2, n2 = skirt_point(OV, a, min(.9, hf + .14), off=.02)
    L.append(rose_at("dress_ballgown_rose%d" % k, p2, n2, .022, M_PETAL))
L.append(SASH("dress_ballgown_sash"))
L.append(waist_pearls("dress_ballgown_pearls"))
p, n = Vector((0, WAIST_CY - (WAIST_RY + .03), WAIST_Z + .02)), Vector((0, -1, .1)).normalized()
L.append(bow("dress_ballgown_frontbow", p, n, .035, M_BOW, bone="spine_01"))
L += [puff("dress_ballgown_puffL", "l", M_MAIN), puff("dress_ballgown_puffR", "r", M_MAIN)]
DRESSES["ballgown"] = L

# ---- A-Linie: glatter Satin, Saumrüsche, Rosenranke am Saum, große Schleife hinten ----
AL = [(0, .44), (.3, .36), (.7, .22), (1, .14)]
L = [bodice("dress_aline_bodice", embroidery=False),
     soft_skirt("dress_aline_skirt", AL, M_MAIN, folds=8, amp=.04),
     ruffle("dress_aline_ruffle", AL, .02, M_UNDER, height=.07, out=.012),
     SASH("dress_aline_sash", .007),
     puff("dress_aline_offL", "l", M_MAIN, "off"), puff("dress_aline_offR", "r", M_MAIN, "off")]
for k in range(14):
    a = 2 * math.pi * k / 14 + .2
    p, n = skirt_point(AL, a, .17 + .05 * math.sin(a * 3), off=.012, fold=(8, .04))
    L.append(rose_at("dress_aline_rose%d" % k, p, n, .018, M_PETAL if k % 2 else M_PETAL2))
p, n = Vector((0, WAIST_CY + WAIST_RY + .03, WAIST_Z + .02)), Vector((0, 1, .1)).normalized()
L.append(bow("dress_aline_backbow", p, n, .07, M_BOW, bone="spine_01"))
DRESSES["aline"] = L

# ---- Meerjungfrau: eng, unten zwei Lagen Glitzer-Tüll, Perlenstränge ----
MM = [(0, .4), (.12, .3), (.3, .205), (.45, .195), (.7, .19), (.88, .17), (1, .145)]
L = [bodice("dress_mermaid_bodice", lace=False),
     soft_skirt("dress_mermaid_skirt", MM, M_MAIN, folds=7, amp=.03),
     ruffle("dress_mermaid_tulle1", MM, .17, M_GLITTER, height=.14, waves=28, amp=.012, out=.008, flare=.05),
     ruffle("dress_mermaid_tulle2", MM, .08, M_GLITTER, height=.12, waves=32, amp=.012, out=.02, flare=.07),
     SASH("dress_mermaid_sash", .006),
     puff("dress_mermaid_offL", "l", M_MAIN, "off"), puff("dress_mermaid_offR", "r", M_MAIN, "off")]
for side in (-1, 1):
    pts = [skirt_point(MM, side * (.25 + .5 * t), .95 - .6 * t, off=.006, fold=(7, .03))[0] for t in [k / 60 for k in range(61)]]
    L.append(pearl_strand("dress_mermaid_pearls%d" % (side + 1), pts))
DRESSES["mermaid"] = L

# ---- Empire: Taille unter der Brust, fließender Chiffon, Umhang, Schleife mit Blüten ----
UB = ua_l.z - 0.15
erx, ecy, ery = ring_ellipse(UB)
EM = [(0, .37), (.5, .25), (1, .17)]
L = [bodice("dress_empire_bodice", zb=UB - .02, embroidery=False),
     soft_skirt("dress_empire_skirt", EM, M_MAIN, folds=7, amp=.05, ztop=UB + .01, ellipse=(erx + .014, ery + .014), center=ecy),
     band("dress_empire_sash", UB + .012, erx + .018, ery + .018, .007, M_TRIM, bone="spine_02", cy=ecy),
     puff("dress_empire_puffL", "l", M_MAIN), puff("dress_empire_puffR", "r", M_MAIN),
     cape("dress_empire_cape", M_GLITTER)]
p, n = Vector((0, ecy - (ery + .025), UB + .012)), Vector((0, -1, .15)).normalized()
L.append(bow("dress_empire_bow", p, n, .03, M_BOW, bone="spine_02"))
for sx in (-1, 1):
    L.append(rose_at("dress_empire_rose%d" % (sx + 1), p + Vector((sx * .05, .004, 0)), n, .014, M_PETAL, bone="spine_02"))
DRESSES["empire"] = L

# ---- Tüllkleid: Satin-Unterrock, drei gewellte Glitzer-Tülllagen, Rosen an der Taille ----
TU = [(0, .5), (.3, .44), (.65, .3), (.9, .17), (1, .14)]
L = [bodice("dress_tulle_bodice", lace=False),
     soft_skirt("dress_tulle_under", TU, M_MAIN, folds=9, amp=.025)]
for k, (sc, lf) in enumerate(((1.05, 0), (1.09, .1), (1.13, .2))):
    L.append(soft_skirt("dress_tulle_layer%d" % k, [(h, r * sc) for h, r in TU], M_TULLE, folds=11, amp=.05,
                        hem_lift=(lambda a, lf=lf: lf + .04 * abs(math.sin(5 * a))), solid=0))
L += [SASH("dress_tulle_sash", .006),
      puff("dress_tulle_offL", "l", M_TULLE, "off"), puff("dress_tulle_offR", "r", M_TULLE, "off")]
for k in range(7):
    a = -.6 + 1.2 * k / 6
    p = Vector((math.sin(a) * (WAIST_RX + .025), WAIST_CY - math.cos(a) * (WAIST_RY + .025), WAIST_Z + .02))
    L.append(rose_at("dress_tulle_rose%d" % k, p, Vector((math.sin(a), -math.cos(a), .2)).normalized(), .016,
                     M_PETAL if k % 2 else M_PETAL2, bone="spine_01"))
DRESSES["tulle"] = L

# ---- Sommerkleid: knielang, zwei Volants, Schleife vorne ----
SU = [(0, .32), (.4, .25), (1, .14)]
lift = knee_z - 0.06
L = [bodice("dress_summer_bodice", embroidery=False),
     soft_skirt("dress_summer_skirt", SU, M_MAIN, folds=10, amp=.04, lift=lift),
     ruffle("dress_summer_ruffle1", SU, .02, M_MAIN, height=.06, lift=lift, out=.012),
     ruffle("dress_summer_ruffle2", SU, .3, M_UNDER, height=.05, lift=lift, out=.01),
     SASH("dress_summer_sash", .007),
     puff("dress_summer_puffL", "l", M_MAIN), puff("dress_summer_puffR", "r", M_MAIN)]
p, n = Vector((0, WAIST_CY - (WAIST_RY + .03), WAIST_Z + .02)), Vector((0, -1, .1)).normalized()
L.append(bow("dress_summer_bow", p, n, .045, M_BOW, bone="spine_01"))
DRESSES["summer"] = L

# Schuhe (Ballerinas): Kopie der Füße unterhalb des Knöchels
ankle = bpos("foot_l").z
copy_region(body, "shoes", lambda co, ws: bone_w(ws, "foot_l", "foot_r", "ball_l", "ball_r") > 0.4 and co.z < ankle - 0.02, lambda co: 0.004, M_SHOE)

# ---------- Kronen (am Kopfknochen) ----------

def gem(loc, r, mat, normal):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=loc)
    o = bpy.context.active_object; o.data.materials.append(mat)
    o.rotation_euler = normal.to_track_quat('Z', 'Y').to_euler(); o.scale = (1, 1, .55)
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    return o

def wavy_band(R, height_fn, a0=0, a1=2 * math.pi, n=160, rows=10, thick=.0025, closed=True):
    bm = bmesh.new()
    cnt = n if closed else n + 1
    grid = []
    for j in range(rows + 1):
        row = []
        for i in range(cnt):
            a = a0 + (a1 - a0) * i / n
            h = height_fn(a) * j / rows
            rr = R + .004 * (j / rows)   # leicht nach außen geneigt
            row.append(bm.verts.new((math.sin(a) * rr, -math.cos(a) * rr, h)))
        grid.append(row)
    for j in range(rows):
        for i in range(n):
            i2 = (i + 1) % n if closed else i + 1
            bm.faces.new((grid[j][i], grid[j][i2], grid[j + 1][i2], grid[j + 1][i]))
    me = bpy.data.meshes.new("band"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("band", me); bpy.context.collection.objects.link(o)
    me.materials.append(M_GOLD)
    so = o.modifiers.new("s", 'SOLIDIFY'); so.thickness = thick; so.offset = 0
    bv = o.modifiers.new("b", 'BEVEL'); bv.width = .0008; bv.segments = 2
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    return o

hair_v = [o for o in bpy.data.objects if o.name == "hair_long01"][0]
hv = [hair_v.matrix_world @ v.co for v in hair_v.data.vertices]
hair_top = max(v.z for v in hv if abs(v.x) < .03)
def hair_ring(z):
    pts = [v for v in hv if abs(v.z - z) < .006]
    cy = (max(v.y for v in pts) + min(v.y for v in pts)) / 2
    return max(abs(v.x) for v in pts), cy, max(abs(v.y - cy) for v in pts)
head_c = bpos("head")
CROWNS = []
def place_on_head(obs, name, zdrop, tilt):
    o = join(obs, name)
    z = hair_top - zdrop
    rx, cy, ry = hair_ring(z)
    o.scale = (1, (ry + .004) / (rx + .004), 1)   # Kopf ist von vorne nach hinten länger als breit
    o.location = (0, cy, z)
    o.rotation_euler = (tilt, 0, 0)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    CROWNS.append(rigid(o, "head"))

# 1) Krone: Reif mit acht Spitzen, Perlen auf den Spitzen, Edelsteine im Band
zc = hair_top - .03; Rc = hair_ring(zc)[0] + .003
parts_ = [wavy_band(Rc, lambda a: .024 + .03 * max(0, math.cos(4 * a)) ** 6 + .012 * max(0, math.cos(4 * a + math.pi)) ** 8)]
for k in range(8):
    a = k / 8 * 2 * math.pi
    tip = .056 if k % 2 == 0 else .036
    parts_.append(sphere((math.sin(a) * (Rc + .003), -math.cos(a) * (Rc + .003), tip), .0045, M_PEARL))
    n = Vector((math.sin(a + math.pi / 8), -math.cos(a + math.pi / 8), 0))
    parts_.append(gem(n * (Rc + .004) + Vector((0, 0, .012)), .0055, M_GEM, n))
for k in range(32):
    a = k / 32 * 2 * math.pi
    parts_.append(sphere((math.sin(a) * (Rc + .0045), -math.cos(a) * (Rc + .0045), .002), .002, M_PEARL, seg=8))
place_on_head(parts_, "crown_crown", .03, .3)

# 2) Diadem: schmaler Reif, vorne hoher filigraner Bogen mit Mittelstein
zt = hair_top - .04; Rt = hair_ring(zt)[0] + .003
def tiara_h(a):
    aw = math.atan2(math.sin(a), math.cos(a))      # 0 = vorne
    return .003 + .03 * math.exp(-aw * aw / .22) + .008 * max(0, math.cos(14 * aw)) ** 4 * math.exp(-aw * aw / 1.1)
parts_ = [wavy_band(Rt, tiara_h, thick=.002)]
front = Vector((0, -1, 0))
parts_.append(gem(front * (Rt + .005) + Vector((0, 0, .018)), .008, M_GEM, front))
for k in (-4, -3, -2, -1, 1, 2, 3, 4):
    a = k * .28
    n = Vector((math.sin(a), -math.cos(a), 0))
    parts_.append(sphere(n * (Rt + .003) + Vector((0, 0, tiara_h(a) + .002)), .003, M_PEARL, seg=10))
place_on_head(parts_, "crown_tiara", .04, .3)

# 3) Blumenkranz: Rosen aus Blütenblättern, dazwischen Blätter
zf = hair_top - .045; Rf = hair_ring(zf)[0] + .006
parts_ = []
bpy.ops.mesh.primitive_torus_add(major_radius=Rf, minor_radius=.0025, major_segments=64, minor_segments=6)
tw = bpy.context.active_object; tw.data.materials.append(M_LEAF); parts_.append(tw)
for k in range(14):
    a = k / 14 * 2 * math.pi
    c = Vector((math.sin(a) * Rf, -math.cos(a) * Rf, 0))
    out = Vector((math.sin(a), -math.cos(a), .4)).normalized()
    pm = M_PETAL if k % 3 else M_PETAL2
    q = out.to_track_quat('Z', 'Y')
    for (r_p, sz, h) in [(.013, .55, 0), (.0095, .7, .003), (.0065, .85, .0055), (.0035, 1.2, .0075)]:
        cup = sphere((0, 0, 0), r_p, pm, scale=(1, 1, sz), seg=14)
        # Blütenblattränder: leicht gewellt
        for v in cup.data.vertices:
            ang = math.atan2(v.co.y, v.co.x)
            v.co.x *= 1 + .12 * math.sin(5 * ang); v.co.y *= 1 + .12 * math.sin(5 * ang)
        cup.rotation_mode = 'QUATERNION'; cup.rotation_quaternion = q
        cup.location = c + q @ Vector((0, 0, h))
        parts_.append(cup)
    lf = sphere(c + Vector((math.sin(a + .22) * .004, -math.cos(a + .22) * .004, -.004)), .01, M_LEAF, scale=(1.6, .35, .7), seg=8)
    lf.rotation_euler = (0, 0, a); parts_.append(lf)
for o in parts_:
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.transform_apply(rotation=True, scale=True)
place_on_head(parts_, "crown_flowers", .045, .4)

# ---------- Schmuck: Perlenkette und Herzkette, auf die Haut gelegt ----------
neck_b = bpos("neck_01")
depsg = bpy.context.evaluated_depsgraph_get()
def on_skin(a, zfront, zback, drop, off=.004):
    """Punkt auf der Haut: Strahl von außen zur Halsachse."""
    f = ((math.cos(a) + 1) / 2) ** 1.6
    z = zback + (zfront - zback) * f
    d = Vector((math.sin(a), -math.cos(a), 0))
    origin = Vector((0, neck_b.y, z)) + d * .3
    inv = body.matrix_world.inverted()
    ok, loc, nrm, _ = body.ray_cast(inv @ origin, (inv.to_3x3() @ -d).normalized())
    if not ok:
        return None
    return body.matrix_world @ loc + (body.matrix_world.to_3x3() @ nrm).normalized() * off
JEWEL = []
pearls = []
for i in range(44):
    a = i / 44 * 2 * math.pi
    p = on_skin(a, neck_b.z - .085, neck_b.z + .01, 0, .006)
    if p: pearls.append(sphere(p, .0046, M_PEARL, seg=12))
JEWEL.append(rigid(join(pearls, "jewel_pearls"), "spine_03"))
pts = [on_skin(i / 64 * 2 * math.pi, neck_b.z - .075, neck_b.z + .01, 0, .003) for i in range(64)]
pts = [p for p in pts if p]
cu = bpy.data.curves.new("chain", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .0013; cu.bevel_resolution = 2
sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1); sp.use_cyclic_u = True
for p, q in zip(sp.points, pts): p.co = (*q, 1)
ch = bpy.data.objects.new("chain", cu); bpy.context.collection.objects.link(ch); cu.materials.append(M_GOLD)
bpy.context.view_layer.objects.active = ch; ch.select_set(True); bpy.ops.object.convert(target='MESH')
ch = bpy.context.active_object
hc = bpy.data.curves.new("heart", 'CURVE'); hc.dimensions = '2D'; hc.extrude = .002; hc.bevel_depth = .0012
hs = hc.splines.new('BEZIER'); hs.bezier_points.add(3)
for bp, (co, h1, h2) in zip(hs.bezier_points, [((0, -.012, 0), (-.008, -.004, 0), (.008, -.004, 0)),
                                             ((.011, .004, 0), (.012, -.003, 0), (.01, .012, 0)),
                                             ((0, .004, 0), (.004, .011, 0), (-.004, .011, 0)),
                                             ((-.011, .004, 0), (-.01, .012, 0), (-.012, -.003, 0))]):
    bp.co, bp.handle_left, bp.handle_right = co, h1, h2
hs.use_cyclic_u = True
heart = bpy.data.objects.new("heart", hc); bpy.context.collection.objects.link(heart); hc.materials.append(M_GEM)
low = min(pts, key=lambda p: p.z)
heart.location = low + Vector((0, -.006, -.012)); heart.rotation_euler = (math.radians(80), 0, 0)
bpy.context.view_layer.objects.active = heart; heart.select_set(True); bpy.ops.object.convert(target='MESH')
heart = bpy.context.active_object
bpy.ops.object.transform_apply(location=True, rotation=True)
JEWEL.append(rigid(join([ch, heart], "jewel_heart"), "spine_03"))

# ---------- Modifikatoren anwenden ----------
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        if m.type in ('SOLIDIFY',):
            bpy.ops.object.modifier_apply(modifier=m.name)

# ---------- Eigene Frisuren (tools/blender/hairstyles.py) ----------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hairstyles
brow_z = max((o.matrix_world @ v.co).z for o in bpy.data.objects if o.name == "eyebrows" for v in o.data.vertices)
head_c = (bpos("head") + bpos("head", tail=True)) / 2 + Vector((0, .008, .003))
hairstyles.build_bun(body, rig, brow_z, head_c)

# ---------- Texturen für das Handy verkleinern; Haar in Graustufen (Farbe kommt im Browser) ----------
HAIR_IMG = ("long01", "braid01", "ponytail01")
OUTDIR = os.path.dirname(OUT)
def save_as(img, path, fmt, q=85):
    img.filepath_raw = path; img.file_format = fmt
    img.save(filepath=path, quality=q)
    img.filepath = path; img.reload()
extra = set(EXTRA_IMG.values())
for img in list(bpy.data.images):
    if img.size[0] == 0 or img in extra:
        continue
    target = 512
    if img == SKIN_MAIN:
        target = 1536
    elif any(h in img.name for h in HAIR_IMG):
        target = 1024
    if img.size[0] > target:
        img.scale(target, target)
    if any(h in img.name for h in HAIR_IMG):
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32); img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        lum = px[:, 0] * .299 + px[:, 1] * .587 + px[:, 2] * .114
        # Helligkeit an den sichtbaren (deckenden) Haarpixeln ausrichten: Mittelwert hell, Strähnen bleiben erkennbar
        vis = lum[px[:, 3] > .5]
        lo, hi = np.percentile(vis, 5), np.percentile(vis, 95)
        l = np.clip((lum - lo) / max(1e-4, hi - lo), 0, 1)
        l = .55 + .45 * l
        px[:, 0] = px[:, 1] = px[:, 2] = l
        img.pixels.foreach_set(px.ravel())
    if img == SKIN_MAIN:
        save_as(img, os.path.join(OUTDIR, "skin_light.jpg"), 'JPEG')
    img.pack()
for key, img in EXTRA_IMG.items():
    t = 1536 if key.startswith("skin") else 512
    if img.size[0] > t: img.scale(t, t)
    save_as(img, os.path.join(OUTDIR, key + (".jpg" if key.startswith("skin") else ".png")), 'JPEG' if key.startswith("skin") else 'PNG')

# ---------- Export: Figur in einer Datei, jedes Kleid in einer eigenen Datei ----------
print("OBJECTS", [(o.name, len(o.data.vertices)) for o in bpy.data.objects if o.type == 'MESH'])
fmt = 'GLB' if OUT.endswith('.glb') else 'GLTF_SEPARATE'
ext = os.path.splitext(OUT)[1]
def export(path, objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format=fmt, export_image_format='AUTO', use_selection=True,
                              export_skins=True, export_animations=False, export_morph=True, export_morph_normal=False,
                              export_apply=False, export_yup=True, export_texcoords=True, export_normals=True)
    print("EXPORT", os.path.basename(path), len(objs))
dress_objs = set()
for did, objs in DRESSES.items():
    objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("dress_" + did + "_")]
    dress_objs.update(objs)
    export(os.path.join(OUTDIR, "dress_" + did + ext), objs)
export(OUT, [o for o in bpy.data.objects if o.type == 'MESH' and o not in dress_objs])
bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(OUT)[0] + ".blend")
print("DONE", os.path.getsize(OUT))
