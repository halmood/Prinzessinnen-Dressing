"""Eigene Frisuren für die Prinzessin, aus Blender heraus gebaut.

Dutt: Eine Haarkappe, deren Strähnen vom Haaransatz rundum zum Dutt laufen, und ein gewickelter Knoten
hinten oben am Kopf. Die Kappe entsteht per Raycast auf die Kopfhaut: Für jede Richtung rund um den Kopf
wird eine Bahn vom Haaransatz zum Dutt gelegt. Die Texturkoordinate v läuft entlang der Strähne
(0 = Haaransatz, 1 = Dutt), u quer dazu. So folgt die Strähnen-Textur dem Kämmverlauf.

Die Textur ist ein Graustufenbild (Farbe kommt im Browser), mit weich auslaufendem Ansatz (Alpha).
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def periodic_noise(n, rng, fmin=1, fmax=200, power=.6):
    """Nahtlos wiederholbares Rauschen der Länge n (für Strähnen quer zur Laufrichtung)."""
    spec = np.zeros(n // 2 + 1, dtype=complex)
    f = np.arange(fmin, min(fmax, n // 2))
    spec[f] = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))) / f ** power
    x = np.fft.irfft(spec, n)
    return (x - x.mean()) / (x.std() + 1e-9)


def strand_image(name, w=512, h=1024, seed=7):
    """Strähnen laufen entlang v (Bildhöhe). Unten (v < ~0.06) laufen sie mit unregelmäßigen Spitzen aus."""
    rng = np.random.default_rng(seed)
    fine = periodic_noise(w, rng, 40, 256, .2)
    mid = periodic_noise(w, rng, 10, 60, .5)
    coarse = periodic_noise(w, rng, 2, 12, .8)
    v = (np.arange(h) + .5) / h
    # Strähnen leicht wellig: je Zeile ein kleiner Versatz quer zur Laufrichtung
    shift = np.round(1.2 * np.sin(2 * np.pi * (v * 2.0))).astype(int)
    cols = np.arange(w)
    lum = np.empty((h, w))
    for r in range(h):
        c = (cols + shift[r]) % w
        lum[r] = .5 * fine[c] + .32 * mid[c] + .18 * coarse[c]
    lum *= 1 + .06 * np.sin(2 * np.pi * v * 3)[:, None]
    lo, hi = np.percentile(lum, 5), np.percentile(lum, 95)
    lum = .62 + .38 * np.clip((lum - lo) / (hi - lo), 0, 1)
    # Haaransatz: jede Strähnengruppe endet etwas anders, weicher Übergang
    # v läuft über die ganze Strähne (15 bis 25 cm), der Auslauf soll nur 2 bis 5 mm lang sein
    tips = .002 + .012 * (periodic_noise(w, rng, 8, 120, .5) * .5 + .5).clip(0, 1)
    alpha = np.clip((v[:, None] - tips[None, :]) / .008, 0, 1)
    px = np.empty((h, w, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = lum
    px[..., 3] = alpha
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def hair_material(name, img):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
    p.inputs["Roughness"].default_value = .45
    return m


def slerp(a, b, t):
    a = a.normalized(); b = b.normalized()
    om = math.acos(max(-1.0, min(1.0, a.dot(b))))
    if om < 1e-5:
        return a
    return (a * math.sin((1 - t) * om) + b * math.sin(t * om)) / math.sin(om)


def interp(table, x):
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x0 <= x <= x1:
            s = (x - x0) / (x1 - x0)
            s = s * s * (3 - 2 * s)
            return y0 + (y1 - y0) * s
    return table[-1][1]


class Head:
    """Raycast auf die Kopfhaut der Figur (Ruhepose)."""
    def __init__(self, body, center):
        dg = bpy.context.evaluated_depsgraph_get()
        bm = bmesh.new(); bm.from_object(body, dg); bm.transform(body.matrix_world)
        bm.normal_update()
        self.bvh = BVHTree.FromBMesh(bm)
        bm.free()
        self.c = Vector(center)

    def hit(self, d):
        d = d.normalized()
        loc, n, _, _ = self.bvh.ray_cast(self.c, d)
        if loc is None:
            return None, None
        if n.dot(d) < 0:
            n = -n
        return loc, n

    def dir_at_height(self, az, z, lo=-1.3, hi=1.45):
        """Richtung (Azimut az, 0 = vorne) zu dem Hautpunkt in Höhe z."""
        for _ in range(40):
            el = (lo + hi) / 2
            d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            p, _ = self.hit(d)
            if p is None or p.z > z:
                hi = el
            else:
                lo = el
        el = (lo + hi) / 2
        return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


# Haaransatz: Höhe über dem Boden je Azimut in Grad (0 = Stirnmitte, 180 = Nacken). Werte relativ zur Brauenhöhe.
HAIRLINE = [(0, .032), (20, .031), (35, .026), (48, .017), (58, .005), (64, -.009), (70, -.026), (74, -.03),
            (78, -.014), (84, -.003), (89, -.005), (95, -.016), (102, -.036), (110, -.054), (120, -.064), (135, -.069),
            (160, -.072), (180, -.074)]
# Ohr: etwa 75° bis 90°, Schläfen-Ansatz direkt davor. Hinter dem Ohr und im Nacken bis dorthin, wo die
# Hauttextur die dunklere Kopfhaut zeigt (gemessen: hinten etwa 7 cm, hinter dem Ohr etwa 5 cm unter den Brauen).


def snap(bvh, p, dist):
    """Punkt in festem Abstand auf die Haut legen (nach außen und nach innen)."""
    q, n, _, d = bvh.find_nearest(p)
    if q is None:
        return p
    out = (p - q).normalized() if d > 1e-6 else n
    if out.dot(n) < 0:
        out = n
    return q + out * dist


def nearest_push(bvh, p, dist):
    """Punkt so weit nach außen schieben, dass er mindestens dist von der Haut entfernt ist."""
    for _ in range(4):
        q, n, _, d = bvh.find_nearest(p)
        if q is None or d >= dist:
            break
        out = (p - q).normalized() if d > 1e-6 else n
        p = q + out * dist
    return p


def curl(bm, uv, head, start, down, length, turns=3.4, R=.0062, r=.0031, seg=12, steps=120):
    """Korkenzieher-Locke als dünne Röhre, unten spitz zulaufend. v läuft entlang der Locke."""
    side = down.cross(Vector((0, 1, 0))).normalized()
    fwd = down.cross(side).normalized()
    centers = []
    for k in range(steps + 1):
        t = k / steps
        base = snap(head.bvh, start + down * (length * t), R + r + .0008)
        a = 2 * math.pi * turns * t
        rr = R * (.55 + .45 * t)                     # Locke wird nach unten etwas weiter
        centers.append(base + (side * math.cos(a) + fwd * math.sin(a)) * rr)
    rings = []
    for k, c in enumerate(centers):
        t = k / steps
        tan = (centers[min(k + 1, steps)] - centers[max(k - 1, 0)]).normalized()
        a1 = tan.cross(Vector((0, 0, 1)))
        if a1.length < 1e-3:
            a1 = tan.cross(Vector((1, 0, 0)))
        a1.normalize(); a2 = tan.cross(a1).normalized()
        rad = r * min(1.0, (1 - t) * 6) * (.6 + .4 * min(1.0, t * 8))   # oben schmal angesetzt, unten spitz
        rings.append([bm.verts.new(c + (a1 * math.cos(2 * math.pi * q / seg) + a2 * math.sin(2 * math.pi * q / seg)) * max(rad, .0002))
                      for q in range(seg)])
    faces = []
    for k in range(steps):
        for q in range(seg):
            q1 = (q + 1) % seg
            f = bm.faces.new((rings[k][q], rings[k][q1], rings[k + 1][q1], rings[k + 1][q]))
            for l, (a, b) in zip(f.loops, ((k, q), (k, q + 1), (k + 1, q + 1), (k + 1, q))):
                l[uv].uv = (b / seg * .25 + (.5 if start.x > 0 else 0), .2 + .8 * a / steps)
            faces.append((f, (centers[k] + centers[k + 1]) / 2))
    return faces


def pearl_ring(c0, ax, t1, t2, surf, th, n, pr, name, rig):
    """Perlenkranz um den Dutt: eigenes Netz mit dem Perlenmaterial der Schmuckstücke.
    surf(a, th) gibt (Radius, Höhe) der Dutt-Oberfläche; die Perlen liegen darauf auf."""
    from mathutils import Matrix
    bm = bmesh.new()
    for k in range(n):
        a = 2 * math.pi * k / n
        rad, h = surf(a, th)
        p = c0 + ax * h + (t1 * math.cos(a) + t2 * math.sin(a)) * (rad + pr * .75)
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=pr, matrix=Matrix.Translation(p))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.get("acc_pearl") or bpy.data.materials.new("acc_pearl"))
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    g = ob.vertex_groups.new(name="head"); g.add(range(len(me.vertices)), 1.0, 'REPLACE')
    ob.parent = rig
    am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    return ob


def build_bun(body, rig, brow_z, center, name="hair_bun", bun_el=.62, n_u=128, n_v=48):
    head = Head(body, center)
    img = strand_image(name + "_strands")
    mat = hair_material(name, img)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # ---------- Kappe ----------
    dB = Vector((0, math.cos(bun_el), math.sin(bun_el)))
    pB, nB = head.hit(dB)
    rows = []
    U_REP = 12   # Textur wiederholt sich so oft rund um den Kopf
    for i in range(n_u + 1):
        az = 2 * math.pi * i / n_u
        azd = math.degrees(min(az, 2 * math.pi - az))
        dh = head.dir_at_height(az, brow_z + interp(HAIRLINE, azd))
        row = []
        arc, last = 0.0, None
        for j in range(n_v + 1):
            t = j / n_v
            tt = t * .97          # nicht ganz bis zur Mitte, dort sitzt der Dutt
            p, n = head.hit(slerp(dh, dB, tt))
            if p is None:
                p, n = head.hit(dh)
            if last is not None:
                arc += (p - last).length
            last = p
            # Volumen nach Abstand vom Ansatz (in Metern): dicht an der Haut, nach 4 cm volle Fülle.
            # Oben vorne ein Hauch mehr. Im Nacken bleibt die Kappe so anliegend.
            front = max(0.0, math.cos(az)) ** 2
            up = smoothstep(.0, .045, arc)
            off = .0022 + .0085 * up + .004 * front * up * (1 - smoothstep(.6, 1, t))
            row.append([p, n, off, (i / n_u * U_REP, t)])
        rows.append(row)
    # Glätten: die Kappe soll nicht den Kanten des groben Körpernetzes folgen (sonst wellige Strähnen)
    for _ in range(6):
        new = [[r[0].copy() for r in row] for row in rows]
        for i in range(n_u + 1):
            for j in range(1, n_v):
                a, b = rows[(i - 1) % n_u][j][0], rows[(i + 1) % n_u][j][0]
                c, d = rows[i][j - 1][0], rows[i][j + 1][0]
                new[i][j] = rows[i][j][0] * .5 + (a + b + c + d) * .125
        for i in range(n_u + 1):
            for j in range(n_v + 1):
                rows[i][j][0] = new[i % n_u][j] if i == n_u else new[i][j]
    for row in rows:
        for r in row:
            q, nn, _, _ = head.bvh.find_nearest(r[0])
            out = (r[0] - q).normalized() if (r[0] - q).length > 1e-6 else nn
            if out.dot(r[1]) < 0:
                out = r[1]
            r[0] = q + out * r[2]
    rows = [[(r[0], r[3]) for r in row] for row in rows]
    # Ring geschlossen: die letzte Spalte teilt sich die Punkte mit der ersten, nur die Texturkoordinate läuft weiter
    vs = [[bm.verts.new(p) for p, _ in row] for row in rows[:n_u]]
    cap = []
    for i in range(n_u):
        for j in range(n_v):
            i1 = (i + 1) % n_u
            f = bm.faces.new((vs[i][j], vs[i1][j], vs[i1][j + 1], vs[i][j + 1]))
            cap.append(f)
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = rows[a][b][1]

    # ---------- Dutt: gewickelter Knoten ----------
    ax = nB.normalized()
    t1 = ax.cross(Vector((1, 0, 0))).normalized(); t2 = ax.cross(t1).normalized()
    R, H = .040, .031           # Breite und Höhe des Knotens
    c0 = pB + ax * (.016)
    N_GROOVE = 4.5              # Windungen von unten nach oben
    na, nt = 96, 40

    def surf(a, th):
        ph = N_GROOVE * th / math.pi + a / (2 * math.pi)
        groove = .5 - .5 * math.cos(2 * math.pi * ph)
        return R * math.sin(th) ** .8 * (1 - .11 * groove), H * math.cos(th) * (1 - .05 * groove)
    grid = []
    for ia in range(na + 1):
        a = 2 * math.pi * ia / na
        col = []
        for it in range(nt + 1):
            th = math.pi * it / nt        # 0 = oben, pi = unten (im Kopf)
            ph = N_GROOVE * th / math.pi + a / (2 * math.pi)
            r, h = surf(a, th)
            p = c0 + ax * h + (t1 * math.cos(a) + t2 * math.sin(a)) * r
            col.append((p, (ph * 2.2, .25 + .75 * a / (2 * math.pi))))
        grid.append(col)
    bv = [[bm.verts.new(p) for p, _ in col] for col in grid]
    bun_faces = []
    for ia in range(na):
        for it in range(nt):
            f = bm.faces.new((bv[ia][it], bv[ia][it + 1], bv[ia + 1][it + 1], bv[ia + 1][it]))
            bun_faces.append(f)
            for l, (a, b) in zip(f.loops, ((ia, it), (ia, it + 1), (ia + 1, it + 1), (ia + 1, it))):
                l[uv].uv = grid[a][b][1]

    # ---------- Zwei Locken an den Schläfen ----------
    curl_faces = []
    for sgn in (1, -1):
        d = head.dir_at_height(math.radians(63), brow_z + .006)
        d.x *= sgn
        p, n = head.hit(d)
        curl_faces += curl(bm, uv, head, p + n * .004, Vector((.04 * sgn, -.12, -1)).normalized(), .085)

    # Flächen nach außen drehen: Kappe weg von der Kopfmitte, Dutt weg von seiner Mitte
    bm.normal_update()
    for f, mid in curl_faces:
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - mid) < 0:
            f.normal_flip()
    cap = set(cap)
    for f in cap | set(bun_faces):
        ref = head.c if f in cap else c0
        if f.normal.dot(f.calc_center_median() - ref) < 0:
            f.normal_flip()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    g = ob.vertex_groups.new(name="head"); g.add(range(len(me.vertices)), 1.0, 'REPLACE')
    ob.parent = rig
    am = ob.modifiers.new("Armature", 'ARMATURE'); am.object = rig
    # Perlenkranz am Fuß des Dutts (eigenes Objekt <name>_pearls, die Seite blendet es mit der Frisur ein)
    th = .47 * math.pi
    pearl_ring(c0, ax, t1, t2, surf, th, 26, .0031, name + "_pearls", rig)
    return ob
