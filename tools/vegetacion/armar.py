#!/usr/bin/env python3
"""Arma los árboles, arbustos y pastos livianos (pocos triángulos, textura fotográfica) con los atlas de racimos.py.
Uso: armar.py <carpeta ambientcg> <carpeta atlas> <salida.json>
     armar.py <carpeta ambientcg> <carpeta atlas> <objetos.json> --serrano   agrega solo los pastos serranos a un archivo ya armado"""
import sys, os, math, json, base64, io, glob, zlib
import numpy as np
import cv2
from PIL import Image

ACG, ATL, SAL = sys.argv[1:4]
uni = lambda v: v / (np.linalg.norm(v) + 1e-9)
TEX, OBJ = {}, []


def sangrar(a):
    """Lleva el color de las hojas hacia la zona transparente para que no aparezcan bordes oscuros al achicar."""
    m = (a[:, :, 3] > 60).astype(np.float32)
    c = a[:, :, :3].astype(np.float32)
    niv = [(c * m[..., None], m)]
    while min(niv[-1][1].shape) > 2:
        p, q = niv[-1]
        niv.append((cv2.resize(p, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.resize(q, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)))
    ac = niv[-1][0] / np.maximum(niv[-1][1], 1e-4)[..., None]
    for p, q in niv[-2::-1]:
        ac = cv2.resize(ac, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_LINEAR)
        w = np.clip(q, 0, 1)[..., None]
        ac = np.where(w > .02, p / np.maximum(q, 1e-4)[..., None], ac) * (w > .02) + ac * (w <= .02)
    a = a.copy()
    a[:, :, :3] = np.where(m[..., None] > 0, c, ac).clip(0, 255)
    return a


# retoque de color de cada atlas: rojo, verde, azul, saturación
AJUSTE = {"conifera": (1.0, .80, .72, .78), "arbusto": (1.02, .92, .80, .85), "frondoso": (1.02, .97, .9, .9), "pasto_verde": (1.12, 1.02, .85, .85),
          "pasto_seco": (1.45, 1.36, 1.2, .95), "paja_brava": (1.32, 1.25, 1.1, .95), "pasto_espigas": (1.25, 1.2, 1.05, .95), "seco": (1.02, .97, .9, 1)}


def tex_atlas(n):
    k = "a_" + n
    if k not in TEX:
        a = cv2.imread(os.path.join(ATL, n + ".png"), cv2.IMREAD_UNCHANGED)
        if n in AJUSTE:
            R, G, B, sa = AJUSTE[n]
            c = a[:, :, :3].astype(np.float32) * np.array([B, G, R], np.float32)
            g = c @ np.array([.11, .59, .3], np.float32)
            a[:, :, :3] = (g[..., None] + (c - g[..., None]) * sa).clip(0, 255).astype(np.uint8)
        # apenas más gruesas: las puntas finas no desaparecen de lejos
        al = a[:, :, 3]
        a = sangrar(a)
        g = cv2.GaussianBlur(cv2.dilate(al, np.ones((3, 3))), (0, 0), .7)
        a[:, :, 3] = np.maximum(al, (g * .8).astype(np.uint8))
        guardar(k, a, 66)
    return k


def guardar(k, a, q):
    im = Image.fromarray(a[:, :, [2, 1, 0, 3]] if a.shape[2] == 4 else a[:, :, ::-1])
    b = io.BytesIO()
    im.save(b, "WEBP", quality=q, method=6, exact=True, **({"alpha_quality": 70} if a.shape[2] == 4 else {}))
    TEX[k] = b.getvalue()


def ruido(n, c, r):
    """Ruido suave que cierra en los bordes."""
    a = r.random((c, c), np.float32)
    a = np.pad(a, 2, mode="wrap")
    b = cv2.resize(a, None, fx=n / c, fy=n / c, interpolation=cv2.INTER_CUBIC)
    k = 2 * n // c
    return b[k:k + n, k:k + n]


# base de las matas: tinte del césped (rojo, verde, azul), saturación, cuánto cubre
BASE = {"pasto_verde": ((.98, .86, .62), .72, .80), "pasto_espigas": ((1.55, 1.18, .82), .5, .74), "pasto_seco": ((1.95, 1.42, .92), .42, .74), "paja_brava": ((1.8, 1.36, .88), .42, .70),
        "serrano": ((1.36, 1.14, .80), .5, .66), "serrano_verde": ((1.2, 1.0, .68), .62, .76)}


def tex_base(n):
    """Pasto visto desde arriba: foto de césped con borde irregular (manda el largo de cada mechón) y hojas sueltas encima."""
    k = "a_base_" + n
    if k not in TEX:
        N = 1024
        T, sa, cub = BASE[n]
        g = cv2.imread(glob.glob(os.path.join(ACG, "Grass001", "*_Color.jpg"))[0])
        g = cv2.resize(g, (N, N), interpolation=cv2.INTER_AREA)
        g = np.concatenate([np.concatenate([g, g[:, ::-1]], 1), np.concatenate([g[::-1], g[::-1, ::-1]], 1)], 0)[N // 3:N // 3 + N, N // 4:N // 4 + N].astype(np.float32)
        l = g @ np.array([.11, .59, .3], np.float32)
        g = (l[..., None] + (g - l[..., None]) * sa) * np.array(T[::-1], np.float32)
        r = np.random.default_rng(len(n) * 7)
        y, x = np.mgrid[0:N, 0:N] / N * 2 - 1
        m = cub + .55 - np.hypot(x, y) * 1.25 + (ruido(N, 6, r) - .5) * .8 + (ruido(N, 17, r) - .5) * .42 + (l / l.mean() - 1) * .30
        al = np.clip((m - .30) / .10, 0, 1) * np.clip((.79 + (ruido(N, 23, r) - .5) * .20 + (l / l.mean() - 1) * .22 - np.hypot(x, y)) / .07, 0, 1) * (np.hypot(x, y) < .86)
        g *= (.72 + .28 * np.clip((m - .3) / .5, 0, 1))[..., None]
        b = cv2.imread(os.path.join(ATL, "arriba_" + n + ".png"), cv2.IMREAD_UNCHANGED)
        b = cv2.resize(b, (N, N), interpolation=cv2.INTER_AREA).astype(np.float32)
        q = b[:, :, 3:] / 255
        R_, G_, B_, s2 = AJUSTE.get(n, (1, 1, 1, 1))
        c = b[:, :, :3] * np.array([B_, G_, R_], np.float32)
        a = np.zeros((N, N, 4), np.uint8)
        sal = al[..., None]
        a[:, :, 3] = (np.maximum(sal, q)[..., 0] * 255)
        a[:, :, :3] = ((c * q + g * sal * (1 - q)) / np.maximum(q + sal * (1 - q), .02)).clip(0, 255)
        guardar(k, sangrar(a), 60)
    return k


def tex_corteza(n, sat=1., val=1.):
    k = "c_%s_%d_%d" % (n, sat * 100, val * 100)
    if k not in TEX:
        a = cv2.imread(glob.glob(os.path.join(ACG, n, "*_Color.jpg"))[0])
        h = cv2.cvtColor(cv2.resize(a, (512, 512), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV).astype(np.float32)
        h[..., 1] *= sat; h[..., 2] *= val
        guardar(k, cv2.cvtColor(h.clip(0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR), 82)
    return k


class Parte:
    def __init__(s):
        s.p, s.n, s.t, s.c, s.i = [], [], [], [], []

    def cuad(s, P, N, T, C):
        b = len(s.p)
        s.p += P; s.n += N; s.t += T; s.c += C
        s.i += [b, b + 1, b + 2, b, b + 2, b + 3]


# y hacia arriba, como en el editor
def tubo(q, P, R, lados, met=1.4, vuelta=1, som=lambda p: 1., tapa=False):
    L = 0
    b0 = len(q.p)
    for i, p in enumerate(P):
        d = uni(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        a = uni(np.cross(d, (.13, .21, 1.))); b = np.cross(d, a)
        if i:
            L += np.linalg.norm(p - P[i - 1])
        for j in range(lados + 1):
            g = j / lados * 2 * math.pi
            n = a * math.cos(g) + b * math.sin(g)
            q.p.append(p + n * R[i]); q.n.append(n); q.t.append((j / lados * vuelta, L / met)); q.c.append(som(p) * (.86 + .14 * math.cos(g)))
        if i:
            for j in range(lados):
                u = b0 + i * (lados + 1) + j; w = u - lados - 1
                q.i += [w, u, w + 1, w + 1, u, u + 1]


def carta(q, base, arriba, normal, tam, k, ancla, nor, som, corte=1., esc=(1, 1)):
    """Una lámina con el racimo k; `base` es donde nace la rama y `arriba` hacia dónde crece."""
    u = uni(arriba); r = uni(np.cross(u, normal))
    ax, ay = ancla[k]
    cx, cy = k % 2, 1 - k // 2
    P, T = [], []
    for x, y in ((0, 0), (1, 0), (1, corte), (0, corte)):
        P.append(base + r * (x - ax) * tam * esc[0] + u * (y - ay) * tam * esc[1])
        e = .002
        T.append(((cx + min(max(x, e), 1 - e)) / 2, (cy + min(max(y, e), 1 - e)) / 2))
    q.cuad(P, [nor(p) for p in P], T, [som(p) for p in P])


def fib(n, r):
    g = r.uniform(0, 6.28)
    for i in range(n):
        y = 1 - 2 * (i + .5) / n
        a = g + i * 2.399963
        s = math.sqrt(1 - y * y)
        yield uni(np.array([s * math.cos(a), y, s * math.sin(a)]) + r.normal(0, .12, 3))


def copa(q, B, atlas, r, piso=0., osc=.42, cen=None):
    """Copa hecha de elipsoides B = [(centro, radios, cantidad, tamaño de rama)]."""
    an = json.load(open(os.path.join(ATL, atlas + ".json")))["ancla"]
    lo = min(c[1] - R[1] for c, R, _, _ in B); hi = max(c[1] + R[1] for c, R, _, _ in B)
    C = sum(np.array(c) * n for c, _, n, _ in B) / sum(n for _, _, n, _ in B) if cen is None else np.array(cen)
    ext = max(np.linalg.norm((np.array(c) - C)[[0, 2]]) + max(R[0], R[2]) for c, R, _, _ in B)
    def nor(p):
        return uni(uni(p - C) * .8 + np.array([0, .55, 0]))
    def som(p):
        h = np.clip((p[1] - lo) / (hi - lo), 0, 1); d = np.clip(np.linalg.norm((p - C)[[0, 2]]) / ext, 0, 1)
        return float(np.clip(osc + .36 * h + .30 * d ** 1.5 + .12 * h * d, .3, 1))
    k = r.integers(4)
    for c, R, n, tam in B:
        c, R = np.array(c, float), np.array(R, float)
        for d in fib(n, r):
            t = tam * r.uniform(.82, 1.15)
            punta = c + d * R * r.uniform(.86, 1.04)
            cre = uni(d * (1, .8, 1) + np.array([0, .32, 0]) + r.normal(0, .18, 3))
            base = punta - cre * t * .80
            if base[1] < piso:
                base[1] = piso + r.uniform(0, .1) * tam
            nn = uni(np.cross(cre, r.normal(0, 1, 3)) + d * .35)
            nn = uni(nn - cre * np.dot(nn, cre))
            k = (k + r.integers(1, 4)) % 4
            carta(q, base, cre, nn, t, k, an, nor, som, esc=(r.choice([-1, 1]), 1))


def curva(p, d, L, n, r, ru=.08, sube=0.):
    P = [np.array(p, float)]; d = uni(np.array(d, float))
    for _ in range(n):
        d = uni(d + r.normal(0, ru, 3) + np.array([0, sube / n, 0]))
        P.append(P[-1] + d * L / n)
    return P


def objeto(ident, nombre, cat, partes, col="ninguna", radio=.2, suelo=0, mats=(), **mas):
    V = np.concatenate([np.array(p.p) for p in partes])
    a, b = V.min(0), V.max(0)
    # ancho de la copa sin puntas sueltas
    dim = [float(b[0] - a[0]), float(b[1]), float(b[2] - a[2])]
    buf = b""
    me = []
    for p in partes:
        F = np.concatenate([np.array(p.p), np.array(p.n), np.array(p.t), np.array(p.c)[:, None]], 1).astype("<f4")
        I = np.array(p.i, "<u2")
        me.append([len(F), len(I)])
        buf += F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")
    OBJ.append(dict(id=ident, nombre=nombre, cat=cat, col=col, radio=radio, suelo=suelo, dim=[round(q, 3) for q in dim], mats=[dict(t=k, alfa=int(k[0] == "a")) for k in mats], partes=me, geo=base64.b64encode(buf).decode(), **mas))
    print("%-22s %5d triángulos  %s" % (nombre, sum(len(p.i) // 3 for p in partes), [round(q, 1) for q in dim]))


def arbol(ident, nombre, atlas, corteza, sem, alto, r0, B, tronco, ramas=6, radio=None, lados=7, osc=.42, inclina=.03, cat="arboles", cs=(1, 1), ru=.035):
    r = np.random.default_rng(sem)
    T, H = Parte(), Parte()
    P = curva((0, -.35, 0), (r.normal(0, inclina), 1, r.normal(0, inclina)), tronco + .35, 6, r, ru)
    R = [r0 * (1.35 if i == 0 else 1.0 - .62 * i / 6) for i in range(7)]
    tubo(T, P, R, lados, 1.6, 2 if r0 > .16 else 1, lambda p: .95 - .38 * np.clip(p[1] / tronco, 0, 1))
    for j in range(ramas):
        c, RR = B[j % len(B)][0], B[j % len(B)][1]
        i = r.integers(2, 6) if ramas > 2 else 5
        fin = np.array(c, float) + r.normal(0, .35, 3) * np.array(RR)
        a = P[i] + (P[i + 1] - P[i]) * r.uniform(0, 1)
        if fin[1] < a[1] + .2:
            fin[1] = a[1] + r.uniform(.3, 1) * RR[1]
        me = (a + fin) / 2 + np.array([0, -.08 * np.linalg.norm(fin - a), 0])
        tubo(T, [a, me, fin], [R[i] * .55, R[i] * .34, R[i] * .1], 4, 1.6, 1, lambda p: .58)
    copa(H, B, atlas, r, osc=osc)
    objeto(ident, nombre, cat, [T, H], "arbol", radio or round(r0, 2), 0, [tex_corteza(corteza, *cs), tex_atlas(atlas)])


def todos():
    arbol("v_frondoso", "Árbol frondoso", "frondoso", "Bark001", 5, 11, .24, [((0, 6.6, 0), (3.5, 3.2, 3.4), 52, 3.3), ((1.6, 5.0, .9), (2.3, 1.8, 2.2), 16, 2.8), ((-1.7, 5.2, -.8), (2.2, 1.9, 2.2), 16, 2.8), ((.2, 9.0, .1), (1.9, 1.7, 1.9), 14, 2.7)], 6.2, 6)
    arbol("v_roble", "Roble", "roble", "Bark001", 11, 9, .30, [((0, 5.6, 0), (3.9, 2.6, 3.8), 50, 3.3), ((2.4, 4.6, -.6), (2.2, 1.6, 2.1), 16, 2.7), ((-2.2, 4.8, 1.0), (2.2, 1.7, 2.2), 16, 2.7), ((0, 7.4, -.3), (2.3, 1.5, 2.2), 14, 2.6)], 4.8, 7, cs=(.9, .9))
    arbol("v_eucalipto", "Eucalipto", "eucalipto", "Bark009", 21, 18, .27, [((.3, 15.2, .2), (2.3, 2.5, 2.3), 26, 3.1), ((1.9, 12.3, .7), (2.0, 1.7, 2.0), 17, 2.9), ((-1.9, 11.4, -.5), (2.0, 1.7, 2.0), 17, 2.9), ((-.4, 13.4, 1.7), (1.8, 1.6, 1.7), 13, 2.8), ((.7, 9.4, -1.7), (1.6, 1.3, 1.6), 11, 2.6)], 14.6, 8, osc=.48, inclina=.05, cs=(.8, .92))
    arbol("v_alamo", "Álamo", "frondoso", "Bark001", 31, 17, .20, [((0, 3.8, 0), (1.45, 1.9, 1.45), 17, 2.0), ((0, 6.4, 0), (1.75, 2.3, 1.75), 26, 2.2), ((0, 9.4, 0), (1.75, 2.4, 1.75), 26, 2.2), ((0, 12.3, 0), (1.45, 2.2, 1.45), 20, 2.0), ((0, 14.9, 0), (.95, 1.8, .95), 13, 1.7)], 13.0, 0, osc=.44, inclina=.0, cs=(.5, 1.1), ru=.004)
    arbol("v_algarrobo", "Algarrobo", "algarrobo", "Bark012", 41, 6.5, .27, [((0, 4.6, 0), (3.2, 1.3, 3.1), 36, 2.4), ((2.5, 4.0, .6), (2.0, 1.1, 1.9), 17, 2.1), ((-2.3, 4.1, -.9), (2.0, 1.1, 2.0), 17, 2.1), ((.3, 5.4, -.6), (2.0, .9, 2.0), 13, 2.0)], 3.2, 8, osc=.5, inclina=.14, cs=(.7, .75))
    arbol("v_espinillo", "Espinillo", "algarrobo", "Bark012", 47, 3.6, .11, [((0, 2.3, 0), (1.5, 1.0, 1.5), 24, 1.5), ((.8, 1.7, -.4), (1.1, .8, 1.1), 11, 1.3), ((-.8, 1.8, .4), (1.1, .8, 1.1), 11, 1.3)], 1.7, 7, osc=.48, inclina=.2, cs=(.7, .7))
    arbol("v_otono", "Arce en otoño", "otono", "Bark001", 53, 9, .20, [((0, 5.7, 0), (2.9, 2.6, 2.8), 48, 2.9), ((1.2, 4.3, -.6), (2.0, 1.5, 2.0), 14, 2.4), ((-1.3, 4.5, .7), (2.0, 1.5, 2.0), 14, 2.4), ((0, 7.7, 0), (1.6, 1.4, 1.6), 12, 2.3)], 5.4, 6, osc=.52)
    arbol("v_seco", "Árbol seco", "seco", "Bark001", 61, 8, .20, [((0, 5.2, 0), (2.5, 2.3, 2.5), 24, 3.0), ((1.1, 3.9, .5), (1.8, 1.3, 1.8), 9, 2.5), ((-1.0, 4.2, -.6), (1.8, 1.3, 1.8), 9, 2.5)], 5.4, 9, osc=.72, inclina=.08, cs=(.35, 1.1))
    conifera()
    arbusto("v_arbusto", "Arbusto", "arbusto", 71, [((0, .75, 0), (.85, .75, .85), 17, 1.15), ((.45, .5, .3), (.6, .5, .6), 7, .95), ((-.45, .55, -.25), (.6, .55, .6), 7, .95)])
    arbusto("v_jarilla", "Jarilla", "algarrobo", 73, [((0, .95, 0), (.95, .9, .95), 19, 1.35), ((-.5, .6, .4), (.7, .6, .7), 7, 1.1)], .5)
    arbusto("v_matorral", "Matorral ancho", "roble", 79, [((0, .8, 0), (1.3, .8, 1.2), 22, 1.35), ((1.2, .6, .4), (.9, .6, .8), 10, 1.1), ((-1.2, .65, -.3), (.9, .65, .9), 10, 1.1)])
    arbusto("v_ramas", "Mata seca", "seco", 83, [((0, .55, 0), (.75, .6, .75), 13, 1.15)], .72)
    pasto("v_pasto_verde", "Pasto verde", "pasto_verde", 91, 9, 1.05, 1.25)
    pasto("v_pasto_espigas", "Pasto con espigas", "pasto_espigas", 92, 9, 1.05, 1.35)
    pasto("v_pasto_seco", "Pastizal seco", "pasto_seco", 93, 10, 1.05, 1.45)
    pasto("v_paja", "Paja brava", "paja_brava", 94, 6, .22, 1.9)
    serranos()
    hojas()
    piedritas()


def serranos():
    pasto("v_serrano", "Pasto serrano", "serrano", 95, 9, .95, 1.55)
    pasto("v_serrano_mata", "Mata serrana", "serrano", 96, 5, .2, 1.95)
    pasto("v_serrano_verde", "Pasto serrano verde", "serrano_verde", 97, 9, 1.0, 1.35)


def conifera():
    r = np.random.default_rng(67)
    an = json.load(open(os.path.join(ATL, "conifera.json")))["ancla"]
    T, H = Parte(), Parte()
    alto = 13.
    tubo(T, [np.array([0, y, 0.]) for y in (-.35, .4, 4, 8, 12.2)], [.30, .21, .16, .10, .03], 7, 1.6, 1, lambda p: .8 - .3 * min(1, p[1] / 3))
    n = 17
    g = 0
    for i in range(n):
        t = i / (n - 1)
        y = .9 + (alto - 2.0) * t ** .92
        L = (3.1 * (1 - t) ** .85 + .75) * r.uniform(.92, 1.06)
        m = 6 if t < .75 else 5
        g += .55
        for j in range(m):
            a = g + j / m * 2 * math.pi + r.normal(0, .1)
            f = np.array([math.cos(a), 0, math.sin(a)])
            cae = (-.30 + .62 * t) + r.normal(0, .06)
            d = uni(f + np.array([0, cae, 0]))
            b = np.array([0, y + r.normal(0, .12), 0]) + f * .05
            la = np.cross(d, (0, 1, 0))
            for s in ((-1, 1) if t < .9 else (1,)):
                inc = s * r.uniform(.35, .75)
                nn = uni(uni(np.cross(la, d)) * math.cos(inc) + la * math.sin(inc))
                nn = nn if nn[1] > 0 else -nn
                som = lambda p, y=y, L=L, t=t: float(np.clip(.40 + .50 * (np.linalg.norm(p[[0, 2]]) / L) ** 1.2 + .14 * t, .3, 1))
                carta(H, b, d, nn, L, r.integers(4), an, lambda p: uni(np.array([p[0], .9 + .3 * L, p[2]])), som, esc=(r.choice([-1, 1]) * .85, 1))
    for j in range(3):
        a = j * math.pi / 3
        carta(H, np.array([0, alto - 1.5, 0.]), np.array([0, 1., 0]), np.array([math.cos(a), 0, math.sin(a)]), 1.55, j, an, lambda p: np.array([0, 1., 0]), lambda p: .95, esc=(.6, 1))
    objeto("v_abeto", "Abeto", "arboles", [T, H], "arbol", .2, 0, [tex_corteza("Bark012", .7, .7), tex_atlas("conifera")])


def arbusto(ident, nombre, atlas, sem, B, osc=.46):
    r = np.random.default_rng(sem)
    H = Parte()
    copa(H, B, atlas, r, piso=-.08, osc=osc, cen=(0, .15, 0))
    objeto(ident, nombre, "arbustos", [H], "arbusto", .3, 1, [tex_atlas(atlas)])


def pasto(ident, nombre, atlas, sem, n, disp, tam):
    r = np.random.default_rng(sem)
    H = Parte()
    an = json.load(open(os.path.join(ATL, atlas + ".json")))["ancla"]
    g = r.uniform(0, 3)
    for i in range(n):
        a = g + i * 2.399963
        ra = disp * (.86 if disp > .5 else 1) * math.sqrt((i + .3) / n)
        b = np.array([math.cos(a) * ra, -.05, math.sin(a) * ra])
        h = i * math.pi / n * 2.0 + r.normal(0, .25)
        nn = np.array([math.cos(h), 0, math.sin(h)])
        up = uni(np.array([0, 1, 0]) + nn * r.normal(0, .16))
        t = tam * r.uniform(.82, 1.12)
        carta(H, b, up, nn, t, i % 4, an, lambda p: np.array([0, 1., 0]), lambda p: float(np.clip(.60 + .75 * p[1] / t, .55, 1)), corte=.8, esc=(r.choice([-1, 1]), 1))
    # base horizontal: casquete muy bajo para que el borde se hunda en el suelo y no flote
    Q = Parte()
    R = 1.75 if disp > .5 else 1.1
    for x, z in [(0, 0)] + [(math.cos(k * math.pi / 7) * f, math.sin(k * math.pi / 7) * f) for f in (.55, 1.0) for k in range(14)]:
        f = math.hypot(x, z)
        Q.p.append(np.array([x * R, .055 - .075 * f * f, z * R])); Q.n.append(uni(np.array([x * .1, 1, z * .1]))); Q.t.append((.5 + x * .5, .5 + z * .5)); Q.c.append(.95)
    for k in range(14):
        a, b = 1 + k, 1 + (k + 1) % 14
        Q.i += [0, b, a, a, b, b + 14, a, b + 14, a + 14]
    objeto(ident, nombre, "pastos", [H, Q], "ninguna", .2, 1, [tex_atlas(atlas), tex_base(atlas)])


def hojas():
    """Hojas sueltas en un plano de 0,5 m, a 3,5 cm del suelo."""
    a = cv2.imread(os.path.join(ATL, "hojas_sueltas.png"), cv2.IMREAD_UNCHANGED)
    guardar("a_hojas", sangrar(cv2.resize(a, (512, 512), interpolation=cv2.INTER_AREA)), 78)
    Q, m = Parte(), .25
    up = np.array([0, 1., 0])
    Q.cuad([np.array([x, .035, z]) for x, z in ((-m, m), (m, m), (m, -m), (-m, -m))], [up] * 4, [(0, 0), (1, 0), (1, 1), (0, 1)], [1.] * 4)
    objeto("v_hojas", "Hojas sueltas", "pastos", [Q], "ninguna", .1, 1, ["a_hojas"], sep=.35, dens=40, pincel=5)


def piedritas():
    """Piedras sueltas de 1 a 5 cm repartidas en 1 m de diámetro, sin colisión."""
    r = np.random.default_rng(17)
    c = cv2.imread(glob.glob(os.path.join(ACG, "Rock045", "*_Color.jpg"))[0])
    c = cv2.resize(c, (512, 512), interpolation=cv2.INTER_AREA).astype(np.float32)
    c = c / c.mean((0, 1))
    M = [(186, 180, 168), (168, 148, 124), (180, 144, 118), (212, 205, 190)]     # gris, parda, rojiza, clara
    f = [np.clip((1 + (c - 1) * 1.25) * np.array(m[::-1], np.float32), 0, 255) for m in M]
    guardar("p_piedritas", np.concatenate([np.concatenate(f[:2], 1), np.concatenate(f[2:], 1)], 0).astype(np.uint8), 82)
    t = (1 + 5 ** .5) / 2
    ico = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]) / math.hypot(1, t)
    fi = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    oc = np.array([(1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1), (0, 1, 0), (0, -1, 0)], float)
    fo = [(4, 1, 0), (4, 2, 1), (4, 3, 2), (4, 0, 3), (5, 0, 1), (5, 1, 2), (5, 2, 3), (5, 3, 0)]
    Q, P = Parte(), []
    sol = uni(np.array([.45, .8, .35]))
    tam = np.sort(np.concatenate([r.uniform(.036, .05, 14), r.uniform(.021, .036, 20), r.uniform(.01, .02, 28)]))[::-1]
    for d in tam:
        for _ in range(60):
            a, e = r.uniform(0, 6.283), .475 * r.uniform(0, 1) ** .55
            p = np.array([math.cos(a) * e, math.sin(a) * e])
            if all(math.hypot(*(p - q)) > (d + dq) * .55 for q, dq in P):
                break
        P.append((p, d))
        V, F = (ico, fi) if d > .02 else (oc, fo)
        V = V * r.uniform(.78, 1.12, (len(V), 1)) * np.array([1, r.uniform(.5, .78), r.uniform(.68, .95)]) * d / 2
        g = r.uniform(0, 6.283, 3) * np.array([.12, 1, .12])
        cy, sy = math.cos(g[1]), math.sin(g[1])
        V = V @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]).T
        V[:, 1] += g[0] * V[:, 0] * .5
        V[:, 1] -= V[:, 1].min() + d * .09
        V += np.array([p[0], 0, p[1]])
        k = r.choice(4, p=[.38, .27, .15, .20])
        o = r.uniform(.12, .38, 2)
        for f3 in F:
            w = V[list(f3)]
            n = np.cross(w[1] - w[0], w[2] - w[0])
            if np.dot(n, w.mean(0) - np.array([p[0], V[:, 1].mean(), p[1]])) < 0:
                w = w[::-1]; n = -n
            n = uni(n)
            if n[1] < -.45:
                continue                # la cara de abajo no se ve
            b = len(Q.p)
            e1 = uni(w[1] - w[0]); e2 = np.cross(n, e1)
            for v in w:
                q = v - w.mean(0)
                Q.p.append(v); Q.n.append(uni(n * .7 + uni(v - np.array([p[0], 0, p[1]])) * .5))
                Q.t.append(((k % 2 + np.clip(o[0] + q @ e1 * 5, .02, .48) * 2) / 2, (1 - k // 2 + np.clip(o[1] + q @ e2 * 5, .02, .48) * 2) / 2))
                Q.c.append(float(np.clip((.70 + .34 * max(0, n @ sol)) * (.74 + .26 * min(1, v[1] / (d * .35))), .3, 1)))
            Q.i += [b, b + 1, b + 2]
    objeto("v_piedritas", "Piedras sueltas", "rocas", [Q], "ninguna", .1, 1, ["p_piedritas"], sep=.7, dens=25, pincel=5)


if "--serrano" in sys.argv:
    J = json.load(open(SAL))
    serranos()
    J["tex"].update({k: base64.b64encode(v).decode() for k, v in TEX.items()})
    N = {o["id"] for o in OBJ}
    J["obj"] = [o for o in J["obj"] if o["id"] not in N]
    i = max(k for k, o in enumerate(J["obj"]) if o["cat"] == "pastos" and o["id"] != "v_hojas") + 1
    J["obj"][i:i] = OBJ
    json.dump(J, open(SAL, "w"), ensure_ascii=False)
    sys.exit()
todos()
if os.path.exists(os.path.join(ATL, "rocas.json")):
    D = json.load(open(os.path.join(ATL, "rocas.json")))
    for k, v in D["tex"].items():
        TEX[k] = base64.b64decode(v)
    OBJ += D["obj"]
json.dump({"tex": {k: base64.b64encode(v).decode() for k, v in TEX.items()}, "obj": OBJ}, open(SAL, "w"), ensure_ascii=False)
print({k: len(v) // 1024 for k, v in TEX.items()}, "total %.1f MB" % (os.path.getsize(SAL) / 1e6))
