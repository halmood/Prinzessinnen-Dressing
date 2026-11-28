"""Baut die Prinzessin headless mit MPFB2 und exportiert ein GLB.

Aufruf:  python build_princess.py <ausgabe.glb>
Enthält: Körper (Haut, Augen, Wimpern, Brauen), 4 Frisuren, 4 Kleider, Schuhe.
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
info["phenotype"].update(gender=0.0, age=0.40, muscle=0.3, weight=0.38, proportions=1.0, height=0.6, cupsize=0.42, firmness=0.6)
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

HAIRS = ["long01", "braid01", "ponytail01", "bob02"]
for h in HAIRS:
    p = AssetService.find_asset_absolute_path(f"{h}/{h}.mhclo", asset_subdir="hair")
    HumanService.add_mhclo_asset(p, body, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN")

for img in bpy.data.images:
    if img.name.startswith("brown_eye"):
        img.filepath = img.filepath.replace("brown_eye.png", "blue_eye.png"); img.reload()
ExportService.bake_modifiers_remove_helpers(body, bake_masks=True, bake_subdiv=False, remove_helpers=True)
# Formschlüssel (Shape Keys) einbacken, damit das GLB schlank bleibt
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.data.shape_keys:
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
def paint_makeup():
    skin = [i for i in bpy.data.images if "female" in i.name][0]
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
    k = (mask * .4)[..., None]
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
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))).astype(np.float32)[..., None] * .16
        px[..., :3] = px[..., :3] * (1 - g) + np.array([.95, .55, .58], dtype=np.float32) * g
    skin.pixels.foreach_set(px.ravel()); skin.update()
paint_makeup()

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
WAIST_Z, WAIST_RX, WAIST_RY = best
print("WAIST", best)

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
    spine_weights(ob)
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
        spine_weights(e)
        e.parent = rig; am = e.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def mesh_from_bm(bm, name, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    return ob

def spine_weights(ob):
    """Gewichte zwischen spine_01, spine_02 und spine_03 nach Höhe."""
    gs = {n: ob.vertex_groups.new(name=n) for n in ("spine_01", "spine_02", "spine_03")}
    hs = [("spine_01", sp1.z), ("spine_02", sp2.z), ("spine_03", sp3.z)]
    for v in ob.data.vertices:
        z = v.co.z
        if z <= hs[0][1]: gs["spine_01"].add([v.index], 1.0, 'REPLACE'); continue
        if z >= hs[2][1]: gs["spine_03"].add([v.index], 1.0, 'REPLACE'); continue
        for (n0, z0), (n1, z1) in zip(hs, hs[1:]):
            if z0 <= z <= z1:
                u = (z - z0) / (z1 - z0)
                gs[n0].add([v.index], 1 - u, 'REPLACE'); gs[n1].add([v.index], u, 'REPLACE')

def skirt(name, profile, folds, amp, mat, gap=0.0, scale=1.0, lift=0.0, low_only=False, ztop=None,
          n_ang=128, n_h=40, solid=True, rigged=True, ellipse=None):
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
            row.append(bm.verts.new((math.sin(a) * rx, -math.cos(a) * ry, z)))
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

def band(name, z, rx, ry, thick, mat, bone="spine_01"):
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=thick, major_segments=64, minor_segments=8, location=(0, 0, z))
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

knee_z = bpos("calf_l").z
SASH = lambda n, t=.008: band(n, WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, t, M_TRIM)
DRESSES = {}

# Ballkleid: Reifrock -> Unterrock (simuliert) -> offener Überrock (simuliert)
BG = [(0, .58), (.25, .53), (.55, .39), (.85, .2), (1, .14)]
pc = collider(BG)
under = cloth_skirt("dress_ballgown_under", BG, M_UNDER, slack=1.12, colliders=[pc])
pc2 = collider([(h, r * 1.07) for h, r in BG])
remove(pc)
over = cloth_skirt("dress_ballgown_over", [(h, r * 1.07) for h, r in BG], M_MAIN, slack=1.12, gap=1.1, colliders=[pc2])
remove(pc2)
DRESSES["ballgown"] = [bodice("dress_ballgown_bodice"), under, over, SASH("dress_ballgown_sash"),
    puff("dress_ballgown_puffL", "l", M_MAIN), puff("dress_ballgown_puffR", "r", M_MAIN)]

# A-Linie: schmaler Reifrock, fließender Stoff
AL = [(0, .42), (.3, .34), (.7, .21), (1, .14)]
pc = collider(AL)
DRESSES["aline"] = [bodice("dress_aline_bodice", embroidery=False),
    cloth_skirt("dress_aline_skirt", AL, M_MAIN, slack=1.16, colliders=[pc], bending=.25),
    SASH("dress_aline_sash", .007),
    puff("dress_aline_offL", "l", M_MAIN, "off"), puff("dress_aline_offR", "r", M_MAIN, "off")]
remove(pc)

# Meerjungfrau: fällt eng über die Beine, unten ausgestellt
body.modifiers.new("col", 'COLLISION'); body.collision.thickness_outer = 0.006
MM = [(0, .36), (.12, .26), (.3, .155), (.45, .15), (.7, .165), (1, .145)]
pc = collider([(h, r if h < .2 else r * .93) for h, r in MM])
DRESSES["mermaid"] = [bodice("dress_mermaid_bodice", lace=False),
    puff("dress_mermaid_offL", "l", M_MAIN, "off"), puff("dress_mermaid_offR", "r", M_MAIN, "off"),
    cloth_skirt("dress_mermaid_skirt", MM, M_MAIN, slack=1.06, colliders=[pc], bending=.6, mass=.35),
    SASH("dress_mermaid_sash", .006)]
remove(pc)

# Sommerkleid: knielang, leicht
SU = [(0, .30), (.4, .23), (1, .14)]
pc = collider(SU, lift=knee_z - 0.06)
DRESSES["summer"] = [bodice("dress_summer_bodice", embroidery=False),
    cloth_skirt("dress_summer_skirt", SU, M_MAIN, slack=1.2, lift=knee_z - 0.06, colliders=[pc], bending=.2, mass=.18),
    SASH("dress_summer_sash", .007),
    puff("dress_summer_puffL", "l", M_MAIN), puff("dress_summer_puffR", "r", M_MAIN)]
remove(pc)

# Empire: Taille direkt unter der Brust, fließender Chiffon bis zum Boden
UB = ua_l.z - 0.15
erx, ery = ring_radius(UB)
EM = [(0, .36), (.5, .24), (1, .16)]
DRESSES["empire"] = [bodice("dress_empire_bodice", zb=UB - .02, embroidery=False),
    cloth_skirt("dress_empire_skirt", EM, M_MAIN, slack=1.18, ztop=UB + .01, ellipse=(erx + .014, ery + .014),
                colliders=[], bending=.15, mass=.15),
    band("dress_empire_sash", UB + .012, erx + .018, ery + .018, .006, M_TRIM, bone="spine_02"),
    puff("dress_empire_puffL", "l", M_MAIN), puff("dress_empire_puffR", "r", M_MAIN)]

# Tüllkleid: Satin-Unterrock und darüber eine durchscheinende Tülllage
TU = [(0, .5), (.3, .44), (.65, .3), (.9, .17), (1, .14)]
pc = collider(TU)
tul_under = skirt("dress_tulle_under", TU, 10, .03, M_MAIN)
pc2 = collider([(h, r * 1.05) for h, r in TU])
remove(pc)
DRESSES["tulle"] = [bodice("dress_tulle_bodice", lace=False), tul_under,
    cloth_skirt("dress_tulle_layer", [(h, r * 1.05) for h, r in TU], M_TULLE, slack=1.22, colliders=[pc2], bending=.05, mass=.08),
    SASH("dress_tulle_sash", .006),
    puff("dress_tulle_offL", "l", M_TULLE, "off"), puff("dress_tulle_offR", "r", M_TULLE, "off")]
remove(pc2)
remove(FLOOR)
body.modifiers.remove(body.modifiers["col"])

# Schuhe (Ballerinas): Kopie der Füße unterhalb des Knöchels
ankle = bpos("foot_l").z
copy_region(body, "shoes", lambda co, ws: bone_w(ws, "foot_l", "foot_r", "ball_l", "ball_r") > 0.4 and co.z < ankle - 0.02, lambda co: 0.004, M_SHOE)

# ---------- Kronen (am Kopfknochen) ----------
M_GOLD = new_mat("acc_gold", (1.0, .78, .34), .22, 1.0)
M_GEM = new_mat("acc_gem", (.9, .3, .5), .05)
M_PEARL = new_mat("acc_pearl", (.97, .95, .9), .2)
M_PETAL = new_mat("acc_petal", (1, .75, .82), .5)
M_PETAL2 = new_mat("acc_petal2", (1, 1, .97), .5)
M_LEAF = new_mat("acc_leaf", (.3, .55, .25), .6)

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

# ---------- Texturen für das Handy verkleinern; Haar in Graustufen (Farbe kommt im Browser) ----------
for img in bpy.data.images:
    if img.size[0] == 0:
        continue
    target = 1024 if ("skin" in img.name or "diffuse" in img.name and "female" in img.name) else 512
    if "female" in img.name:
        target = 2048 if img.size[0] >= 2048 else img.size[0]
        target = 1536
    elif any(h in img.name for h in ("long01", "braid01", "ponytail01", "bob02")):
        target = 1024
    elif "eye" in img.name:
        target = 512
    if img.size[0] > target:
        img.scale(target, target)
    if any(h in img.name for h in ("long01", "braid01", "ponytail01", "bob02")):
        px = list(img.pixels)
        lum = []
        for i in range(0, len(px), 4):
            lum.append(0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2])
        mx = max(lum) or 1
        for k, i in enumerate(range(0, len(px), 4)):
            l = min(1.0, (lum[k] / mx) ** 0.55 * 1.1)
            px[i] = px[i + 1] = px[i + 2] = l
        img.pixels[:] = px
    if "female" in img.name:
        jp = os.path.join(os.path.dirname(OUT), "skin.jpg")
        img.filepath_raw = jp; img.file_format = 'JPEG'
        bpy.context.scene.render.image_settings.quality = 85
        img.save(filepath=jp, quality=85)
        img.filepath = jp; img.reload()
    img.pack()

print("OBJECTS", [(o.name, len(o.data.vertices)) for o in bpy.data.objects if o.type == 'MESH'])
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB' if OUT.endswith('.glb') else 'GLTF_SEPARATE', export_image_format='AUTO',
                          export_skins=True, export_animations=False, export_morph=False,
                          export_apply=False, export_yup=True, export_texcoords=True, export_normals=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(OUT)[0] + ".blend")
print("DONE", os.path.getsize(OUT))
