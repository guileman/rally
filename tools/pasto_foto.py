#!/usr/bin/env python3
"""Arma un mosaico de pasto sin costuras a partir de una foto tomada desde arriba.
Empareja la luz, y cubre el mosaico con recortes irregulares de la foto, girados al azar, que dan la vuelta por los bordes.
Uso: python3 tools/pasto_foto.py foto.jpg salida.webp [ancho real de la foto en m] [lado del mosaico en m]"""
import sys
import numpy as np
from PIL import Image, ImageOps

ent, sal = sys.argv[1:3]
ANCHO = float(sys.argv[3]) if len(sys.argv) > 3 else 2.2
LADO = float(sys.argv[4]) if len(sys.argv) > 4 else 6.0
S = 2048
rng = np.random.default_rng(7)
im = ImageOps.exif_transpose(Image.open(ent)).convert("RGB")
w = round(ANCHO * S / LADO)
im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
A = np.asarray(im, np.float32)
H, W = A.shape[:2]


def borra(F, s, vuelta):
    """Desenfoque gaussiano por FFT; vuelta: los bordes empalman."""
    p = 0 if vuelta else int(3 * s)
    G = np.pad(F, p, mode="reflect") if p else F
    fy, fx = np.fft.fftfreq(G.shape[0])[:, None], np.fft.rfftfreq(G.shape[1])[None]
    R = np.fft.irfft2(np.fft.rfft2(G) * np.exp(-2 * (np.pi * s) ** 2 * (fy ** 2 + fx ** 2)), G.shape)
    return R[p:p + F.shape[0], p:p + F.shape[1]] if p else R


def parejo(A, s, k, vuelta):
    """Saca las diferencias grandes de luz y de color (k = cuánto)."""
    O = np.empty_like(A)
    for c in range(3):
        O[..., c] = A[..., c] * (A[..., c].mean() / np.maximum(borra(A[..., c], s, vuelta), 8)) ** k
    return O


A = parejo(A, 90, 0.8, False)
rojo = borra(np.abs(borra(A[..., 0] - A[..., 1], 14, False) + 4), 60, False)   # dónde asoma la tierra
T = np.zeros((S, S, 3), np.float32)
ruido = [borra(rng.standard_normal((S, S)), s, True) for s in (22, 6, 1.6)]
ruido = sum(k * r / r.std() for k, r in zip((0.09, 0.07, 0.07), ruido))
R = 0.3 * min(H, W)                      # radio de cada recorte
paso = S / round(S / (R * 0.8))
n = round(S / paso)
celdas = [(i, j, v) for v in range(2) for i in range(n) for j in range(n)]
primeros = [c for c in celdas if c[2] == 0]; otros = [c for c in celdas if c[2]]
rng.shuffle(primeros); rng.shuffle(otros)
e = int(R * 1.35)
yy, xx = np.mgrid[-e:e + 1, -e:e + 1].astype(np.float32)
for i, j, v in list(primeros) + list(otros):
    cx, cy = (np.array([i, j]) + 0.5 * v + rng.uniform(-.3, .3, 2)) * paso
    r = R * (1 if v == 0 else rng.uniform(.5, .8)); a = rng.uniform(-np.pi, np.pi); co, si = np.cos(a), np.sin(a)
    px, py = (cx + xx).astype(int) % S, (cy + yy).astype(int) % S
    d = np.hypot(xx, yy) / r + np.roll(ruido, (int(rng.integers(S)), int(rng.integers(S))), (0, 1))[py, px]
    m = np.clip((1 - d) * r / 5 + .5, 0, 1) if v or T.any() else np.ones_like(d)
    # centro del recorte dentro de la foto; lo que se pasa del borde se refleja
    # de varios lugares al azar queda el más parejo: los claros de tierra se repiten menos
    C = [(rng.uniform(R * .9, W - R * .9), rng.uniform(R * .9, H - R * .9)) for _ in range(3)]
    ox, oy = min(C, key=lambda q: rojo[int(q[1]), int(q[0])]) if rng.random() < .75 else C[0]
    u, w_ = ox + xx * co - yy * si, oy + xx * si + yy * co
    u, w_ = np.abs(u), np.abs(w_)
    u, w_ = np.where(u > W - 2, 2 * (W - 2) - u, u), np.where(w_ > H - 2, 2 * (H - 2) - w_, w_)
    u, w_ = np.clip(u, 0, W - 2.001), np.clip(w_, 0, H - 2.001)
    x0, y0 = u.astype(int), w_.astype(int); fx, fy = (u - x0)[..., None], (w_ - y0)[..., None]
    c = (A[y0, x0] * (1 - fx) + A[y0, x0 + 1] * fx) * (1 - fy) + (A[y0 + 1, x0] * (1 - fx) + A[y0 + 1, x0 + 1] * fx) * fy
    vacio = T[py, px].sum(-1) == 0
    m = np.where(vacio, 1, m)[..., None]
    T[py, px] = T[py, px] * (1 - m) + c * m
T = parejo(T, 110, 0.75, True)
Image.fromarray(np.clip(T, 0, 255).astype(np.uint8)).save(sal, quality=80, method=6)
print("OK", sal, "media", T.mean((0, 1)).round(), "foto", (W, H))
