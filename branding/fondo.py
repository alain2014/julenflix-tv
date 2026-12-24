"""Genera los fondos de la app: brillo cálido (el que se usa) y monogramas.

Uso: python3 branding/fondo.py {brillo|monogramas} SALIDA
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1920, 1080
BASE = np.array([0x14, 0x14, 0x14], np.float32)
AMARILLO = np.array([0xFF, 0xC1, 0x07], np.float32)
NARANJA = np.array([0xFF, 0x98, 0x20], np.float32)  # un amarillo tan oscuro se ve verdoso


def brillo(cx, cy, rx, ry, fuerza):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x / W - cx) / rx) ** 2 + ((y / H - cy) / ry) ** 2)
    t = np.clip(1 - d, 0, 1)
    return fuerza * t * t * (3 - 2 * t)


def monogramas(fuerza):
    logo = Image.open(Path(__file__).parent / "icono.jpg").convert("L").crop((90, 330, 935, 695))
    logo = logo.point(lambda v: 255 if v > 110 else 0).resize((150, 65), Image.LANCZOS)
    capa = Image.new("L", (W * 2, H * 2))
    for fila, y in enumerate(range(0, H * 2, 150)):
        for x in range(-150 + (fila % 2) * 140, W * 2, 280):
            capa.paste(logo, (x, y))
    capa = capa.rotate(18, Image.BICUBIC).crop((W // 2, H // 2, W // 2 + W, H // 2 + H))
    return np.asarray(capa, np.float32) / 255 * fuerza


modo, salida = sys.argv[1:]
if modo == "brillo":
    color, alfa = NARANJA, brillo(0.85, -0.05, 0.85, 1.15, 0.17) + brillo(0.0, 1.1, 0.6, 0.7, 0.07)
else:
    color, alfa = AMARILLO, monogramas(0.05) + brillo(0.5, 0.0, 0.9, 1.0, 0.04)
img = BASE + (color - BASE) * alfa[..., None]
# Un poco de ruido para que el degradado no se vea a bandas en la tele
img += np.random.default_rng(1).uniform(-1, 1, (H, W, 1))
Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8)).save(salida, quality=92, subsampling=0)
