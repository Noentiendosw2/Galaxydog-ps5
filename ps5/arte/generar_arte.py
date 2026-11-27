#!/usr/bin/env python3
"""Arte genérico del título PS5 (fondo e ícono), generado desde cero: sin ninguna imagen de terceros.

Una galaxia (nebulosa de ruido fractal, estrellas, un planeta en sombra) y cuatro naves en formación vistas solo como
siluetas oscuras con el brillo de sus motores. Las naves son triángulos genéricos (alas en flecha simples), no un
diseño reconocible de ningún juego.

  python3 generar_arte.py [carpeta_salida]      → fondo_3840x2160.png, fondo_1920x1080.png, icono_512.png

Requiere numpy y Pillow. Determinista (semilla fija): el mismo resultado en cualquier PC.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SEMILLA = 1993


def ruido_fractal(h, w, rng, octavas=6, base=4):
    """Ruido de valor suavizado por octavas (0..1)."""
    total = np.zeros((h, w), np.float32)
    amp, suma = 1.0, 0.0
    for o in range(octavas):
        n = base * (2 ** o)
        g = rng.random((n + 1, int(n * w / h) + 2)).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        total += amp * (np.asarray(im, np.float32) / 255.0)
        suma += amp
        amp *= 0.5
    total /= suma
    total -= total.min()
    return total / max(total.max(), 1e-6)


def galaxia(w, h, rng):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    # fondo: azul muy oscuro a violeta
    base = np.zeros((h, w, 3), np.float32)
    base[..., 0] = 0.02 + 0.03 * (x / w)
    base[..., 1] = 0.02
    base[..., 2] = 0.06 + 0.05 * (y / h)
    # nebulosa: dos capas de ruido, coloreadas (magenta / cian), más intensa en una banda diagonal
    n1 = ruido_fractal(h, w, rng, 7, 3)
    n2 = ruido_fractal(h, w, rng, 7, 3)
    banda = np.exp(-((((x / w) - 0.15) - (y / h) * 0.9) ** 2) / 0.08)
    neb1 = np.clip((n1 - 0.45) * 2.2, 0, 1) ** 1.6 * banda
    neb2 = np.clip((n2 - 0.5) * 2.4, 0, 1) ** 1.8 * banda
    base += neb1[..., None] * np.array([0.55, 0.12, 0.55], np.float32)
    base += neb2[..., None] * np.array([0.10, 0.35, 0.60], np.float32)
    # núcleo brillante
    cx, cy = 0.62 * w, 0.38 * h
    r = np.sqrt(((x - cx) / w) ** 2 + ((y - cy) / h) ** 2)
    base += (np.exp(-r * 9.0) * 0.55)[..., None] * np.array([1.0, 0.75, 0.55], np.float32)
    # estrellas
    img = np.clip(base, 0, 1)
    for n_est, tam, brillo in ((int(w * h / 900), 1, 0.9), (int(w * h / 18000), 2, 1.0), (int(w * h / 160000), 3, 1.0)):
        xs = rng.integers(0, w, n_est)
        ys = rng.integers(0, h, n_est)
        bs = rng.random(n_est) * brillo
        for i in range(n_est):
            x0, y0 = xs[i], ys[i]
            img[max(0, y0 - tam // 2):y0 + (tam + 1) // 2, max(0, x0 - tam // 2):x0 + (tam + 1) // 2] += bs[i]
    return np.clip(img, 0, 1)


def planeta(draw_img, w, h):
    """Un planeta grande en sombra con su borde iluminado, abajo a la izquierda."""
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    R = int(h * 0.55)
    cx, cy = int(-R * 0.25), int(h + R * 0.55)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(4, 6, 12, 255))
    borde = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    db = ImageDraw.Draw(borde)
    db.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(140, 190, 255, 255), width=max(3, h // 120))
    borde = borde.filter(ImageFilter.GaussianBlur(h / 140))
    draw_img.alpha_composite(borde)
    draw_img.alpha_composite(capa)


def nave_pts(cx, cy, s, ang):
    """Silueta genérica de nave: fuselaje esbelto, alas en flecha simples y cola corta (sin rasgos de diseños conocidos)."""
    pts = [(0.0, -1.25), (0.07, -0.75), (0.10, -0.25), (0.82, 0.42), (0.80, 0.52), (0.18, 0.40), (0.12, 0.68),
           (0.0, 0.60), (-0.12, 0.68), (-0.18, 0.40), (-0.80, 0.52), (-0.82, 0.42), (-0.10, -0.25), (-0.07, -0.75)]
    ca, sa = math.cos(ang), math.sin(ang)
    rot = lambda px, py: (cx + s * (px * ca - py * sa), cy + s * (px * sa + py * ca))
    return [rot(px, py) for px, py in pts], [rot(px, py) for px, py in ((0.07, 0.66), (-0.07, 0.66))], (-sa, ca)


def naves(img, w, h, formacion, escala, luz):
    W, H = img.size
    sombras = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sombras)
    borde = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dbo = ImageDraw.Draw(borde)
    estelas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    de = ImageDraw.Draw(estelas)
    brillos = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(brillos)
    ang = math.radians(-38)
    for (fx, fy, fs) in formacion:
        s = fs * escala
        poly, motores, atras = nave_pts(fx * w, fy * h, s, ang)
        # borde iluminado: la silueta desplazada hacia la luz, en tono cálido
        dx, dy = luz[0] * s * 0.05, luz[1] * s * 0.05
        dbo.polygon([(x + dx, y + dy) for x, y in poly], fill=(255, 190, 140, 150))
        ds.polygon(poly, fill=(3, 4, 9, 255))
        for mx, my in motores:
            largo = s * 2.2
            for k in range(24):   # estela: puntos cada vez más tenues hacia atrás
                t = k / 24
                r = s * 0.06 * (1 - 0.7 * t)
                px, py = mx + atras[0] * largo * t, my + atras[1] * largo * t
                a = int(150 * (1 - t) ** 1.5)
                de.ellipse([px - r, py - r, px + r, py + r], fill=(110, 190, 255, a))
            r = s * 0.07
            db.ellipse([mx - r, my - r, mx + r, my + r], fill=(190, 235, 255, 255))
    img.alpha_composite(estelas.filter(ImageFilter.GaussianBlur(max(1, escala * 0.05))))
    img.alpha_composite(borde.filter(ImageFilter.GaussianBlur(max(1, escala * 0.02))))
    img.alpha_composite(sombras)
    img.alpha_composite(brillos.filter(ImageFilter.GaussianBlur(max(1, escala * 0.03))))
    img.alpha_composite(brillos)


def fondo(w, h):
    rng = np.random.default_rng(SEMILLA)
    g = galaxia(w, h, rng)
    img = Image.fromarray((g * 255).astype(np.uint8)).convert("RGBA")
    planeta(img, w, h)
    # cuatro naves en formación, de derecha-arriba hacia el centro
    formacion = [(0.66, 0.34, 1.00), (0.76, 0.46, 0.78), (0.55, 0.47, 0.78), (0.66, 0.60, 0.60)]
    naves(img, w, h, formacion, h * 0.085, (-0.4, -0.9))
    return img.convert("RGB")


def icono(n=512):
    rng = np.random.default_rng(SEMILLA + 1)
    g = galaxia(n, n, rng)
    img = Image.fromarray((g * 255).astype(np.uint8)).convert("RGBA")
    planeta(img, n, n)
    formacion = [(0.47, 0.36, 1.00), (0.68, 0.53, 0.78), (0.27, 0.54, 0.78), (0.47, 0.71, 0.60)]
    naves(img, n, n, formacion, n * 0.15, (-0.4, -0.9))
    return img.convert("RGB")


def main():
    sal = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(sal, exist_ok=True)
    f = fondo(3840, 2160)
    f.save(os.path.join(sal, "fondo_3840x2160.png"), optimize=True)
    f.resize((1920, 1080), Image.LANCZOS).save(os.path.join(sal, "fondo_1920x1080.png"), optimize=True)
    icono(512).save(os.path.join(sal, "icono_512.png"), optimize=True)
    print("arte generado en", sal)


if __name__ == "__main__":
    main()
