#!/usr/bin/env python3
"""Fotografía (Cycles) de racimos de ramas y matas de pasto armados con hojas escaneadas de ambientCG (CC0).
Cada especie da un atlas 2x2 RGBA. Uso: racimos.py <carpeta ambientcg> <salida> [especie ...] [--px 1024] [--spp 32]"""
import sys, os, glob, math, time
import numpy as np
import cv2
from scipy import ndimage
import bpy

args = sys.argv[1:]
def op(n, d):
    return type(d)(args[args.index(n) + 1]) if n in args else d
PX, SPP = op("--px", 1024), op("--spp", 32)
ACG, OUT = args[0], args[1]
QUE = [a for i, a in enumerate(args[2:], 2) if not a.startswith("--") and not args[i - 1].startswith("--")]

# hojas: (material, giro para que la base quede abajo, índices a usar)
E = {
    "eucalipto": dict(h=["LeafSet013"], largo=.15, n1=15, n2=20, ang=38, cae=.75, abre=.5, tono=(.93, 1.02, 1.0), sat=.62, val=1.05),
    "frondoso": dict(h=["LeafSet024"], largo=.085, n1=17, n2=23, ang=52, cae=.15, abre=.8, tono=(1.1, .97, .72), sat=.82, val=.88),
    "roble": dict(h=["LeafSet016"], largo=.105, n1=16, n2=19, ang=52, cae=.15, abre=.8, tono=(.95, .92, .8), sat=.85, val=.6),
    "otono": dict(h=["LeafSet027"], largo=.105, n1=16, n2=18, ang=52, cae=.25, abre=.8, tono=(1, 1, 1), sat=.95, val=.95),
    "algarrobo": dict(h=["LeafSet002"], largo=.13, n1=16, n2=14, ang=50, cae=.3, abre=.6, tono=(1.05, 1.0, .9), sat=.7, val=.95),
    "arbusto": dict(h=["LeafSet022"], largo=.09, n1=16, n2=20, ang=44, cae=.0, abre=.7, tono=(1, .98, .85), sat=.85, val=.8),
    "conifera": dict(h=["LeafSet019"], largo=.36, n1=19, n2=3, ang=52, cae=.12, abre=.25, tono=(1.05, 1.0, .85), sat=.85, val=1.25, coni=1),
    "seco": dict(h=[], n1=13, n2=11, ang=42, cae=0),
    "pasto_verde": dict(pasto=1, hojas=[("Foliage001", 1.0, 70), ("Foliage006", .8, 14)], tono=(1.12, 1.0, .75), sat=.85, val=1.15),
    "pasto_espigas": dict(pasto=1, hojas=[("Foliage001", .72, 46), ("Foliage003", .95, 9), ("Foliage002", 1.0, 7)], tono=(1.35, 1.08, .7), sat=.72, val=1.25),
    "pasto_seco": dict(pasto=1, hojas=[("Foliage001", .85, 62), ("Foliage002", 1.0, 11), ("Foliage003", .9, 5)], tono=(2.2, 1.5, .8), sat=.55, val=1.3),
    "paja_brava": dict(pasto=1, fino=1, hojas=[("Foliage001", 1.0, 120), ("Foliage002", 1.05, 9)], tono=(2.1, 1.45, .85), sat=.6, val=1.2),
    # mata serrana: hojas finas verdes y secas mezcladas, y varas derechas con espiga oscura
    "serrano": dict(pasto=1, fino=1, recto=1, hojas=[("Foliage001", .8, 120), ("Foliage001", .55, 70)], tono=(1.85, 1.42, .74), sat=.62, val=1.1, espigas=17),
    "serrano_verde": dict(pasto=1, recto=1, hojas=[("Foliage001", .62, 120)], tono=(1.45, 1.25, .66), sat=.75, val=1.1, espigas=6),
}
GIRO = {"LeafSet019": "der"}


def arch(m, q):
    return glob.glob(os.path.join(ACG, m, "*_%s.jpg" % q))[0]


_c = {}
def piezas(m):
    """Cada hoja suelta del escaneo: rectángulo en UV y proporción ancho/alto."""
    if m in _c:
        return _c[m]
    a = cv2.imread(arch(m, "Opacity"), 0)
    H, W = a.shape
    lb, n = ndimage.label(cv2.dilate((a > 90).astype(np.uint8), np.ones((5, 5))))
    L = []
    for i, s in enumerate(ndimage.find_objects(lb)):
        y, x = s
        h, w = y.stop - y.start, x.stop - x.start
        if h * w < 2e-3 * H * W * .6 or max(h, w) < .12 * H:
            continue
        L.append((x.start / W, 1 - y.stop / H, x.stop / W, 1 - y.start / H, w / h))
    _c[m] = L
    return L


def material(nombre, m=None, S=None):
    mt = bpy.data.materials.new(nombre)
    mt.use_nodes = True
    nt = mt.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputMaterial")
    dif, tra, mix = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
    mix.inputs[0].default_value = .28
    L(dif.outputs[0], mix.inputs[1]); L(tra.outputs[0], mix.inputs[2])
    if m:
        t, o = N("ShaderNodeTexImage"), N("ShaderNodeTexImage")
        t.image = bpy.data.images.load(arch(m, "Color")); o.image = bpy.data.images.load(arch(m, "Opacity")); o.image.colorspace_settings.name = "Non-Color"
        hs = N("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = S["sat"]; hs.inputs["Value"].default_value = S["val"]
        mu = N("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; esp = m in ("Foliage002", "Foliage003"); mu.inputs[7].default_value = (1.0, .95, .74, 1) if esp else (*S["tono"], 1)
        if esp:
            hs.inputs["Value"].default_value = 1.05; hs.inputs["Saturation"].default_value = .8
        vc = N("ShaderNodeVertexColor"); vc.layer_name = "c"
        m2 = N("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs[0].default_value = 1
        L(t.outputs[0], hs.inputs["Color"]); L(hs.outputs[0], mu.inputs[6]); L(mu.outputs[2], m2.inputs[6]); L(vc.outputs[0], m2.inputs[7])
        L(m2.outputs[2], dif.inputs[0]); L(m2.outputs[2], tra.inputs[0])
        nm = N("ShaderNodeNormalMap"); ni = N("ShaderNodeTexImage"); ni.image = bpy.data.images.load(arch(m, "NormalGL")); ni.image.colorspace_settings.name = "Non-Color"
        L(ni.outputs[0], nm.inputs["Color"]); L(nm.outputs[0], dif.inputs["Normal"])
        tp, mx, mr = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader"), N("ShaderNodeMapRange")
        mr.inputs[1].default_value = .35; mr.inputs[2].default_value = .65
        L(o.outputs[0], mr.inputs[0]); L(mr.outputs[0], mx.inputs[0]); L(tp.outputs[0], mx.inputs[1]); L(mix.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    else:
        mix.inputs[0].default_value = 0
        nz, cr = N("ShaderNodeTexNoise"), N("ShaderNodeValToRGB")
        nz.inputs["Scale"].default_value = 40
        c = S or ((.055, .036, .022), (.16, .12, .085))
        cr.color_ramp.elements[0].color = (*c[0], 1); cr.color_ramp.elements[1].color = (*c[1], 1)
        cr.color_ramp.elements[0].position = .35; cr.color_ramp.elements[1].position = .7
        L(nz.outputs[0], cr.inputs[0]); L(cr.outputs[0], dif.inputs[0]); L(mix.outputs[0], out.inputs[0])
    return mt


class Malla:
    def __init__(s):
        s.v, s.f, s.uv, s.c, s.m = [], [], [], [], []
        s.n = 0

    def tira(s, P, lado, ancho, uv=None, mat=0, col=(1, 1, 1), giro=None):
        """Tira plana a lo largo de los puntos P; `lado` = dirección del ancho."""
        k = len(P)
        x0, y0, x1, y1 = uv or (0, 0, 1, 1)
        for i, p in enumerate(P):
            t = i / (k - 1)
            w = ancho[i] if hasattr(ancho, "__len__") else ancho
            s.v += [p - lado * w / 2, p + lado * w / 2]
            if giro == "der":
                a, b = (x1 - (x1 - x0) * t, y0), (x1 - (x1 - x0) * t, y1)
            else:
                a, b = (x0, y0 + (y1 - y0) * t), (x1, y0 + (y1 - y0) * t)
            if i:
                j = s.n + 2 * i
                s.f.append((j - 2, j - 1, j + 1, j))
                s.uv += [q[0], q[1], b, a]
                s.c += [(*col, 1)] * 4
                s.m.append(mat)
            q = (a, b)
        s.n += 2 * k

    def tubo(s, P, R, mat):
        k = 5
        b0 = s.n
        for i, p in enumerate(P):
            d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            d = d / (np.linalg.norm(d) + 1e-9)
            a = np.cross(d, (0.3, .2, 1.)); a /= np.linalg.norm(a) + 1e-9
            b = np.cross(d, a)
            for j in range(k):
                g = j / k * 2 * math.pi
                s.v.append(p + (a * math.cos(g) + b * math.sin(g)) * R[i])
            if i:
                for j in range(k):
                    q = b0 + i * k
                    s.f.append((q - k + j, q - k + (j + 1) % k, q + (j + 1) % k, q + j))
                    s.uv += [(0, 0)] * 4; s.c += [(1, 1, 1, 1)] * 4; s.m.append(mat)
        s.n += k * len(P)

    def objeto(s, mats):
        me = bpy.data.meshes.new("r")
        me.from_pydata([tuple(map(float, p)) for p in s.v], [], s.f)
        me.uv_layers.new(name="u").data.foreach_set("uv", np.array(s.uv, np.float32).ravel())
        me.color_attributes.new("c", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.array(s.c, np.float32).ravel())
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.array(s.m, np.int32))
        o = bpy.data.objects.new("r", me)
        bpy.context.scene.collection.objects.link(o)
        return o


def uni(v):
    return v / (np.linalg.norm(v) + 1e-9)


def curva(p, d, largo, n, cae, r, ruido=.12):
    P = [p]
    for _ in range(n):
        d = uni(d + r.normal(0, ruido, 3) * (1, 1, .7) + np.array([0, -cae * .16, 0]))
        P.append(P[-1] + d * largo / n)
    return P


def rama(S, r, M):
    """Rama que nace en (0,0,0) y crece hacia +y; ocupa más o menos 1 x 1."""
    mh = {m: i + 1 for i, m in enumerate(S["h"])}
    def hoja(p, d, esc=1.):
        m = S["h"][r.integers(len(S["h"]))]
        pz = piezas(m)
        x0, y0, x1, y1, asp = pz[r.integers(len(pz))]
        g = GIRO.get(m)
        L = S["largo"] * esc * r.uniform(.7, 1.15)
        w = L * (1 / asp if g else asp)
        d = uni(d + np.array([0, -S["cae"], 0]) * r.uniform(.3, 1.3))
        nn = uni(np.array([0, .25, 1.]) + r.normal(0, S["abre"], 3))
        lado = uni(np.cross(d, nn)); nn = np.cross(lado, d)
        P = [p + d * L * t - nn * L * .18 * t * t * r.uniform(-.3, 1) for t in (0, .33, .66, 1)]
        k = r.uniform(.72, 1.12)
        M.tira(P, lado, w, (x0, y0, x1, y1), mh[m], (k * r.uniform(.94, 1.08), k, k * r.uniform(.9, 1.05)), g)
    tr = curva(np.zeros(3), np.array([r.uniform(-.1, .1), 1, 0]), .86, 9, S["cae"] * .2, r, .07)
    M.tubo(tr, np.linspace(.011, .003, len(tr)), 0)
    n1 = S["n1"]
    for i in range(n1):
        t = .10 + .88 * i / (n1 - 1)
        k = t * (len(tr) - 1); a = int(min(k, len(tr) - 2)); p = tr[a] + (tr[a + 1] - tr[a]) * (k - a)
        eje = uni(tr[a + 1] - tr[a])
        lad = np.array([eje[1], -eje[0], 0]) * (1 if i % 2 else -1)
        g = math.radians(S["ang"] * r.uniform(.8, 1.2) * (1.05 - .45 * t))
        d = uni(eje * math.cos(g) + lad * math.sin(g) + np.array([0, 0, r.uniform(-.45, .45)]))
        largo = (.52 * math.sin(math.pi * (.22 + .70 * t)) + .04) * r.uniform(.8, 1.15)
        if S.get("coni"):
            for q in range(S["n2"]):
                hoja(p, uni(d + r.normal(0, .16, 3)), (.55 + .75 * math.sin(math.pi * (.25 + .62 * t))))
            continue
        P = curva(p, d, largo, 6, S["cae"], r)
        M.tubo(P, np.linspace(.0055 if S["h"] else .007, .0016, len(P)), 0)
        if not S["h"]:
            for q in range(S["n2"]):
                u = r.uniform(.15, .95) * (len(P) - 1); b = int(u); pp = P[b] + (P[min(b + 1, len(P) - 1)] - P[b]) * (u - b)
                dd = uni(uni(P[-1] - P[0]) + r.normal(0, .55, 3) * (1, 1, .6) + np.array([0, .25, 0]))
                P2 = curva(pp, dd, largo * r.uniform(.25, .55), 5, 0, r, .16)
                M.tubo(P2, np.linspace(.0032, .0012, len(P2)), 0)
            continue
        for q in range(S["n2"]):
            u = (q + r.uniform(.2, .9)) / S["n2"] * (len(P) - 1); b = int(min(u, len(P) - 2)); pp = P[b] + (P[b + 1] - P[b]) * (u - b)
            e = uni(P[b + 1] - P[b]); l2 = np.array([e[1], -e[0], 0]) * (1 if q % 2 else -1)
            hoja(pp, uni(e * .75 + l2 * r.uniform(.4, 1) + np.array([0, 0, r.uniform(-.5, .5)])))
        hoja(P[-1], uni(P[-1] - P[-2]))


def mata(S, r, M):
    mh = {h: i + 1 for i, h in enumerate(dict.fromkeys(q[0] for q in S["hojas"]))}
    for m, alto, n in S["hojas"]:
        pz = piezas(m)
        for _ in range(int(n * 1.35 * r.uniform(.85, 1.15))):
            x0, y0, x1, y1, asp = pz[r.integers(len(pz))]
            esp = m in ("Foliage002", "Foliage003")
            L = alto * r.uniform(.42 if not esp else .72, .98)
            w = L * min(asp, .5) * (r.uniform(.55, .85) if S.get("fino") else (1. if esp else r.uniform(.8, 1.3)))
            if m == "Foliage001":
                w = min(w, .035)
            px = r.normal(0, .17)
            p = np.array([np.clip(px, -.42, .42), -.02, r.normal(0, .12)])
            ab = p[0] * .95 + r.normal(0, .24 if not esp else .12)
            d = uni(np.array([ab, 1, r.normal(0, .3)]))
            cu = r.uniform(.25, 1.25) * (.45 if esp else 1) * (1 if S.get("fino") else .85)
            if S.get("recto"):
                cu *= .5; d = uni(d * np.array([.55, 1, .7]))
            P = [p]
            k = 9
            for i in range(k):
                d = uni(d + np.array([np.sign(ab) * .07 * cu, -.13 * cu * (i / k) * 1.6, 0]))
                P.append(P[-1] + d * L / k)
            g = r.uniform(-1.1, 1.1)
            lado = uni(np.cross(d, np.array([math.sin(g), 0, math.cos(g)])))
            q = r.uniform(.68, 1.15)
            sec = r.random() < .35 and S.get("espigas")
            M.tira(P, lado, w, (x0, y0, x1, y1), mh[m], (q * (1.45 if sec else r.uniform(.88, 1.12)), q * (1.08 if sec else 1), q * r.uniform(.85, 1.1)))
    for _ in range(S.get("espigas", 0)):
        x = np.clip(r.normal(0, .15), -.34, .34)
        L = r.uniform(.78, 1.2)
        P = curva(np.array([x, -.02, r.normal(0, .1)]), uni(np.array([x * .45 + r.normal(0, .05), 1, r.normal(0, .05)])), L, 16, .02, r, .018)
        a = r.uniform(.5, .62)
        R = [.0022 if i / 16 < a else .0026 for i in range(17)]
        k = int(a * 16)
        M.tubo(P[:k + 1], R[:k + 1], len(mh) + 1)
        M.tubo(P[k:], R[k:], len(mh) + 2)
        # la espiga: barbas finas pegadas al tallo, apenas abiertas
        for _ in range(120):
            u = k + (16 - k) * r.uniform(0, 1); i = min(int(u), 15); p = P[i] + (P[i + 1] - P[i]) * (u - i)
            gr = math.sin(math.pi * min(1, .12 + .85 * (u - k) / (16 - k))) ** .5
            d = uni(uni(P[i + 1] - P[i]) + r.normal(0, .2, 3))
            q = r.uniform(.7, 1.5)
            M.tira([p, p + d * r.uniform(.018, .04) * (.5 + .5 * gr)], uni(np.cross(d, np.array([0, 0, 1.]))), r.uniform(.0025, .0045) * gr, None, len(mh) + 2, (q, q, q))


def escena():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    S.render.engine = "CYCLES"
    S.cycles.samples = SPP
    S.cycles.use_denoising = True
    S.cycles.transparent_max_bounces = 40
    S.cycles.max_bounces = 5
    S.render.film_transparent = True
    S.render.resolution_x = S.render.resolution_y = PX
    S.view_settings.view_transform = "Standard"
    S.render.image_settings.file_format = "PNG"; S.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.86, .93, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .85
    l = bpy.data.lights.new("s", "SUN"); l.energy = 3.0; l.angle = .35; l.color = (1, .95, .86)
    o = bpy.data.objects.new("s", l); S.collection.objects.link(o)
    from mathutils import Vector
    o.rotation_euler = Vector((.35, .9, .8)).to_track_quat("Z", "Y").to_euler()
    c = bpy.data.cameras.new("c"); c.type = "ORTHO"; o = bpy.data.objects.new("c", c); S.collection.objects.link(o); S.camera = o
    return S, o


def hacer(nom):
    S = E[nom]
    T = []
    marco = []
    for k in range(4):
        t0 = time.time()
        Sc, cam = escena()
        r = np.random.default_rng(1000 + k * 17 + sum(map(ord, nom)))
        M = Malla()
        if S.get("pasto"):
            mata(S, r, M)
            mats = [material("tallo")] + [material(h, h, S) for h in dict.fromkeys(q[0] for q in S["hojas"])]
            if S.get("espigas"):
                mats += [material("vara", None, ((.10, .085, .03), (.22, .18, .07))), material("espiga", None, ((.030, .016, .012), (.13, .075, .05)))]
        else:
            rama(S, r, M)
            mats = [material("tallo", None, ((.10, .085, .07), (.30, .27, .235)) if nom == "seco" else None)] + [material(h, h, S) for h in S["h"]]
        M.objeto(mats)
        V = np.array(M.v)
        if S.get("pasto"):
            # piso oculto apenas por debajo: la base queda más oscura
            lado, cx, cy = 1.75, 0, .84
        else:
            a, b = V[:, :2].min(0), V[:, :2].max(0)
            lado = max(b[0] - a[0], b[1] - a[1], .9) * 1.02
            cx, cy = (a[0] + b[0]) / 2, a[1] + lado / 2 - .01 * lado
        cam.data.ortho_scale = lado; cam.location = (cx, cy, 5)
        f = os.path.join(OUT, "_%s_%d.png" % (nom, k))
        Sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        T.append(cv2.imread(f, cv2.IMREAD_UNCHANGED))
        marco.append((float((0 - (cx - lado / 2)) / lado), float((0 - (cy - lado / 2)) / lado)))
        os.remove(f)
        print("##", nom, k, len(M.f), "caras %.0f s" % (time.time() - t0), "cobertura %.2f" % (T[-1][:, :, 3] > 100).mean(), flush=True)
    A = np.concatenate([np.concatenate(T[:2], 1), np.concatenate(T[2:], 1)], 0)
    cv2.imwrite(os.path.join(OUT, nom + ".png"), A)
    import json
    json.dump({"ancla": marco}, open(os.path.join(OUT, nom + ".json"), "w"))


def desde_arriba(sale, armar, mats, lado):
    """Una foto desde arriba de un cuadrado de `lado` metros."""
    Sc, cam = escena()
    M = Malla()
    armar(M)
    M.objeto(mats())
    cam.data.ortho_scale = lado; cam.location = (0, 6, 0); cam.rotation_euler = (-math.pi / 2, 0, 0)
    Sc.render.filepath = os.path.join(OUT, sale + ".png")
    bpy.ops.render.render(write_still=True)
    print("##", sale, len(M.f), "caras", flush=True)


def cesped(nom):
    """Mancha de pasto vista desde arriba, más rala hacia el borde: la base de cada mata."""
    S = E[nom]
    def armar(M):
        r = np.random.default_rng(77 + sum(map(ord, nom)))
        for q in range(95):
            a, d = r.uniform(0, 6.283), 1.05 * r.uniform(0, 1) ** .62
            g, k, n0 = r.uniform(0, 6.283), r.uniform(.34, .62), len(M.v)
            mata({**S, "hojas": [(h, alto, max(1, int(n * .22))) for h, alto, n in S["hojas"][:1]]}, r, M)
            c, z = math.cos(g), math.sin(g)
            for i in range(n0, len(M.v)):
                x, y, w = M.v[i]
                M.v[i] = np.array([(x * c - w * z) * k + math.cos(a) * d, y * k * .7, (x * z + w * c) * k + math.sin(a) * d])
    desde_arriba("arriba_" + nom, armar, lambda: [material("tallo")] + [material(h[0], h[0], S) for h in S["hojas"]], 2.6)


def hojas_sueltas():
    T = [("LeafSet027", .085, (1, .93, .8), .85, .8), ("LeafSet016", .09, (2.5, 1.12, .5), .6, .6), ("LeafSet024", .07, (3.0, 1.2, .5), .6, .66)]
    def armar(M):
        r = np.random.default_rng(12)
        P = []
        while len(P) < 15:
            p = r.uniform(-.23, .23, 2)
            if np.hypot(*p) < .235 and all(np.hypot(*(p - q)) > .055 for q in P):
                P.append(p)
        for i, p in enumerate(P):
            k = i % 3
            pz = piezas(T[k][0]); x0, y0, x1, y1, asp = pz[r.integers(len(pz))]
            L = T[k][1] * r.uniform(.7, 1.1)
            g = r.uniform(0, 6.283)
            d = uni(np.array([math.cos(g), r.normal(0, .12), math.sin(g)])); l = uni(np.cross(d, np.array([r.normal(0, .25), 1, r.normal(0, .25)])))
            b = np.array([p[0], .02 + i * .002, p[1]]) - d * L / 2
            u = np.array([0, 1, 0])
            c = r.uniform(.75, 1.1)
            M.tira([b + d * L * t + u * L * .12 * (2 * t - 1) ** 2 for t in (0, .25, .5, .75, 1)], l, L * asp, (x0, y0, x1, y1), k + 1, (c, c, c))
    desde_arriba("hojas_sueltas", armar, lambda: [material("tallo")] + [material(m, m, dict(tono=t, sat=s, val=v)) for m, _, t, s, v in T], .56)


for n in QUE or list(E) + ["arriba"]:
    if n == "arriba":
        for q in E:
            if E[q].get("pasto"):
                cesped(q)
        hojas_sueltas()
    elif n.startswith("arriba_"):
        cesped(n[7:])
    else:
        hacer(n)
