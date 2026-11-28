"""Baut die Prinzessin headless mit MPFB2 und exportiert ein GLB.

Aufruf:  python build_princess.py <ausgabe.glb>
Enthält: Körper (Haut, Augen, Wimpern, Brauen), 4 Frisuren, 4 Kleider, Schuhe.
Alles hängt am selben game_engine-Skelett; der Browser blendet Varianten ein und aus.
"""
import bpy, bmesh, addon_utils, sys, math, os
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
info["targets"] = [
    {"target": "eyes-scale-vert-incr", "value": 0.0},
]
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

def bodice(name, top_offset=0.075, sweet=0.03):
    """Glattes Mieder: pro Höhe der äußere Umriss des Rumpfs (ohne Arme), wie ein Korsett."""
    zb = WAIST_Z - 0.045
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
    # Gewichte: zwischen spine_01, spine_02 und spine_03 nach Höhe
    gs = {n: ob.vertex_groups.new(name=n) for n in ("spine_01", "spine_02", "spine_03")}
    hs = [("spine_01", sp1.z), ("spine_02", sp2.z), ("spine_03", sp3.z)]
    for v in me.vertices:
        z = v.co.z
        if z <= hs[0][1]: gs["spine_01"].add([v.index], 1.0, 'REPLACE'); continue
        if z >= hs[2][1]: gs["spine_03"].add([v.index], 1.0, 'REPLACE'); continue
        for (n0, z0), (n1, z1) in zip(hs, hs[1:]):
            if z0 <= z <= z1:
                u = (z - z0) / (z1 - z0)
                gs[n0].add([v.index], 1 - u, 'REPLACE'); gs[n1].add([v.index], u, 'REPLACE')
    sm = ob.modifiers.new("solid", 'SOLIDIFY'); sm.thickness = 0.002; sm.offset = 1
    ob.parent = rig; am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

def skirt(name, profile, folds, amp, mat, gap=0.0, scale=1.0, lift=0.0, low_only=False, ztop=None):
    """Rock als Rotationsfläche; profile = [(Anteil der Höhe 0..1 von unten, Radius)]."""
    ztop = ztop if ztop is not None else WAIST_Z + 0.025
    zbot = 0.01 + lift
    n_ang, n_h = 128, 40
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
        ex = WAIST_RX + 0.012; ey = WAIST_RY + 0.012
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
    g = ob.vertex_groups.new(name="pelvis")
    g.add(range(len(me.vertices)), 1.0, 'REPLACE')
    sm = ob.modifiers.new("solid", 'SOLIDIFY'); sm.thickness = 0.003
    ob.parent = rig
    am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob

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

H = WAIST_Z  # Rockhöhe
DRESSES = {}
# Ballkleid: Unterrock + offener Überrock + Puffärmel
DRESSES["ballgown"] = [
    bodice("dress_ballgown_bodice"),
    skirt("dress_ballgown_under", [(0, .60), (.25, .55), (.55, .40), (.85, .2), (1, .14)], 14, .06, M_UNDER),
    skirt("dress_ballgown_over", [(0, .62), (.25, .57), (.55, .42), (.85, .21), (1, .145)], 14, .08, M_MAIN, gap=1.0),
    band("dress_ballgown_sash", WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, .008, M_TRIM),
    puff("dress_ballgown_puffL", "l", M_MAIN), puff("dress_ballgown_puffR", "r", M_MAIN),
]
DRESSES["aline"] = [
    bodice("dress_aline_bodice"),
    skirt("dress_aline_skirt", [(0, .44), (.3, .36), (.7, .22), (1, .14)], 10, .04, M_MAIN),
    band("dress_aline_sash", WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, .007, M_TRIM),
    puff("dress_aline_offL", "l", M_MAIN, "off"), puff("dress_aline_offR", "r", M_MAIN, "off"),
]
# Meerjungfrau: eng bis zum Knie, dann ausgestellt; lange Ärmel als Körperkopie
def keep_sleeve(co, ws):
    return bone_w(ws, "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r") > 0.5
knee_z = bpos("calf_l").z
def keep_mermaid(co, ws):
    return (bone_w(ws, "thigh_l", "thigh_r", "pelvis") > 0.3) and co.z > knee_z - 0.02 and co.z < WAIST_Z + 0.03
DRESSES["mermaid"] = [
    bodice("dress_mermaid_bodice"),
    puff("dress_mermaid_offL", "l", M_MAIN, "off"), puff("dress_mermaid_offR", "r", M_MAIN, "off"),
    skirt("dress_mermaid_skirt", [(0, .40), (.1, .26), (.28, .15), (.45, .15), (.7, .17), (1, .145)], 18, .06, M_MAIN, low_only=True),
    band("dress_mermaid_sash", WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, .006, M_TRIM),
]
DRESSES["summer"] = [
    bodice("dress_summer_bodice"),
    skirt("dress_summer_skirt", [(0, .30), (.4, .24), (1, .14)], 12, .05, M_MAIN, lift=knee_z - 0.06),
    band("dress_summer_sash", WAIST_Z + 0.02, WAIST_RX + .016, WAIST_RY + .016, .007, M_TRIM),
    puff("dress_summer_puffL", "l", M_MAIN), puff("dress_summer_puffR", "r", M_MAIN),
]
# Schuhe (Ballerinas): Kopie der Füße unterhalb des Knöchels
ankle = bpos("foot_l").z
copy_region(body, "shoes", lambda co, ws: bone_w(ws, "foot_l", "foot_r", "ball_l", "ball_r") > 0.4 and co.z < ankle - 0.02, lambda co: 0.004, M_SHOE)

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
