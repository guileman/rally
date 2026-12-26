"""Arma texturas_reales.rbrtex desde los .zip 1K-JPG de ambientCG (CC0) ya descomprimidos: armar_paquete.py <carpeta> <salida>"""
import sys, os, io, json, struct, glob
import numpy as np
from PIL import Image
SRC, OUT = sys.argv[1:3]
# clase: (material, metros, croma, claro, tinte)
M = {
 "gravelfino": ("Ground062L", 3.0, 0.9, 1, None), "gravel": ("Gravel033", 2.0, 1, 1, None), "grueso": ("Gravel040", 2.0, 1, 1, None),
 "dirt": ("Ground025", 2.2, 0.85, 0.92, None), "mud": ("Ground025", 2.2, 0.6, 0.42, None), "sand": ("Ground087", 2.5, 0.8, 1, None),
 "asphalt": ("Asphalt013", 2.0, 0.15, 1.05, None), "grass": ("Grass001", 1.6, 0.75, 1.1, None), "wild": ("Ground037", 2.1, 0.75, 0.85, None),
 "dryGrass": ("Ground037", 2.1, 0.35, 1.0, (1.12, 1.0, 0.72)), "forestFloor": ("Ground023", 2.0, 1, 1.1, None), "rock": ("Rock045", 2.4, 0.7, 1, None)}
def leer(n, s, modo="RGB"):
    f = glob.glob(os.path.join(SRC, n, "*_%s.jpg" % s))
    return np.asarray(Image.open(f[0]).convert(modo), np.float32) if f else None
def jpg(a, q):
    b = io.BytesIO(); Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)).save(b, "JPEG", quality=q, subsampling=0); return b.getvalue()
cab, dat = {}, b""
for k, (n, m, cr, cl, ti) in M.items():
    c, ao, nr, h, ro = leer(n, "Color"), leer(n, "AmbientOcclusion", "L"), leer(n, "NormalGL"), leer(n, "Displacement", "L"), leer(n, "Roughness", "L")
    l = c.mean(-1, keepdims=True)
    c = (l + (c - l) * cr) * cl
    if ti: c = c.mean(-1, keepdims=True) * np.array(ti)
    # altura ecualizada: su valor es directamente el porcentaje de superficie que queda por debajo
    o = np.argsort(h.ravel() + np.random.default_rng(1).random(h.size) * 0.5, kind="stable"); e = np.empty(h.size, np.float32); e[o] = np.linspace(0, 255, h.size); e = e.reshape(h.shape)
    B = [jpg(c, 88), jpg(np.dstack([nr[..., 0], nr[..., 1], e]), 74), jpg(np.dstack([ao if ao is not None else np.full(h.shape, 255.0), ro, ro]), 55)]
    cab[k] = {"origen": "ambientCG " + n, "metros": m, "tam": [len(b) for b in B]}
    dat += b"".join(B); print(k, n, [len(b) // 1024 for b in B])
J = json.dumps({"formato": 1, "licencia": "CC0 1.0 - ambientcg.com", "clases": cab}).encode()
open(OUT, "wb").write(b"RBRTEX1\n" + struct.pack("<I", len(J)) + J + dat); print(os.path.getsize(OUT) / 1e6, "MB")
