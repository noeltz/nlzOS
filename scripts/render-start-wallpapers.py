#!/usr/bin/env python3
"""Offline asset-authoring tool (Pillow with WebP support, and Noto Sans)."""

import argparse
import math
from pathlib import Path
import random

from PIL import Image, ImageChops, ImageDraw, ImageFont


WIDTH, HEIGHT = 3840, 2160


def landscape(colors):
    # Render a broad off-center glow, then layer clean, tapered ridges over it.
    dark, glow, accent = colors
    field = Image.new("RGB", (480, 270))
    rng = random.Random(9206)
    field.putdata([
        tuple(max(0, min(255, round(a + (b - a) * light + grain)))
              for a, b in zip(dark, glow))
        for y in range(270) for x in range(480)
        for light in [math.exp(-((x - 295) / 187) ** 2 - ((y - 91) / 132) ** 2)]
        for grain in [rng.uniform(-1, 1)]
    ])
    field = field.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)
    for index in range(6):
        ridge = [(x, round(1140 + index * 149 - 400 * math.sin(x / 1200 + index * .11)
                           + 120 * math.sin(x / 490 + index * .24)))
                 for x in range(0, WIDTH + 1, 8)]
        layer = Image.new("RGB", field.size, dark)
        brush = ImageDraw.Draw(layer)
        brush.polygon(ridge + [(WIDTH, HEIGHT), (0, HEIGHT)], fill=(12, 17, 22))
        brush.line(ridge, fill=accent, width=2 if index < 2 else 1)
        mask = Image.new("L", field.size)
        ImageDraw.Draw(mask).polygon(ridge + [(WIDTH, HEIGHT), (0, HEIGHT)], fill=100 - 8 * index)
        field = Image.composite(layer, field, mask)
    return field


def signed(image, font, ink, embossed=False):
    result = image.copy()
    mask = Image.new("L", result.size)
    draw = ImageDraw.Draw(mask)
    draw.text((WIDTH - 280, HEIGHT - 220), "nlzOS", font=font, anchor="rb", fill=255)
    if embossed:
        edge = ImageChops.subtract(ImageChops.offset(mask, 0, 2), mask)
        result.paste(ink, mask=edge)
        ink = (22, 39, 43)
    result.paste(ink, mask=mask)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", required=True, type=Path, help="Noto Sans font file")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(str(args.font), 76)
    teal = landscape(((12, 18, 22), (27, 68, 71), (92, 175, 164)))
    violet = landscape(((17, 15, 29), (65, 43, 102), (161, 130, 219)))
    variants = {
        "start-dark": signed(teal, font, (102, 156, 149)),
        "preview-embossed": signed(teal, font, (110, 150, 145), embossed=True),
        "palette-test-violet": signed(violet, font, (162, 140, 191)),
    }
    for name, image in variants.items():
        image.save(args.output / f"{name}.webp", quality=94, method=6)


if __name__ == "__main__":
    main()