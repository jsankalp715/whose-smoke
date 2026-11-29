"""
04_check_colourblind.py  -  Colour-vision-deficiency check of the finished page.

Simulates protanopia, deuteranopia and tritanopia (Machado, Oliveira & Fernandes 2009,
severity 1.0, applied in linear RGB) and greyscale on a screenshot, and prints the
lightness (CIE L*) of every colour the page uses to encode data, so it can be checked that
each ordered scale stays ordered and each pair that must be told apart stays apart.

Usage: python scripts/04_check_colourblind.py screenshot.png out_prefix
"""
import sys
import numpy as np
from PIL import Image

M = {  # Machado et al. 2009, severity 1.0
    "protanopia":   [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia":   [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}
to_lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
to_srgb = lambda c: np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)


def simulate(rgb, kind):
    lin = to_lin(rgb / 255.0)
    out = np.clip(lin @ np.array(M[kind]).T, 0, 1)
    return (np.clip(to_srgb(out), 0, 1) * 255).round().astype(np.uint8)


def lstar(hexes):
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], float) / 255
    y = to_lin(rgb) @ np.array([0.2126, 0.7152, 0.0722])
    return np.where(y > 216 / 24389, 116 * np.cbrt(y) - 16, y * 24389 / 27)


if __name__ == "__main__":
    src, prefix = sys.argv[1], sys.argv[2]
    im = np.array(Image.open(src).convert("RGB")).astype(float)
    for k in M:
        Image.fromarray(simulate(im, k)).save(f"{prefix}_{k}.png")
    Image.open(src).convert("L").save(f"{prefix}_greyscale.png")
    pal = {"PM2.5 BuPu (Good..Severe)": ["#edf8fb", "#bfd3e6", "#9ebcda", "#8c96c6", "#8856a7", "#810f7c"],
           "fire weight grey->orange": ["#b3b0aa", "#c2410c"],
           "bars: India / Pakistan / away": ["#c2410c", "#f2a25c", "#d4d0c8"],
           "seasons (Okabe-Ito)": ["#0072B2", "#56B4E9", "#009E73", "#CC79A7", "#1d1d1f"]}
    for name, hexes in pal.items():
        print(f"{name:32s} L* = {np.round(lstar(hexes), 1).tolist()}")
        for k in M:
            rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], float)
            sim = simulate(rgb, k)
            print(f"   {k:13s} -> " + " ".join("#%02x%02x%02x" % tuple(c) for c in sim))
