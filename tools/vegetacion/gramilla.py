#!/usr/bin/env python3
"""Gramilla corta en 3D: un manto visto desde arriba con el borde recortado y láminas bajas de hojas cortas.
Todo dibujado por cálculo, en una sola textura. Agrega los objetos al archivo.  gramilla.py <objetos.json>"""
import sys, json, base64, math, io
import numpy as np, cv2
SAL = sys.argv[1]; J = json.load(open(SAL)); r = np.random.default_rng(11)
T = 1024; Q = 2                      # se dibuja al doble y se achica: bordes suaves
VE = [(98, 104, 60), (116, 118, 70), (132, 130, 82)]; SE = [(158, 146, 100), (178, 164, 118)]
A = np.zeros((T * Q, T * Q, 4), np.uint8)


def color(seco, k):
    P = SE if r.random() < seco else VE; f = r.random() * (len(P) - 1); a, b = P[int(f)], P[min(len(P) - 1, int(f) + 1)]
    return [float(np.clip((p + (q - p) * (f % 1)) * k, 0, 255)) for p, q in zip(a, b)]


def hoja(x, y, an, L, w, k, seco, cu):
    """Hoja en 4 tramos: se afina y se aclara hacia la punta."""
    c = color(seco, 1)
    for i in range(4):
        x2, y2 = x + math.cos(an) * L / 4, y + math.sin(an) * L / 4; v = k * (.62 + .13 * i)
        cv2.line(A, (int(x * 16), int(y * 16)), (int(x2 * 16), int(y2 * 16)), [q * v for q in c] + [255], max(1, round(w * (1 - i * .22))), cv2.LINE_AA, 4)
        x, y, an = x2, y2, an + cu / 4


# láminas: 4 franjas de 1,2 m x 9 cm (1020 x 76 px cada una)
FR = [(2, 4 + k * 80, 1020, 76) for k in range(4)]
for x0, y0, w, h in FR:
    n = 520
    for i in range(n):
        z = i / n; L = h * Q * r.uniform(.35, .95) * (1 - .25 * z)
        hoja((x0 + 14 + r.random() * (w - 28)) * Q, (y0 + h) * Q - 1, -math.pi / 2 + r.normal(0, .28), L, 7, .84 + .36 * z, .36, r.normal(0, .5))
    A[(y0 + h) * Q:(y0 + h + 4) * Q] = 0
# manto visto desde arriba: 1,5 m en 680 px, con el borde irregular
X0, Y0, W = 4, 332, 680; cx, cy = (X0 + W / 2) * Q, (Y0 + W / 2) * Q; R = W / 2 * Q
for i in range(24000):
    # tupido solo en el centro y cada vez más ralo: se funde con el suelo, sin borde de disco
    z = i / 24000; an = r.random() * 6.2832; d = math.sqrt(r.random()); bo = .84 + .08 * math.sin(3 * an + 1) + .06 * math.sin(7 * an + 2)
    if d > bo or r.random() > (1 - d / bo) ** 1.5 * .75: continue
    hoja(cx + math.cos(an) * d * R, cy + math.sin(an) * d * R, r.random() * 6.2832, r.uniform(24, 54), 5, .86 + .34 * z, .36, r.normal(0, .7))
A = cv2.resize(A, (T, T), interpolation=cv2.INTER_AREA)
# el color de las hojas sigue por la zona transparente: sin bordes oscuros de lejos
al = A[:, :, 3].astype(np.float32) / 255; col = A[:, :, :3].astype(np.float32); niv = [(col, al)]
while min(niv[-1][1].shape) > 2:
    p, q = niv[-1]; niv.append((cv2.resize(p, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.resize(q, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)))
ac = niv[-1][0] / np.maximum(niv[-1][1], 1e-4)[..., None]
for p, q in niv[-2::-1]:
    ac = cv2.resize(ac, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_LINEAR); ac = np.where(q[..., None] > .02, p / np.maximum(q, 1e-4)[..., None], ac)
A[:, :, :3] = ac.clip(0, 255)
from PIL import Image
b = io.BytesIO(); Image.fromarray(A).save(b, "WEBP", quality=80, method=6, exact=True, alpha_quality=80)
J["tex"]["a_gramilla"] = base64.b64encode(b.getvalue()).decode()
M = cv2.resize(A[Y0:Y0 + W, X0:X0 + W], (124, 124), interpolation=cv2.INTER_AREA); m = io.BytesIO(); Image.fromarray(M).save(m, "WEBP", quality=82)
MINI = "data:image/webp;base64," + base64.b64encode(m.getvalue()).decode(); OBJ = []


def lamina(P, x, z, g, s, hu):
    x0, y0, w, h = FR[r.integers(4)]; b = len(P["v"]); f = -1 if r.random() < .5 else 1
    for q, t in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
        a = q * .6 * s * f
        P["v"].append((x + a * math.cos(g), t * .09 * s * hu - .008, z + a * math.sin(g), 0, 1, 0, (x0 + w * (q + 1) / 2) / T, 1 - (y0 + h - .5 - t * (h - 1)) / T, .9 if not t else 1.))
    P["i"] += [b, b + 1, b + 2, b, b + 2, b + 3]


def manto(P, x, z, g, s, y=.018):
    """Rueda de 8 gajos: el borde se hunde apenas en el suelo."""
    b = len(P["v"]); u, v, w = (X0 + W / 2) / T, 1 - (Y0 + W / 2) / T, W / 2 / T
    P["v"].append((x, y, z, 0, 1, 0, u, v, 1.))
    for k in range(8):
        a = k * math.pi / 4; c, e = math.cos(a), math.sin(a)
        P["v"].append((x + (c * math.cos(g) - e * math.sin(g)) * .75 * s, .004, z + (c * math.sin(g) + e * math.cos(g)) * .75 * s, 0, 1, 0, u + c * w, v - e * w, 1.))
        P["i"] += [b, b + 1 + (k + 1) % 8, b + 1 + k]


def objeto(i, nombre, P, **mas):
    F = np.array(P["v"], "<f4"); I = np.array(P["i"], "<u2"); a, b_ = F[:, :3].min(0), F[:, :3].max(0)
    OBJ.append(dict(id=i, nombre=nombre, col="ninguna", radio=.2, suelo=1, dim=[round(float(q), 3) for q in (b_[0] - a[0], b_[1], b_[2] - a[2])], mats=[dict(t="a_gramilla", alfa=1)], partes=[[len(F), len(I)]], geo=base64.b64encode(F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")).decode(), thumb=MINI, **mas))
    print("%-28s %3d triángulos %s" % (nombre, len(I) // 3, OBJ[-1]["dim"]))


P = dict(v=[], i=[]); manto(P, 0, 0, 0, 1)
for k in range(7):
    a = k * 2.4; d = .42 * math.sqrt(k / 7); lamina(P, math.cos(a) * d, math.sin(a) * d, k * 1.1, .8, 1)
objeto("v_gramilla", "Gramilla corta", P, cat="pastos", sep=.9, dens=70, pincel=6)
P = dict(v=[], i=[])
for k in range(9):
    a = k * 2.4; d = 2.7 * math.sqrt(k / 9); x, z = math.cos(a) * d, math.sin(a) * d
    manto(P, x, z, r.uniform(0, 6.28), 2.3, .03); lamina(P, x, z, k * 1.1, 2, .8)
objeto("l_gramilla", "Gramilla (manchón)", P, cat="lejos", sep=3.2, dens=6, pincel=30, peso=5)
N = {o["id"] for o in OBJ}; L = [o for o in J["obj"] if o["id"] not in N]
k = next(i for i, o in enumerate(L) if o["id"] == "v_pasto_verde"); L.insert(k, OBJ[0]); k = next(i for i, o in enumerate(L) if o["id"] == "l_pasto_seco"); L.insert(k, OBJ[1]); J["obj"] = L
json.dump(J, open(SAL, "w"), ensure_ascii=False); Image.fromarray(A).save("/tmp/gramilla.png")
print("textura %d KB" % (len(b.getvalue()) // 1024))
