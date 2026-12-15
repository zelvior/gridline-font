#!/usr/bin/env python3
"""Build GridLine's initial geometric outlines into TrueType and CFF OpenType."""
import argparse
import json
import os
from pathlib import Path
import re
import unicodedata

import pathops
from fontTools.agl import UV2AGL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import newTable
from fontTools.ttLib.tables.ttProgram import Program

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources" / "glyphs.json"
HORIZONTAL_SCALE = 1.3
SMALLCAP_X_SCALE = 0.86
SMALLCAP_Y_SCALE = 0.75
# Numeral specimen traces are 760 units tall; most capital letters are 620.
# Uniformly scale the traces to cap height without changing their proportions.
FIGURE_SCALE = 620 / 760


def outline(shape, width, clockwise):
    """Union stroked paths, filled polygons, and closed vector contours."""
    paths = []
    strokes = shape.get("strokes", []) if isinstance(shape, dict) else shape
    polygons = shape.get("polygons", []) if isinstance(shape, dict) else []
    contours = shape.get("contours", []) if isinstance(shape, dict) else []
    if contours:
        # All contours belong to one path so opposite-winding counters remain holes.
        path = pathops.Path()
        for points in contours:
            path.moveTo(*points[0])
            for point in points[1:]:
                path.lineTo(*point)
            path.close()
        paths.append(path)
    for points in strokes:
        path = pathops.Path()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        path.stroke(width, pathops.LineCap.BUTT_CAP, pathops.LineJoin.MITER_JOIN, 4)
        paths.append(path)
    for points in polygons:
        path = pathops.Path()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        path.close()
        paths.append(path)
    result = pathops.Path()
    if paths:
        pathops.union(paths, result.getPen(), clockwise=clockwise)
    return result


def clean_outline(path, transform):
    """Round once and remove redundant zero-length lines before either export."""
    recording = RecordingPen()
    path.draw(TransformPen(RoundingPen(recording), transform))
    cleaned = RecordingPen()
    contour = []
    start = last = None
    for operation, points in recording.value:
        if operation == "moveTo":
            contour = [(operation, points)]
            start = last = points[0]
        elif operation == "lineTo":
            if points[0] != last:
                contour.append((operation, points))
                last = points[0]
        elif operation == "closePath":
            if len(contour) > 1 and contour[-1][0] == "lineTo" and last == start:
                contour.pop()
            if len(contour) < 3 and all(op in ("moveTo", "lineTo") for op, _ in contour):
                raise ValueError("Rounding produced a degenerate contour")
            cleaned.value.extend(contour)
            cleaned.closePath()
        else:
            # Preserve curve segments if the source gains curves in the future.
            contour.append((operation, points))
            if points:
                last = points[-1]
    return cleaned


def add_layout_features(font, glyph_names, bounds_by_name, advances, smallcaps, tabular, dotless, mark_anchor_x):
    """Add a small, reviewable kern set and attachment for supported accents."""
    above_marks = "\u0300\u0301\u0302\u0303\u0304\u0308\u030a\u030c"
    below_marks = "\u0327"
    lines = []
    for marks, group in ((above_marks, "TOP"), (below_marks, "BOTTOM")):
        for char in marks:
            if char in glyph_names:
                # Marks default over the previous glyph in basic renderers; GPOS
                # moves that anchor to the correct position in shaping engines.
                anchor_y = 0 if group == "BOTTOM" else 750
                lines.append(f"markClass {glyph_names[char]} <anchor {mark_anchor_x} {anchor_y}> @{group};")
    # Substitution preserves the drawn design for supported precomposed letters.
    substitutions = []
    for char, target in glyph_names.items():
        decomposed = unicodedata.normalize("NFD", char)
        if len(decomposed) == 2 and all(c in glyph_names for c in decomposed):
            base, accent = (glyph_names[c] for c in decomposed)
            substitutions.append(f"sub {base} {accent} by {target};")
    if substitutions:
        # Compose known precomposed forms first. For remaining combinations,
        # remove the dot on i/j before attaching an above mark.
        lines.append(f"@ABOVE_DOT = [{' '.join(glyph_names[c] for c in above_marks if c in glyph_names)}];")
        lines.extend(["lookup REMOVE_DOT {", "lookupflag UseMarkFilteringSet @ABOVE_DOT;"])
        for base, name in dotless.items():
            lines.append(f"sub {base}' @ABOVE_DOT by {name};")
        lines.extend(["} REMOVE_DOT;", "feature ccmp {", *substitutions,
                      "lookup REMOVE_DOT;", "} ccmp;"])
    lines.append("feature mark {")
    for char, name in glyph_names.items():
        if not unicodedata.category(char).startswith("L"):
            continue
        bounds = bounds_by_name[name]
        if not bounds:
            continue
        # The anchor is just above the glyph. Italic transformation is accounted for.
        top = round(bounds[3] + 60)
        center = advances[name] // 2
        lines.append(f"pos base {name} <anchor {center} {top}> mark @TOP "
                     f"<anchor {center} {round(bounds[1] - 60)}> mark @BOTTOM;")
    for name in dotless.values():
        bounds = bounds_by_name[name]
        top = round(bounds[3] + 60)
        center = advances[name] // 2
        lines.append(f"pos base {name} <anchor {center} {top}> mark @TOP "
                     f"<anchor {center} {round(bounds[1] - 60)}> mark @BOTTOM;")
    for base, name in smallcaps.items():
        bounds = bounds_by_name[name]
        if bounds:
            top = round(bounds[3] + 60)
            center = advances[name] // 2
            lines.append(f"pos base {name} <anchor {center} {top}> mark @TOP "
                         f"<anchor {center} {round(bounds[1] - 60)}> mark @BOTTOM;")
    lines.append("} mark;")
    # Position additional marks above or below the preceding mark using the
    # final transformed mark bounds.
    lines.append("feature mkmk {")
    for char in above_marks:
        if char in glyph_names:
            name = glyph_names[char]
            top = round(bounds_by_name[name][3] + 60)
            lines.append(f"pos mark {name} <anchor {mark_anchor_x} {top}> mark @TOP;")
    for char in below_marks:
        if char in glyph_names:
            name = glyph_names[char]
            bottom = round(bounds_by_name[name][1] - 60)
            lines.append(f"pos mark {name} <anchor {mark_anchor_x} {bottom}> mark @BOTTOM;")
    lines.append("} mkmk;")
    # Small capitals are preliminary scaled designs, not yet optically corrected.
    lines.append("feature smcp {")
    for char, name in glyph_names.items():
        upper = char.upper()
        if char.islower() and len(upper) == 1 and upper in glyph_names:
            base = glyph_names[upper]
            if base in smallcaps:
                lines.append(f"sub {name} by {smallcaps[base]};")
    for char in "ij":
        base = glyph_names[char]
        capital = glyph_names[char.upper()]
        if capital in smallcaps:
            lines.append(f"sub {dotless[base]} by {smallcaps[capital]};")
    lines.append("} smcp;")
    lines.append("feature c2sc {")
    for base, name in smallcaps.items():
        lines.append(f"sub {base} by {name};")
    lines.append("} c2sc;")
    # Proportional figures remain the default; tnum opts in to aligned columns.
    lines.append("feature tnum {")
    for base, name in tabular.items():
        lines.append(f"sub {base} by {name};")
    lines.append("} tnum;")
    # Manual pairs are intentionally conservative until a full spacing review.
    kern_pairs = {
        "AV": -90, "AW": -75, "AY": -90, "VA": -90, "WA": -75, "YA": -90,
        "AT": -60, "TA": -60, "To": -75, "Ta": -60, "Te": -75, "Tr": -45,
        "Vo": -55, "Va": -45, "Ve": -55, "Wo": -40, "Wa": -35,
        "Yo": -70, "Ya": -60, "Ye": -70, "LT": -55, "LV": -60, "LW": -50,
        "LY": -75, "FA": -45, "PA": -55,
        "AO": -25, "AC": -25, "AG": -25, "AU": -20,
        "OT": -35, "OV": -40, "OW": -30, "OY": -45,
        "CT": -25, "CV": -30, "CY": -35, "GA": -20, "GT": -25,
        "RT": -25, "RV": -30, "RW": -25, "RY": -40,
        "LP": -20, "Ty": -35, "Tw": -30,
        "Tu": -50, "Ts": -55, "Tc": -75, "Td": -60, "Tg": -60,
        "Ti": -25, "Vu": -35, "Vy": -25, "Vs": -35, "Vc": -55,
        "Wu": -25, "Ws": -25, "Wc": -40, "Yu": -45, "Ys": -50,
        "Yc": -70, "Yp": -40, "Fa": -40, "Fe": -45, "Fo": -45,
        "Pa": -35, "Pe": -40, "Po": -40,
        "A'": -45, 'A"': -45, "A’": -45,
        "F.": -70, "F,": -70, "P.": -90, "P,": -90,
        "T.": -65, "T,": -65, "V.": -80, "V,": -80,
        "W.": -65, "W,": -65, "Y.": -90, "Y,": -90,
    }
    # Include precomposed accented forms in the same classes as their base.
    # A pair such as ÁV should space like AV in both NFC and NFD input.
    bases = set("".join(kern_pairs))
    kern_classes = {base: [] for base in bases}
    for char, name in glyph_names.items():
        decomposed = unicodedata.normalize("NFD", char)
        # Slashed O/o are independent Unicode letters, not NFD compositions,
        # but their base outlines share O/o's kerning classes.
        base = {"Ø": "O", "ø": "o"}.get(char, decomposed[0])
        if base in kern_classes and (
                len(decomposed) == 1 or
                all(unicodedata.category(mark).startswith("M") for mark in decomposed[1:])):
            kern_classes[base].append(name)
    for base in sorted(kern_classes):
        lines.append(f"@K_{ord(base):04X} = [{' '.join(kern_classes[base])}];")
    lines.append("feature kern {")
    for pair, value in kern_pairs.items():
        lines.append(f"pos @K_{ord(pair[0]):04X} @K_{ord(pair[1]):04X} {round(value * HORIZONTAL_SCALE)};")
    lines.append("} kern;")
    addOpenTypeFeaturesFromString(font.font, "\n".join(lines))


def add_static_stat(font, width=100, italic=False):
    """Describe static width/weight/style, including RIBBI style linking."""
    width_names = {75: "Condensed", 100: "Normal", 125: "Expanded"}
    ital_value = ({"value": 1, "name": "Italic"} if italic else
                  {"value": 0, "name": "Roman", "flags": 2, "linkedValue": 1})
    buildStatTable(font, [
        {"tag": "wght", "name": "Weight", "values": [{"value": 400, "name": "Regular", "flags": 2}]},
        {"tag": "wdth", "name": "Width", "values": [{"value": width, "name": width_names[width],
                                                         "flags": 2 if width == 100 else 0}]},
        {"tag": "ital", "name": "Italic", "values": [ital_value]},
    ])


def build(data, output, version, is_ttf):
    chars = data["glyphs"]
    glyph_names = {c: UV2AGL.get(ord(c), f"uni{ord(c):04X}") for c in chars}
    if len(set(glyph_names.values())) != len(glyph_names):
        raise ValueError("Source contains duplicate glyph names")
    name_to_char = {name: char for char, name in glyph_names.items()}
    smallcaps = {name: f"{name}.sc" for char, name in glyph_names.items()
                 if char.isupper() and len(char.lower()) == 1 and char.lower() in glyph_names}
    smallcap_bases = {name: base for base, name in smallcaps.items()}
    tabular = {glyph_names[c]: f"{glyph_names[c]}.tf" for c in "0123456789"}
    dotless = {glyph_names[c]: f"{glyph_names[c]}.dotless" for c in "ij"}
    glyph_order = ([".notdef", "space"] + list(glyph_names.values()) +
                   list(smallcaps.values()) + list(tabular.values()) + list(dotless.values()))
    advances = {name: data["advanceWidth"] for name in glyph_order}
    advances["space"] = round(data["advanceWidth"] / 2)
    for char, name in glyph_names.items():
        shape = chars[char]
        if isinstance(shape, dict) and "advance" in shape:
            advances[name] = shape["advance"]
    for char, name in glyph_names.items():
        if unicodedata.category(char).startswith("M"):
            advances[name] = 0
    for base, name in smallcaps.items():
        advances[name] = round(advances[base] * SMALLCAP_X_SCALE)
    outlines = {".notdef": [[[100, 0], [100, 700], [460, 700], [460, 0], [100, 0]],
                            [[100, 0], [460, 700]], [[100, 700], [460, 0]]],
                "space": []}
    outlines.update({glyph_names[c]: strokes for c, strokes in chars.items()})
    paths = {name: outline(strokes, data["strokeWidth"], clockwise=is_ttf)
             for name, strokes in outlines.items()}
    paths.update({name: paths[base] for base, name in smallcaps.items()})
    font = FontBuilder(data["unitsPerEm"], isTTF=is_ttf)
    font.setupGlyphOrder(glyph_order)
    font.setupCharacterMap({32: "space", 0x00A0: "space", **{ord(c): n for c, n in glyph_names.items()}})
    # Start from the specimen coordinates, then normalize each ink box to a
    # modest sidebearing rather than giving every glyph a 1080-unit cell.
    # Keep marks at their original origin for GPOS attachment.
    drawings = {}
    bounds_by_name = {}

    def bounds_of(drawing):
        pen = BoundsPen(None)
        drawing.replay(pen)
        return pen.bounds

    def translate(drawing, x=0, y=0):
        result = RecordingPen()
        drawing.replay(TransformPen(result, (1, 0, 0, 1, x, y)))
        return result

    for name in glyph_order:
        if name in tabular.values() or name in dotless.values():
            continue  # Created from the finished base figures or letters below.
        char = name_to_char.get(name, "")
        horizontal_padding = (advances[name] - 700 * HORIZONTAL_SCALE) / 2
        if name in smallcap_bases:
            scale_x = HORIZONTAL_SCALE * SMALLCAP_X_SCALE
            transform = (scale_x, 0, 0, SMALLCAP_Y_SCALE,
                         advances[name] / 2 - 280 * scale_x, 0)
        elif char and char in "0123456789":
            transform = (HORIZONTAL_SCALE * FIGURE_SCALE, 0, 0, FIGURE_SCALE,
                         91 + horizontal_padding, 0)
        elif char and unicodedata.category(char).startswith("M"):
            transform = (HORIZONTAL_SCALE, 0, 0, 1, -data["advanceWidth"] / 2,
                         0 if char == "\u0327" else 750)
        elif char.islower() and not (isinstance(chars[char], dict) and
                                     chars[char].get("no_auto_slant")):
            transform = (HORIZONTAL_SCALE, 0, 0.13 * HORIZONTAL_SCALE, 1,
                         32.5 + horizontal_padding, 0)
        else:
            transform = (HORIZONTAL_SCALE, 0, 0, 1, 91 + horizontal_padding, 0)
        drawing = clean_outline(paths[name], transform)
        bounds = bounds_of(drawing)
        if bounds and not (char and unicodedata.category(char).startswith("M")):
            sidebearing = 70
            drawing = translate(drawing, sidebearing - bounds[0])
            advances[name] = round(bounds[2] - bounds[0] + 2 * sidebearing)
        drawings[name] = drawing
        bounds_by_name[name] = bounds_of(drawing)
    advances["space"] = 300

    # Build dotless i/j from their first (stem) contour. They are unencoded
    # layout glyphs, selected contextually before an above combining mark.
    for char in "ij":
        base_name = glyph_names[char]
        shape = chars[char]
        if not (isinstance(shape, dict) and shape.get("no_auto_slant") and
                len(shape.get("contours", [])) == 2):
            raise ValueError(f"Expected separate stem and dot contours for {char}")
        stem = outline({"contours": [shape["contours"][0]]}, data["strokeWidth"], clockwise=is_ttf)
        transform = (HORIZONTAL_SCALE, 0, 0, 1,
                     91 + (data["advanceWidth"] - 700 * HORIZONTAL_SCALE) / 2, 0)
        raw = clean_outline(stem, transform)
        original = clean_outline(paths[base_name], transform)
        name = dotless[base_name]
        drawings[name] = translate(raw, bounds_by_name[base_name][0] - bounds_of(original)[0])
        bounds_by_name[name] = bounds_of(drawings[name])
        advances[name] = advances[base_name]

    # Replace decomposable traced variants with their exact base outline plus
    # the same accent used for decomposed text. This avoids mismatched letter
    # proportions and makes NFC/NFD rendering agree. Remove the dot on i/j
    # before adding above marks, as required for accented dotted letters.
    mark_origin_x = -(data["advanceWidth"] // 2)
    for char, name in glyph_names.items():
        decomposition = unicodedata.normalize("NFD", char)
        if len(decomposition) != 2 or any(c not in glyph_names for c in decomposition):
            continue
        base_char, mark_char = decomposition
        if not unicodedata.category(mark_char).startswith("M"):
            continue
        base_name, mark_name = glyph_names[base_char], glyph_names[mark_char]
        base_drawing = drawings[base_name]
        if base_char in "ij" and mark_char != "\u0327":
            base_drawing = drawings[dotless[base_name]]
        base_bounds = bounds_of(base_drawing)
        if not base_bounds:
            continue
        mark_anchor_y = 0 if mark_char == "\u0327" else 750
        base_anchor_y = (base_bounds[1] - 60 if mark_char == "\u0327" else base_bounds[3] + 60)
        mark = translate(drawings[mark_name], advances[base_name] // 2 - mark_origin_x,
                         base_anchor_y - mark_anchor_y)
        drawing = RecordingPen()
        base_drawing.replay(drawing)
        mark.replay(drawing)
        combined_bounds = bounds_of(drawing)
        shift = max(0, 70 - combined_bounds[0])
        drawing = translate(drawing, shift)
        drawings[name] = drawing
        bounds_by_name[name] = bounds_of(drawing)
        advances[name] = round(max(advances[base_name] + shift,
                                   bounds_by_name[name][2] + 70))

    # Derive small caps from the finished uppercase forms, including the new
    # composed accents, rather than the inconsistent original accented traces.
    for base, name in smallcaps.items():
        scaled = RecordingPen()
        drawings[base].replay(TransformPen(scaled, (SMALLCAP_X_SCALE, 0, 0, SMALLCAP_Y_SCALE, 0, 0)))
        # Round through the same pipeline used for other glyph outlines.
        rounded = RecordingPen()
        scaled.replay(RoundingPen(rounded))
        bounds = bounds_of(rounded)
        if bounds:
            drawings[name] = translate(rounded, 70 - bounds[0])
            bounds_by_name[name] = bounds_of(drawings[name])
            advances[name] = round(bounds[2] - bounds[0] + 140)

    # Center each unaltered proportional outline in a shared advance cell.
    # This preserves figure topology and makes variable masters compatible.
    tabular_advance = max(advances[base] for base in tabular)
    for base, name in tabular.items():
        drawings[name] = translate(drawings[base], (tabular_advance - advances[base]) // 2)
        bounds_by_name[name] = bounds_of(drawings[name])
        advances[name] = tabular_advance

    metrics = {}
    glyphs = {}
    for name in glyph_order:
        pen = TTGlyphPen(None) if is_ttf else T2CharStringPen(advances[name], None)
        drawings[name].replay(pen)
        glyphs[name] = pen.glyph() if is_ttf else pen.getCharString()
        bounds = bounds_by_name[name]
        metrics[name] = (advances[name], round(bounds[0]) if bounds else 0)
    if is_ttf:
        font.setupGlyf(glyphs)
    else:
        font.setupCFF("GridLine-Regular", {
            "FullName": "GridLine Regular", "FamilyName": "GridLine", "Weight": "Regular",
            "version": version,
        }, glyphs, {})
    font.setupHorizontalMetrics(metrics)
    font.setupHorizontalHeader(ascent=1050, descent=-550)
    major, minor, patch = map(int, version.split("."))
    # Name ID 5 starts with the same numeric revision as head.fontRevision;
    # preserve the semantic release version after the permitted semicolon.
    version_name = f"Version {major}.{minor:02d}{patch:02d}; release {version}"
    font.setupNameTable({
        "copyright": "Copyright © Zelvior Labs. All rights reserved.",
        "manufacturer": "Zelvior Labs", "designer": "Zelvior",
        # Embed the complete license, so standalone fonts retain the terms even
        # when copied without an archive or when a moving URL changes.
        "licenseDescription": (ROOT / "LICENSE").read_text(encoding="utf-8").strip(),
        "licenseInfoURL": "https://github.com/zelvior/gridline-font/blob/main/LICENSE",
        "familyName": "GridLine", "styleName": "Regular",
        "uniqueFontIdentifier": f"GridLine Regular {version}",
        "fullName": "GridLine Regular", "psName": "GridLine-Regular",
        "version": version_name,
    })
    font.setupOS2(version=4, sTypoAscender=1050, sTypoDescender=-550, sTypoLineGap=0,
                  usWinAscent=1200, usWinDescent=900, sxHeight=493, sCapHeight=620,
                  fsSelection=(1 << 6) | (1 << 7), yStrikeoutSize=50, yStrikeoutPosition=300)
    font.setupPost(underlinePosition=-120, underlineThickness=50)
    # FontTools honors SOURCE_DATE_EPOCH for reproducible created/modified timestamps.
    font.setupMaxp()
    # Fixed 16.16 can encode two decimal digits for each of minor and patch.
    # This preserves semantic-version ordering in the OpenType head table.
    font.font["head"].fontRevision = major + minor / 100 + patch / 10000
    add_layout_features(font, glyph_names, bounds_by_name, advances, smallcaps, tabular, dotless, mark_origin_x)
    add_static_stat(font.font)
    # Use Unicode/Windows name records; legacy Mac encoding records are not
    # needed by modern systems and cannot represent all Unicode family names.
    font.font["name"].names = [n for n in font.font["name"].names if n.platformID != 1]
    if is_ttf:
        # Enable smart dropout control without pretending to add full hinting.
        prep = newTable("prep")
        prep.program = Program()
        prep.program.fromAssembly(["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"])
        font.font["prep"] = prep
    font.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=(ROOT / "VERSION").read_text(encoding="utf-8").strip(),
                        help="numeric release version (major.minor.patch; defaults to VERSION)")
    parser.add_argument("--output", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", args.version):
        parser.error("version must be major.minor.patch, without a v prefix or leading zeroes")
    major, minor, patch = map(int, args.version.split("."))
    if major > 32767 or minor > 99 or patch > 99:
        parser.error("version components must be major <= 32767, minor <= 99, patch <= 99")
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    for extension, is_ttf in (("ttf", True), ("otf", False)):
        output = args.output / f"GridLine-Regular.{extension}"
        build(data, output, args.version, is_ttf)
        print(f"Built {output}")


if __name__ == "__main__":
    main()
