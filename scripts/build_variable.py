#!/usr/bin/env python3
"""Build experimental width/slant variable and static styles from Regular.

These are geometrically transformed width and oblique styles; they are not
independently drawn designs, nor is this a weight-variable font.
"""
import argparse
from copy import deepcopy
import math
import os
from pathlib import Path
import tempfile

from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, InstanceDescriptor, SourceDescriptor
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.roundTools import otRound
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from fontTools.varLib import build as build_variable

from build_font import add_static_stat

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = ((75, "Condensed", 3), (100, "Regular", 5), (125, "Expanded", 7))
SLANTS = ((0, ""), (-12, "Italic"))


def transform_gpos(font, scale, shear):
    """Apply the same affine transform to positioning values and anchors."""
    seen = set()

    def walk(obj):
        if obj is None or isinstance(obj, (str, bytes, int, float, bool)):
            return
        if id(obj) in seen:
            return
        seen.add(id(obj))
        if isinstance(obj, (list, tuple)):
            for item in obj:
                walk(item)
        elif isinstance(obj, dict):
            for item in obj.values():
                walk(item)
        elif hasattr(obj, "__dict__"):
            for x_key, y_key in (("XCoordinate", "YCoordinate"),
                                 ("XPlacement", "YPlacement"), ("XAdvance", "YAdvance")):
                x = getattr(obj, x_key, None)
                y = getattr(obj, y_key, 0) or 0
                if isinstance(x, (int, float)):
                    setattr(obj, x_key, otRound(x * scale + y * shear))
            for item in vars(obj).values():
                walk(item)
    walk(font["GPOS"].table)


def set_style_names(font, width_name, slant):
    italic = bool(slant)
    family = "GridLine" if width_name == "Regular" else f"GridLine {width_name}"
    subfamily = "Italic" if italic else "Regular"
    full = family + (" Italic" if italic else "")
    ps = "GridLine-" + ("" if width_name == "Regular" else width_name) + ("Italic" if italic else "")
    if ps == "GridLine-":
        ps += "Regular"
    typographic_subfamily = ("" if width_name == "Regular" else width_name + " ") + subfamily
    version = font["name"].getDebugName(5)
    if not version:
        raise ValueError("Source font must contain a version name")
    names = {1: family, 2: subfamily, 3: f"{full} {version}", 4: full, 6: ps,
             16: "GridLine", 17: typographic_subfamily}
    table = font["name"]
    for name_id, value in names.items():
        table.setName(value, name_id, 3, 1, 0x409)
    font["post"].italicAngle = slant
    font["OS/2"].fsSelection &= ~((1 << 0) | (1 << 5) | (1 << 6))
    font["OS/2"].fsSelection |= (1 << 0) if italic else (1 << 6)
    font["head"].macStyle = (font["head"].macStyle & ~3) | (2 if italic else 0)
    add_static_stat(font, {"Condensed": 75, "Regular": 100, "Expanded": 125}[width_name], italic)
    font["name"].names = [n for n in font["name"].names if n.platformID != 1]
    return ps, full, family, subfamily


def make_master(source, width, slant, destination):
    font = TTFont(source, recalcTimestamp=False)
    # varLib must generate a variable STAT from the designspace, not reuse
    # the default static face's incompatible STAT.
    if "STAT" in font:
        del font["STAT"]
    scale = width / 100
    shear = math.tan(math.radians(-slant))
    for name in font.getGlyphOrder():
        glyph = font["glyf"][name]
        if glyph.isComposite():
            raise ValueError(f"Composite glyphs require an explicit transform: {name}")
        if glyph.numberOfContours > 0:
            glyph.coordinates[:] = [(otRound(x * scale + y * shear), y) for x, y in glyph.coordinates]
            glyph.recalcBounds(font["glyf"])
        advance, lsb = font["hmtx"][name]
        font["hmtx"][name] = (otRound(advance * scale),
                              glyph.xMin if glyph.numberOfContours > 0 else otRound(lsb * scale))
    transform_gpos(font, scale, shear)
    font["OS/2"].usWidthClass = dict((value, cls) for value, _, cls in WIDTHS)[width]
    font["post"].italicAngle = slant
    # Keep a constant rise for compatible MVAR interpolation.
    font["hhea"].caretSlopeRise = font["head"].unitsPerEm
    font["hhea"].caretSlopeRun = otRound(shear * font["head"].unitsPerEm)
    font["OS/2"].recalcAvgCharWidth(font)
    font.save(destination)


def to_otf(source, destination, width_name, slant):
    """Convert static straight-line TrueType outlines to CFF OpenType."""
    source_font = TTFont(source, recalcTimestamp=False)
    ps, full, family, _ = set_style_names(source_font, width_name, slant)
    glyph_order = source_font.getGlyphOrder()
    glyph_set = source_font.getGlyphSet()
    charstrings = {}
    for name in glyph_order:
        pen = T2CharStringPen(source_font["hmtx"][name][0], glyph_set)
        glyph_set[name].draw(pen)
        charstrings[name] = pen.getCharString()
    font = FontBuilder(source_font["head"].unitsPerEm, isTTF=False)
    font.setupGlyphOrder(glyph_order)
    font.setupCharacterMap(source_font.getBestCmap())
    font.setupCFF(ps, {"FullName": full, "FamilyName": family, "Weight": "Regular",
                       "version": source_font["name"].getDebugName(5).removeprefix("Version ")},
                  charstrings, {})
    for tag in ("head", "hhea", "hmtx", "OS/2", "name", "GDEF", "GSUB", "GPOS", "STAT"):
        font.font[tag] = deepcopy(source_font[tag])
    font.setupPost(italicAngle=slant, underlinePosition=source_font["post"].underlinePosition,
                   underlineThickness=source_font["post"].underlineThickness)
    font.setupMaxp()
    font.save(destination)


def build(source, output):
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    output.mkdir(parents=True, exist_ok=True)
    doc = DesignSpaceDocument()
    for tag, name, minimum, default, maximum in (("wdth", "Width", 75, 100, 125),
                                                  ("slnt", "Slant", -12, 0, 0)):
        axis = AxisDescriptor()
        axis.tag, axis.name = tag, name
        axis.minimum, axis.default, axis.maximum = minimum, default, maximum
        doc.addAxis(axis)
    with tempfile.TemporaryDirectory() as temp:
        for width, width_name, _ in WIDTHS:
            for slant, suffix in SLANTS:
                path = Path(temp) / f"{width}-{slant}.ttf"
                make_master(source, width, slant, path)
                master = SourceDescriptor()
                master.path, master.name = str(path), f"width{width}-slant{slant}"
                master.familyName, master.styleName = "GridLine", "Regular"
                master.location = {"Width": width, "Slant": slant}
                default = width == 100 and slant == 0
                master.copyInfo = master.copyLib = master.copyFeatures = default
                doc.addSource(master)
                if not default:
                    filename = ("" if width_name == "Regular" else width_name) + suffix
                    ttf = TTFont(path, recalcTimestamp=False)
                    set_style_names(ttf, width_name, slant)
                    ttf.save(output / f"GridLine-{filename}.ttf")
                    to_otf(output / f"GridLine-{filename}.ttf", output / f"GridLine-{filename}.otf",
                           width_name, slant)
        for width, width_name, _ in WIDTHS:
            for slant, suffix in SLANTS:
                instance = InstanceDescriptor()
                instance.familyName = "GridLine Variable"
                instance.styleName = ("" if width_name == "Regular" else width_name + " ") + (suffix or "Regular")
                instance.name = instance.styleName
                instance.location = {"Width": width, "Slant": slant}
                doc.addInstance(instance)
        variable, _, _ = build_variable(doc)
        # Avoid installation collisions with the regular static family.
        names = {1: "GridLine Variable", 3: f"GridLine Variable {variable['name'].getDebugName(5)}",
                 4: "GridLine Variable", 6: "GridLine-Variable", 16: "GridLine Variable"}
        for name_id, value in names.items():
            variable["name"].setName(value, name_id, 3, 1, 0x409)
        variable["name"].names = [n for n in variable["name"].names if n.platformID != 1]
        variable.save(output / "GridLine-Variable.ttf")
    print(f"Built width/slant variable font and five additional static pairs in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "build/GridLine-Regular.ttf")
    parser.add_argument("--output", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    build(args.source, args.output)


if __name__ == "__main__":
    main()
