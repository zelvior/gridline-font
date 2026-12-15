#!/usr/bin/env python3
"""Regenerate traced letter, numeral, punctuation, and symbol outlines.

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
REFINEMENTS = ROOT / "sources" / "refinements.json"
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
SPECIAL_UPPER = "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØŒÙÚÛÜÝŸŠŽ"
SPECIAL_UPPER_RANGES = [(66,89),(112,136),(160,183),(209,232),(257,280),
    (304,328),(349,383),(411,431),(460,477),(505,523),(550,568),(595,612),
    (636,640),(664,669),(691,699),(720,729),(755,778),(806,829),(856,879),
    (906,928),(956,978),(1004,1026),(1050,1071),(1093,1120),(1142,1163),
    (1185,1206),(1229,1250),(1273,1294),(1318,1339),(1363,1383),
    (1409,1428),(1453,1470)]
SPECIAL_LOWER = "àáâãäåæçèéêëìíîïñòóôõöøœùúûüýÿšžβ"
SPECIAL_LOWER_RANGES = [(68,86),(111,129),(155,173),(198,216),(240,258),
    (283,301),(326,357),(383,399),(426,443),(469,486),(513,530),(556,573),
    (599,604),(631,636),(661,669),(691,701),(725,742),(768,786),(811,830),
    (855,873),(900,918),(945,963),(990,1008),(1034,1065),(1092,1110),
    (1138,1155),(1182,1200),(1227,1244),(1271,1290),(1317,1335),
    (1364,1381),(1408,1424),(1452,1470)]
TECH_SYMBOLS = "∞∫∑√Π∂ΔΩμπ≈≤≥±∓∝∅∇△⊕⊗⊙◇◆♥♠♣♦"
TECH_RANGES = [(67,103),(122,138),(158,179),(202,224),(243,271),(293,311),
    (332,357),(378,397),(416,435),(455,471),(489,502),(520,534),(552,565),
    (583,599),(618,634),(652,671),(688,710),(725,745),(755,775),(791,815),
    (831,854),(870,895),(911,928),(946,963),(980,1002),(1019,1039),
    (1055,1075),(1092,1105)]
PUNCT_TOP = [
    (".",(685,689)), (",",(716,720)), (":",(745,748)), (";",(774,778)),
    ("…",(798,815)), ("!",(835,838)), ("?",(860,876)), ("¡",(900,903)),
    ("¿",(927,942)), ("·",(966,972)), ("•",(997,1006)), ("*",(1033,1045)),
    ("#",(1071,1092)), ("/",(1115,1128)), ("\\",(1150,1162)),
    ("-",(1184,1194)), ("_",(1212,1225)), ("—",(1243,1281)),
    ("(",(1302,1308)), (")",(1329,1336)), ("[",(1355,1363)),
    ("]",(1384,1391)), ("{",(1411,1420)), ("}",(1465,1475)),
]
PUNCT_BOTTOM = [
    ("<",(685,698)), (">",(717,730)), ("«",(750,761)), ("»",(777,788)),
    ("“",(806,815)), ("”",(834,843)), ("’",(866,869)), ("„",(894,902)),
    ("`",(955,958)), ("^",(984,994)), ("%",(1016,1038)), ("‰",(1057,1088)),
    ("$",(1110,1127)), ("¢",(1149,1164)), ("€",(1186,1206)), ("£",(1227,1243)),
    ("¥",(1265,1282)), ("+",(1303,1313)), ("×",(1353,1363)), ("÷",(1377,1389)),
    ("=",(1403,1414)), ("≠",(1457,1470)),
]
DIGIT_RANGES = [(70,103),(130,143),(171,203),(230,262),(287,320),
                (344,375),(399,431),(454,485),(508,540),(564,596)]


def trace(image, left, right, top, bottom, baseline, scale=20, min_counter_area=2):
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
    shift = (560 - (max_x - min_x) * scale / 1.3) / 2
    for index, contour in enumerate(contours):
        area = abs(cv2.contourArea(contour))
        is_counter = hierarchy[0][index][3] >= 0
        if area < (min_counter_area if is_counter else 2):
            continue
        vertices = cv2.approxPolyDP(contour, 0.9, True).reshape(-1, 2)
        if len(vertices) < 3:
            continue
        points.append([[round(shift + (int(x) - min_x) * scale / 1.3),
                        (baseline - (top + int(y))) * scale] for x, y in vertices])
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
        glyphs[char] = {"contours": trace(image, left, right, 220, 272, 262,
                                          min_counter_area=4)}
    for char, (left, right) in zip("abcdefghijklmnopqrstuvwxyz", LOWER_RANGES):
        # The reference already contains the lowercase slant.
        glyphs[char] = {"contours": trace(image, left, right, 335, 393, 377),
                        "no_auto_slant": True}
    for char, (left, right) in zip("0123456789", DIGIT_RANGES):
        glyphs[char] = {"contours": trace(image, left, right, 475, 523, 517)}
    # Compose any accented variants not directly depicted in the specimen.
    # The directly depicted variants are replaced by their own traces below.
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
            glyphs[char]["no_auto_slant"] = True
    # The diacritics panel uses a smaller rendering and some different letter
    # shapes; normalize cap/x-height while preserving its displayed designs.
    for char, (left, right) in zip(SPECIAL_UPPER, SPECIAL_UPPER_RANGES, strict=True):
        glyphs[char] = {"contours": trace(image, left, right, 615, 665, 655, 25)}
    for char, (left, right) in zip(SPECIAL_LOWER, SPECIAL_LOWER_RANGES, strict=True):
        glyphs[char] = {"contours": trace(image, left, right, 676, 724, 710, 26),
                        "no_auto_slant": True}
    for index, (char, (left, right)) in enumerate(zip(TECH_SYMBOLS, TECH_RANGES, strict=True)):
        if index + 1 < len(TECH_RANGES):
            next_left, next_right = TECH_RANGES[index + 1]
            cell_pixels = ((next_left + next_right) - (left + right)) / 2
        else:
            cell_pixels = right - left + 14
        # The technical panel is more tightly spaced than the alphabet panel.
        advance = round(cell_pixels * 23 / 5) * 5
        glyphs[char] = {"contours": trace(image, left, right, 802, 849, 835, 23),
                        "advance": advance}
        if char.islower():
            glyphs[char]["no_auto_slant"] = True
    # Micro sign and Greek mu have the same displayed form and spacing.
    glyphs["µ"] = {"contours": glyphs["μ"]["contours"],
                   "advance": glyphs["μ"]["advance"], "no_auto_slant": True}
    for entries, top, bottom, baseline, scale in (
            (PUNCT_TOP, 468, 507, 500, 23),
            (PUNCT_BOTTOM, 513, 550, 543, 25)):
        for char, (left, right) in entries:
            width = max(690, round((right - left + 12) * scale / 5) * 5)
            glyphs[char] = {"contours": trace(image, left, right, top, bottom,
                                               baseline, scale), "advance": width}
    # Deliberate, editable vector corrections survive future retracing.
    refinements = json.loads(REFINEMENTS.read_text(encoding="utf-8"))
    for char, refinement in refinements.items():
        previous = glyphs[char]
        glyphs[char] = {**previous, **refinement} if isinstance(previous, dict) else refinement
    # Keep these currency symbols in step with their related capital forms.
    # The editable bars are applied above; final base contours are borrowed only
    # after all refinements, so future S/C edits cannot leave them behind.
    for char, base in (("$", "S"), ("€", "C")):
        glyphs[char] = {**glyphs[char], "contours": glyphs[base]["contours"]}
    # Build R from the final P and Q from the final O, applying each
    # editable leg/tail after the shared outlines have been refined.
    for char, base in (("R", "P"), ("Q", "O")):
        glyphs[char] = {**glyphs[char], "contours": glyphs[base]["contours"]}
    # The h shoulder follows n; its separately editable ascender is unioned at build time.
    glyphs["h"] = {**glyphs["h"], "contours": glyphs["n"]["contours"]}
    # Related lowercase bowls share o's final contour geometry. The stem and
    # descender polygons above remain independent editable refinements.
    for char in "bdpqg":
        glyphs[char] = {**glyphs[char], "contours": glyphs["o"]["contours"]}
    # Slashed O is not canonically decomposable. Build it from the final O/o
    # contours, after refinements and after the diacritics-panel tracing, so
    # related letters keep matching proportions and base shapes on retrace.
    glyphs["Ø"] = {"contours": glyphs["O"]["contours"], **refinements["Ø"]}
    glyphs["ø"] = {"contours": glyphs["o"]["contours"], "no_auto_slant": True,
                   **refinements["ø"]}
    # Greek capital beta is conventionally identical to Latin B.
    # Derive it after refinements so updates to B remain synchronized.
    glyphs["Β"] = dict(glyphs["B"])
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
