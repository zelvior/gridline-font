#!/usr/bin/env python3
"""Regenerate the traced alphabet and digits from the supplied raster specimen.

Run from the repo root after installing requirements-trace.txt. Contours are
simplified at sub-pixel tolerance and remain editable in sources/glyphs.json.
The specimen has only about 32 pixels of cap height, so the result is a starting
point for review, not a substitute for original vector artwork.
"""
import json
from pathlib import Path
import unicodedata

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources" / "glyphs.json"
IMAGE = ROOT / "docs" / "specimen-reference.png"
UPPER_RANGES = [(70,109),(132,164),(192,225),(250,281),(309,339),
                (367,396),(427,460),(489,520),(547,552),(578,608),
                (637,668),(693,721),(744,780),(802,834),(856,886),
                (908,938),(958,990),(1010,1039),(1061,1090),(1110,1140),
                (1161,1190),(1212,1244),(1264,1307),(1326,1358),
                (1380,1410),(1431,1461)]
LOWER_RANGES = [(74,101),(134,161),(194,219),(249,277),(305,330),
                (364,386),(408,434),(464,490),(521,526),(553,573),
                (606,632),(664,671),(702,737),(766,792),(820,846),
                (874,901),(929,954),(985,1008),(1037,1062),(1092,1115),
                (1146,1172),(1202,1227),(1257,1298),(1324,1352),
                (1380,1407),(1434,1460)]
DIGIT_RANGES = [(70,103),(130,143),(171,203),(230,262),(287,320),
                (344,375),(399,431),(454,485),(508,540),(564,596)]


def trace(image, left, right, top, bottom, baseline):
    # The ranges were read from the actual specimen; a two-pixel margin captures
    # faint antialiased extrema without including an adjacent character.
    x0 = left - 2
    region = image[top:bottom, x0:right + 3]
    mask = np.where(np.min(region, axis=2) >= 180, 255, 0).astype(np.uint8)
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        raise ValueError(f"No outline found near x={left}")
    points = []
    all_x = np.flatnonzero(mask.any(axis=0))
    # Coordinates remain in the builder's pre-horizontal-expansion units.
    min_x, max_x = int(all_x[0]), int(all_x[-1])
    shift = (560 - (max_x - min_x) * 20 / 1.3) / 2
    for contour in contours:
        if abs(cv2.contourArea(contour)) < 2:
            continue
        vertices = cv2.approxPolyDP(contour, 0.35, True).reshape(-1, 2)
        if len(vertices) < 3:
            continue
        points.append([[round(shift + (int(x) - min_x) * 20 / 1.3),
                        (baseline - (top + int(y))) * 20] for x, y in vertices])
    if not points:
        raise ValueError(f"No usable contours near x={left}")
    return points


def main():
    image = cv2.imread(str(IMAGE), cv2.IMREAD_COLOR)
    if image is None or image.shape[:2] != (1024, 1536):
        raise ValueError("Expected the original 1536 by 1024 reference image")
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    glyphs = data["glyphs"]
    original = dict(glyphs)
    for char, (left, right) in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", UPPER_RANGES):
        glyphs[char] = {"contours": trace(image, left, right, 220, 272, 262)}
    for char, (left, right) in zip("abcdefghijklmnopqrstuvwxyz", LOWER_RANGES):
        # The reference already contains the lowercase slant.
        glyphs[char] = {"contours": trace(image, left, right, 335, 393, 377),
                        "already_slanted": True}
    for char, (left, right) in zip("0123456789", DIGIT_RANGES):
        glyphs[char] = {"contours": trace(image, left, right, 475, 523, 517)}
    # Keep the existing editable accents while replacing their alphabetic bases.
    for char, shape in original.items():
        parts = unicodedata.normalize("NFD", char)
        if len(parts) != 2 or parts[0] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
            continue
        base = original[parts[0]]
        if isinstance(shape, dict):
            accent_strokes = shape.get("strokes", [])
        elif isinstance(base, list):
            # Accented lowercase i uses a dotless base in the original source.
            base_count = len(base) - (parts[0] == "i")
            accent_strokes = shape[base_count:]
        else:
            raise ValueError(f"Cannot isolate accents for {char}")
        contours = glyphs[parts[0]]["contours"]
        # Drop the traced dot for accented lowercase i, preserving only its stem.
        if parts[0] == "i":
            contours = [c for c in contours if min(point[1] for point in c) < 500]
        glyphs[char] = {"contours": contours, "strokes": accent_strokes}
        if parts[0].islower():
            glyphs[char]["already_slanted"] = True
    # Slashed O is not a canonical Unicode decomposition.
    original_o = original["O"]
    slashed = original["Ø"]
    slash = slashed.get("strokes", []) if isinstance(slashed, dict) else slashed[len(original_o):]
    glyphs["Ø"] = {"contours": glyphs["O"]["contours"], "strokes": slash}
    original_o, slashed = original["o"], original["ø"]
    slash = slashed.get("strokes", []) if isinstance(slashed, dict) else slashed[len(original_o):]
    glyphs["ø"] = {"contours": glyphs["o"]["contours"], "strokes": slash,
                   "already_slanted": True}
    with SOURCE.open("w", encoding="utf-8") as file:
        file.write('{\n  "unitsPerEm": %d,\n  "strokeWidth": %d,\n  "advanceWidth": %d,\n  "glyphs": {\n' %
                   (data["unitsPerEm"], data["strokeWidth"], data["advanceWidth"]))
        for i, (char, shape) in enumerate(glyphs.items()):
            comma = "," if i + 1 < len(glyphs) else ""
            file.write('    ' + json.dumps(char, ensure_ascii=False) + ': ' +
                       json.dumps(shape, ensure_ascii=False) + comma + '\n')
        file.write('  }\n}\n')


if __name__ == "__main__":
    main()
