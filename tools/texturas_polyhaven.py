#!/usr/bin/env python3
"""Baja las texturas de roca de Poly Haven (licencia CC0) y las deja listas en src/edit3d/fotos.
De cada una se usan el color (2048 px) y el mapa de altura (512 px, para que la mezcla asome por las partes altas).
Uso: python3 tools/texturas_polyhaven.py"""
import io, json, os, urllib.request
import numpy as np
from PIL import Image

SAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src/edit3d/fotos")
CALIDAD = {"rocky_terrain_02": 60, "rocky_terrain_03": 60, "rocks_ground_02": 66, "rocks_ground_05": 66, "marble_cliff_06": 66}


def baja(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()


for t, q in CALIDAD.items():
    F = json.loads(baja("https://api.polyhaven.com/files/" + t))
    F = {k.lower()[:4]: v for k, v in F.items()}
    Image.open(io.BytesIO(baja(F["diff"]["2k"]["jpg"]["url"]))).convert("RGB").save(os.path.join(SAL, t + ".webp"), quality=q, method=6)
    h = np.asarray(Image.open(io.BytesIO(baja(F["disp"]["1k"]["png"]["url"]))), np.float32)
    h = h[..., 0] if h.ndim == 3 else h
    h = h.reshape(512, 2, 512, 2).mean((1, 3))
    a, b = np.percentile(h, (0.5, 99.5))
    Image.fromarray((np.clip((h - a) / (b - a), 0, 1) * 255).astype(np.uint8)).save(os.path.join(SAL, t + "_h.webp"), quality=70, method=6)
    print(t, [os.path.getsize(os.path.join(SAL, t + s)) // 1024 for s in (".webp", "_h.webp")], "KB")
