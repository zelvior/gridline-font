import hashlib
import json
import os
import shutil
from pathlib import Path
import string
import subprocess
import sys
import tempfile
import unittest
import unicodedata

import uharfbuzz as hb

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_font.py"
SOURCE_DATA = json.loads((ROOT / "sources" / "glyphs.json").read_text(encoding="utf-8"))
SOURCE_CHARS = set(SOURCE_DATA["glyphs"])
SPECIMEN = json.loads((ROOT / "sources" / "specimen-coverage.json").read_text(encoding="utf-8"))
EXPECTED = SOURCE_CHARS | {" ", "\u00a0"}
REQUIRED = set(string.ascii_letters + string.digits + string.punctuation + " ") | set(
    "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØŒÙÚÛÜÝŸŠŽ"
    "àáâãäåæçèéêëìíîïñòóôõöøœùúûüýÿšžß"
    "×÷±≠≈≤≥°€£¥¢←→↑↓↔∞∑√Δπµ…–—“”«»†‡§¶∫Π∂Ωμ∓∝∅∇⊕⊗⊙◇↕©®™•"
    "♥♦◆♠♣‰′″·‖△⌜⌝⌞⌟⌈⌉⌊⌋↖↗↘↙≡≃⋅∘βΒ"
    "\u0300\u0301\u0302\u0303\u0304\u0308\u030a\u030c\u0327"
)


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temp.name)
        subprocess.run([sys.executable, str(SCRIPT), "--output", str(cls.output),
                        "--version", "1.2.3"], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_formats_and_coverage(self):
        self.assertTrue(REQUIRED <= EXPECTED, REQUIRED - EXPECTED)
        for section, characters in SPECIMEN.items():
            with self.subTest(section=section):
                self.assertFalse(set(characters) - EXPECTED, set(characters) - EXPECTED)
        self.assertTrue(all(len(char) == 1 for char in SOURCE_CHARS))
        self.assertNotIn(" ", SOURCE_CHARS)  # Space is created by the builder.
        for ext in ("ttf", "otf"):
            with self.subTest(ext=ext), TTFont(self.output / f"GridLine-Regular.{ext}") as font:
                self.assertEqual(set(map(chr, font.getBestCmap())), EXPECTED)
                self.assertEqual(font["name"].getDebugName(1), "GridLine")
                self.assertEqual(font["name"].getDebugName(5), "Version 1.0203; release 1.2.3")
                self.assertEqual(font["head"].unitsPerEm, 1000)
                self.assertAlmostEqual(font["head"].fontRevision, 1.0203, delta=0.00001)
                self.assertEqual("glyf" in font, ext == "ttf")
                self.assertEqual("CFF " in font, ext == "otf")
                self.assertLessEqual(font["head"].yMax, font["OS/2"].usWinAscent)
                self.assertGreaterEqual(font["head"].yMin, -font["OS/2"].usWinDescent)
                glyph_set = font.getGlyphSet()
                from fontTools.pens.boundsPen import BoundsPen
                for char, name in font.getBestCmap().items():
                    pen = BoundsPen(glyph_set)
                    glyph_set[name].draw(pen)
                    if char in (ord(" "), 0x00A0):
                        self.assertIsNone(pen.bounds)
                        self.assertEqual(font["hmtx"][name][0], 300)
                    else:
                        self.assertIsNotNone(pen.bounds, name)
                        advance, left_side_bearing = font["hmtx"][name]
                        if unicodedata.category(chr(char)).startswith("M"):
                            self.assertEqual(advance, 0, name)
                        else:
                            self.assertGreater(advance, 0, name)
                        self.assertAlmostEqual(left_side_bearing, pen.bounds[0], delta=1)
                        if not unicodedata.category(chr(char)).startswith("M"):
                            self.assertGreaterEqual(pen.bounds[0], 0, name)
                            self.assertLessEqual(pen.bounds[2], advance, name)
                        self.assertGreaterEqual(pen.bounds[1], -font["OS/2"].usWinDescent)
                        self.assertLessEqual(pen.bounds[3], font["OS/2"].usWinAscent)

    def test_reference_outlines_and_counters(self):
        from fontTools.pens.recordingPen import RecordingPen

        for char in string.ascii_letters + string.digits:
            self.assertTrue(SOURCE_DATA["glyphs"][char].get("contours"), char)
        refinements = json.loads((ROOT / "sources" / "refinements.json").read_text(encoding="utf-8"))
        for char, refinement in refinements.items():
            for key, value in refinement.items():
                self.assertEqual(SOURCE_DATA["glyphs"][char][key], value, (char, key))
        self.assertEqual(len(SOURCE_DATA["glyphs"]["C"]["contours"]), 1)
        self.assertEqual(SOURCE_DATA['glyphs']['h']['contours'], SOURCE_DATA['glyphs']['n']['contours'])
        self.assertTrue(SOURCE_DATA['glyphs']['h']['polygons'])  # Independent ascender.
        # V mirrors A's unbarred outer contour at the common cap height.
        a = SOURCE_DATA['glyphs']['A']['contours'][0]
        v = SOURCE_DATA['glyphs']['V']['contours'][0]
        self.assertEqual({(x, 620 - y) for x, y in a}, {tuple(point) for point in v})
        # The other diagonal capitals are horizontally balanced in source space.
        for char in 'MVWXY':
            contour = SOURCE_DATA['glyphs'][char]['contours'][0]
            self.assertEqual({(560 - x, y) for x, y in contour},
                             {tuple(point) for point in contour}, char)
        for base, slashed in (("O", "Ø"), ("o", "ø")):
            self.assertEqual(SOURCE_DATA["glyphs"][base]["contours"],
                             SOURCE_DATA["glyphs"][slashed]["contours"])
            self.assertEqual(len(SOURCE_DATA["glyphs"][slashed]["strokes"]), 1)
        for char in "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØŒÙÚÛÜÝŸŠŽàáâãäåæçèéêëìíîïñòóôõöøœùúûüýÿšžβ":
            self.assertTrue(SOURCE_DATA["glyphs"][char].get("contours"), char)
        for char in "∞∫∑√Π∂ΔΩμπ≈≤≥±∓∝∅∇△⊕⊗⊙◇◆♥♠♣♦":
            self.assertTrue(SOURCE_DATA["glyphs"][char].get("contours") or
                            SOURCE_DATA["glyphs"][char].get("polygons") or
                            SOURCE_DATA["glyphs"][char].get("strokes"), char)
        for char in r".,:;…!?¡¿·•*#/\-_—()[]{}<>«»“”’„`^%‰$¢€£¥+×÷=≠":
            self.assertTrue(SOURCE_DATA["glyphs"][char].get("contours") or
                            SOURCE_DATA["glyphs"][char].get("polygons"), char)
        self.assertEqual(SOURCE_DATA["glyphs"]["Β"], SOURCE_DATA["glyphs"]["B"])
        self.assertEqual(SOURCE_DATA["glyphs"]["µ"]["contours"],
                         SOURCE_DATA["glyphs"]["μ"]["contours"])
        self.assertEqual(SOURCE_DATA["glyphs"]["µ"]["advance"],
                         SOURCE_DATA["glyphs"]["μ"]["advance"])
        self.assertLess(SOURCE_DATA["glyphs"]["π"]["advance"],
                        SOURCE_DATA["advanceWidth"])
        # The reference panel draws accented A differently from its plain A.
        self.assertNotEqual(SOURCE_DATA["glyphs"]["Á"]["contours"],
                            SOURCE_DATA["glyphs"]["A"]["contours"])
        self.assertTrue(SOURCE_DATA["glyphs"]["a"]["no_auto_slant"])
        self.assertTrue(SOURCE_DATA["glyphs"]["á"]["no_auto_slant"])
        self.assertEqual(len(SOURCE_DATA["glyphs"]["i"]["contours"]), 2)
        self.assertEqual(len(SOURCE_DATA["glyphs"]["í"]["contours"]), 2)
        # Traced counters must survive as holes in both outline formats.
        for ext in ("ttf", "otf"):
            with self.subTest(ext=ext), TTFont(self.output / f"GridLine-Regular.{ext}") as font:
                glyph_set = font.getGlyphSet()
                for char in "BDOPQ04689aobdegp":
                    with self.subTest(char=char):
                        pen = RecordingPen()
                        glyph_set[font.getBestCmap()[ord(char)]].draw(pen)
                        contours, current = [], []
                        for op, points in pen.value:
                            if op == "moveTo":
                                current = [points[0]]
                            elif op == "lineTo":
                                current.append(points[0])
                            elif op == "closePath":
                                contours.append(current)
                        areas = [sum(x1*y2 - x2*y1 for (x1, y1), (x2, y2)
                                     in zip(path, path[1:] + path[:1])) for path in contours]
                        self.assertTrue(any(area > 0 for area in areas), areas)
                        self.assertTrue(any(area < 0 for area in areas), areas)

    def test_refined_punctuation_geometry(self):
        from fontTools.pens.boundsPen import BoundsPen

        for ext in ("ttf", "otf"):
            with self.subTest(ext=ext), TTFont(self.output / f"GridLine-Regular.{ext}") as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()

                def bounds(char):
                    pen = BoundsPen(gs)
                    gs[cmap[ord(char)]].draw(pen)
                    return pen.bounds

                for char, vertical in ((".", (0, 90)), (",", (-125, 90)),
                                       (":", (0, 430)), (";", (-125, 430)),
                                       ("!", (0, 620)), ("?", (0, 620)),
                                       ("¡", (-140, 480)), ("¿", (-140, 480)),
                                       ("_", (-130, -60)), ("…", (0, 90))):
                    box = bounds(char)
                    self.assertEqual((box[1], box[3]), vertical, char)
                for left, right in (("(", ")"), ("[", "]"), ("/", "\\")):
                    a, b = bounds(left), bounds(right)
                    self.assertEqual((a[1], a[3]), (b[1], b[3]))
                    self.assertAlmostEqual(a[2] - a[0], b[2] - b[0], delta=1)
                    self.assertAlmostEqual(font['hmtx'][cmap[ord(left)]][0],
                                           font['hmtx'][cmap[ord(right)]][0], delta=1)
                for char in "+−=÷≠±∓×∝":
                    self.assertEqual(font['hmtx'][cmap[ord(char)]][0], 660, char)
                for char in "−–—":
                    self.assertEqual(bounds(char)[1:4:2], (270, 340), char)
                self.assertLess(font['hmtx'][cmap[ord('-')]][0], font['hmtx'][cmap[ord('–')]][0])
                self.assertLess(font['hmtx'][cmap[ord('–')]][0], font['hmtx'][cmap[ord('—')]][0])

    def test_math_relation_geometry_and_circled_counters(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen

        for left, right in (("<", ">"), ("≤", "≥")):
            source = SOURCE_DATA['glyphs']
            self.assertEqual([[[560 - x, y] for x, y in path]
                              for path in source[left]['polygons']], source[right]['polygons'])
        expected = {"<": (105, 505), ">": (105, 505),
                    "≤": (80, 535), "≥": (80, 535),
                    "≈": (155, 460), "≃": (155, 460), "≡": (120, 490),
                    "⊕": (50, 570), "⊗": (50, 570), "⊙": (50, 570)}
        for ext in ("ttf", "otf"):
            with self.subTest(ext=ext), TTFont(self.output / f"GridLine-Regular.{ext}") as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char, vertical in expected.items():
                    name = cmap[ord(char)]
                    pen = BoundsPen(gs)
                    gs[name].draw(pen)
                    self.assertEqual(pen.bounds, (70, vertical[0], 590, vertical[1]), char)
                    self.assertEqual(font['hmtx'][name][0], 660, char)
                # The ring and center must be ink, with an open counter between
                # them; otherwise a circled operator becomes a filled disk.
                for char in '⊕⊗⊙':
                    for point, filled in (((330, 310), True), ((330, 180), False),
                                          ((330, 70), True), ((330, 0), False)):
                        pen = PointInsidePen(gs, point)
                        gs[cmap[ord(char)]].draw(pen)
                        self.assertEqual(pen.getResult(), filled, (char, point))

    def test_triangle_glyphs_match_cap_height_and_preserve_counters(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen

        up = SOURCE_DATA['glyphs']['△']['contours']
        down = SOURCE_DATA['glyphs']['∇']['contours']
        self.assertEqual(down, [[[x, 620 - y] for x, y in reversed(path)] for path in up])
        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
                bounds = {}
                for char in 'AΔ△∇':
                    pen = BoundsPen(glyphs)
                    glyphs[cmap[ord(char)]].draw(pen)
                    bounds[char] = pen.bounds
                self.assertEqual(bounds['A'], bounds['Δ'])
                self.assertEqual(bounds['△'], bounds['∇'])
                self.assertEqual((bounds['Δ'][1], bounds['Δ'][3]), (0, 620))
                self.assertEqual((bounds['△'][1], bounds['△'][3]), (50, 570))
                for char in 'Δ△∇':
                    name = cmap[ord(char)]
                    center = font['hmtx'][name][0] // 2
                    # The center is an open counter, but the crossbar is ink.
                    crossbar_y = 35 if char == 'Δ' else (80 if char == '△' else 540)
                    for point, filled in (((center, 250 if char != '∇' else 370), False),
                                          ((center, crossbar_y), True)):
                        pen = PointInsidePen(glyphs, point)
                        glyphs[name].draw(pen)
                        self.assertEqual(pen.getResult(), filled, (ext, char, point))

    def test_reviewed_latin_letterforms(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen

        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char in 'ACEFGIHNSTUbdhfkilt':
                    pen = BoundsPen(gs)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual((pen.bounds[1], pen.bounds[3]), (0, 620), char)
                for char in 'vwx':
                    pen = BoundsPen(gs)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual((pen.bounds[1], pen.bounds[3]), (0, 500), char)
                # A has no crossbar. G is distinguishable
                # from C and has no diagonal slash across its counter.
                for char, point, ink in (('A', (414, 230), False), ('A', (414, 340), False),
                                         ('A', (250, 230), True), ('A', (579, 230), True),
                                         ('C', (400, 310), False), ('G', (400, 310), True),
                                         ('G', (220, 430), False), ('i', (140, 580), True),
                                         ('i', (140, 520), False)):
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, (ext, char, point))

    def test_b_and_beta_counter_geometry(self):
        from fontTools.pens.pointInsidePen import PointInsidePen
        from fontTools.pens.recordingPen import RecordingPen

        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                outlines = []
                for char in 'BΒ':
                    name = cmap[ord(char)]
                    recorded = RecordingPen()
                    gs[name].draw(recorded)
                    outlines.append(recorded.value)
                    for point, filled in (((250, 460), False), ((250, 180), False),
                                          ((250, 310), True), ((100, 310), True)):
                        pen = PointInsidePen(gs, point)
                        gs[name].draw(pen)
                        self.assertEqual(pen.getResult(), filled, (char, point))
                self.assertEqual(*outlines)
                # The proportional sign must keep a counter, not a filled loop.
                for point, filled in (((220, 305), False), ((150, 305), True)):
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord('∝')]].draw(pen)
                    self.assertEqual(pen.getResult(), filled, ('∝', point))

    def test_currency_and_percentage_symbol_geometry(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen
        from fontTools.pens.recordingPen import RecordingPen

        source = SOURCE_DATA['glyphs']
        self.assertEqual(source['$']['contours'], source['S']['contours'])
        self.assertEqual(source['€']['contours'], source['C']['contours'])
        expected = {'$': (-70, 690, 3), '€': (0, 620, 1), '£': (0, 620, 1),
                    '¥': (0, 620, 1), '¢': (-65, 585, 2), '%': (0, 620, 5),
                    '‰': (0, 620, 7), '#': (0, 620, 2), '§': (-43, 663, 2)}
        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char, (bottom, top, count) in expected.items():
                    name = cmap[ord(char)]
                    pen, record = BoundsPen(gs), RecordingPen()
                    gs[name].draw(pen)
                    gs[name].draw(record)
                    self.assertEqual((pen.bounds[1], pen.bounds[3]), (bottom, top), char)
                    self.assertEqual(sum(op == 'moveTo' for op, _ in record.value), count, char)
                for char, points in {
                    '%': (((167, 485), False), ((492, 135), False), ((167, 600), True)),
                    '‰': (((167, 485), False), ((492, 135), False), ((726, 135), False),
                          ((726, 250), True)),
                    # No checkerboard holes at the intersections of yen bars.
                    '¥': (((350, 190), True), ((350, 290), True),
                          ((150, 190), True), ((150, 290), True))}.items():
                    for point, filled in points:
                        pen = PointInsidePen(gs, point)
                        gs[cmap[ord(char)]].draw(pen)
                        self.assertEqual(pen.getResult(), filled, (char, point))

    def test_related_lowercase_bowls_have_open_counters(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen

        glyphs = SOURCE_DATA['glyphs']
        for char in 'bdpqgø':
            self.assertEqual(glyphs[char]['contours'], glyphs['o']['contours'], char)
        expected_y = {'o': (0, 500), 'b': (0, 620), 'd': (0, 620),
                      'p': (-220, 500), 'q': (-220, 500), 'g': (-220, 500)}
        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char, vertical in expected_y.items():
                    name = cmap[ord(char)]
                    bounds = BoundsPen(gs)
                    gs[name].draw(bounds)
                    self.assertEqual((bounds.bounds[1], bounds.bounds[3]), vertical, char)
                    for point, ink in (((340, 250), False), ((160, 250), True),
                                       ((525, 250), True), ((340, 40), True)):
                        pen = PointInsidePen(gs, point)
                        gs[name].draw(pen)
                        self.assertEqual(pen.getResult(), ink, (char, point))
                for point, ink in (((420, 150), False), ((220, 350), False), ((340, 250), True)):
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord('ø')]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, ('ø', point))

    def test_related_capital_bowls_and_tails(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.pointInsidePen import PointInsidePen

        source = SOURCE_DATA['glyphs']
        self.assertEqual(source['R']['contours'], source['P']['contours'])
        self.assertEqual(source['Q']['contours'], source['O']['contours'])
        self.assertEqual(source['Ø']['contours'], source['O']['contours'])
        self.assertEqual(source['P']['contours'][1], source['B']['contours'][1])
        for ext in ('ttf', 'otf'):
            with self.subTest(ext=ext), TTFont(self.output / f'GridLine-Regular.{ext}') as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char in 'OPRQ':
                    name = cmap[ord(char)]
                    bounds = BoundsPen(gs)
                    gs[name].draw(bounds)
                    self.assertEqual((bounds.bounds[1], bounds.bounds[3]),
                                     (-105 if char == 'Q' else 0, 620), char)
                    for point, ink in (((320, 455), False), ((120, 450), True)):
                        pen = PointInsidePen(gs, point)
                        gs[name].draw(pen)
                        self.assertEqual(pen.getResult(), ink, (char, point))
                for char, point, ink in (('P', (600, 100), False), ('R', (600, 100), True),
                                         ('Q', (625, -50), True), ('O', (625, -50), False),
                                         ('Ø', (250, 400), False), ('Ø', (500, 200), False),
                                         ('Ø', (320, 320), True)):
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, point))

    def test_reference_tracing_is_repeatable(self):
        # Trace in a temporary copy: regeneration must not overwrite work in the repo.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for directory in ("scripts", "sources", "docs"):
                (root / directory).mkdir()
            for relative in ("scripts/trace_reference.py", "sources/glyphs.json",
                             "sources/refinements.json", "docs/specimen-reference.png"):
                shutil.copyfile(ROOT / relative, root / relative)
            for _ in range(2):
                subprocess.run([sys.executable, str(root / "scripts/trace_reference.py")],
                               check=True)
                content = (root / "sources/glyphs.json").read_bytes()
                if _ == 0:
                    first = content
            self.assertEqual(first, content)
            self.assertEqual(first, (ROOT / "sources/glyphs.json").read_bytes())
            # Currency glyphs must follow later edits to their shared bases.
            refinements_path = root / 'sources/refinements.json'
            refinements = json.loads(refinements_path.read_text(encoding='utf-8'))
            for char in 'SCoOPn':
                refinements[char]['contours'][0][0][0] -= 5
            refinements_path.write_text(json.dumps(refinements, ensure_ascii=False), encoding='utf-8')
            subprocess.run([sys.executable, str(root / 'scripts/trace_reference.py')], check=True)
            updated = json.loads((root / 'sources/glyphs.json').read_text(encoding='utf-8'))['glyphs']
            self.assertEqual(updated['$']['contours'], updated['S']['contours'])
            self.assertEqual(updated['€']['contours'], updated['C']['contours'])
            self.assertEqual(updated['Q']['contours'], updated['O']['contours'])
            self.assertEqual(updated['Ø']['contours'], updated['O']['contours'])
            self.assertEqual(updated['R']['contours'], updated['P']['contours'])
            self.assertEqual(updated['h']['contours'], updated['n']['contours'])
            self.assertNotEqual(updated['n']['contours'], SOURCE_DATA['glyphs']['n']['contours'])
            self.assertNotEqual(updated['O']['contours'], SOURCE_DATA['glyphs']['O']['contours'])
            self.assertNotEqual(updated['P']['contours'], SOURCE_DATA['glyphs']['P']['contours'])
            for char in 'bdpqgø':
                self.assertEqual(updated[char]['contours'], updated['o']['contours'], char)
            self.assertNotEqual(updated['o']['contours'], SOURCE_DATA['glyphs']['o']['contours'])
            self.assertNotEqual(updated['S']['contours'], SOURCE_DATA['glyphs']['S']['contours'])
            self.assertNotEqual(updated['C']['contours'], SOURCE_DATA['glyphs']['C']['contours'])

    def test_export_quality_and_format_parity(self):
        from fontTools.pens.areaPen import AreaPen
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.recordingPen import RecordingPen

        paths = [self.output / f"GridLine-Regular.{ext}" for ext in ("ttf", "otf")]
        with TTFont(paths[0]) as ttf, TTFont(paths[1]) as otf:
            sets = (ttf.getGlyphSet(), otf.getGlyphSet())
            self.assertEqual(ttf.getBestCmap(), otf.getBestCmap())
            for name in ttf.getGlyphOrder():
                with self.subTest(glyph=name):
                    bounds, areas = [], []
                    self.assertEqual(ttf["hmtx"][name], otf["hmtx"][name])
                    for glyph_set in sets:
                        pen = RecordingPen()
                        glyph_set[name].draw(pen)
                        first = last = None
                        for operation, points in pen.value:
                            if operation == "moveTo":
                                first = last = points[0]
                            elif operation == "lineTo":
                                self.assertNotEqual(points[0], last, name)
                                last = points[0]
                            elif operation == "closePath":
                                self.assertNotEqual(last, first, name)
                        bound_pen, area_pen = BoundsPen(glyph_set), AreaPen(glyph_set)
                        glyph_set[name].draw(bound_pen)
                        glyph_set[name].draw(area_pen)
                        bounds.append(bound_pen.bounds)
                        areas.append(abs(area_pen.value))
                    self.assertEqual(bounds[0], bounds[1])
                    self.assertAlmostEqual(areas[0], areas[1], delta=1)
                    if name != "space":
                        self.assertGreater(areas[0], 0, name)

    def test_layout_shaping(self):
        for ext in ("ttf", "otf"):
            with self.subTest(ext=ext):
                face = hb.Face((self.output / f"GridLine-Regular.{ext}").read_bytes())
                font = hb.Font(face)

                def shape(text, features=None):
                    buffer = hb.Buffer()
                    buffer.add_str(text)
                    buffer.guess_segment_properties()
                    hb.shape(font, buffer, features)
                    return buffer.glyph_infos, buffer.glyph_positions

                # Every transcribed specimen section must shape without .notdef.
                for section, text in SPECIMEN.items():
                    with self.subTest(section=section):
                        glyphs, _ = shape(text)
                        self.assertTrue(all(g.codepoint != 0 for g in glyphs))
                # Kerning must change the shaped width, not just be present in a table.
                _, kerned = shape("AV")
                _, unkerned = shape("AV", {"kern": False})
                self.assertEqual(sum(p.x_advance for p in unkerned) -
                                 sum(p.x_advance for p in kerned), 117)
                # Accented forms inherit their base letter's kerning. Test both
                # precomposed and decomposed inputs, as well as either side.
                for text, adjustment in (("ÁV", 117), ("A\u0301V", 117),
                                         ("Tö", 98), ("Ýa", 78),
                                         ("Tø", 98), ("ØV", 52), ("ØT", 46)):
                    with self.subTest(text=text):
                        _, kerned = shape(text)
                        _, unkerned = shape(text, {"kern": False})
                        self.assertEqual(sum(p.x_advance for p in unkerned) -
                                         sum(p.x_advance for p in kerned), adjustment)
                # A decomposed accent should produce the same result as its NFC form.
                nfc, _ = shape("Á")
                nfd, _ = shape("A\u0301")
                self.assertEqual([g.codepoint for g in nfc], [g.codepoint for g in nfd])
                # A macron has no precomposed glyph in our source: it must attach to A.
                glyphs, positions = shape("A\u0304")
                self.assertEqual(len(glyphs), 2)
                self.assertNotEqual(glyphs[1].codepoint, 0)
                self.assertEqual(positions[1].x_advance, 0)
                # Check positioned ink bounds rather than offset sign: the
                # fallback mark may start above or below the final anchor.
                with TTFont(self.output / f"GridLine-Regular.{ext}") as built:
                    from fontTools.pens.boundsPen import BoundsPen
                    gs = built.getGlyphSet()
                    pens = []
                    for item in glyphs:
                        pen = BoundsPen(gs)
                        gs[built.getGlyphName(item.codepoint)].draw(pen)
                        pens.append(pen)
                    self.assertGreaterEqual(pens[1].bounds[1] + positions[1].y_offset,
                                            pens[0].bounds[3] + 50)
                    center = positions[0].x_advance + positions[1].x_offset + (pens[1].bounds[0] + pens[1].bounds[2]) / 2
                    self.assertAlmostEqual(center, positions[0].x_advance / 2, delta=2)

    def test_stacked_mark_positioning(self):
        from fontTools.pens.boundsPen import BoundsPen

        for ext in ("ttf", "otf"):
            path = self.output / f"GridLine-Regular.{ext}"
            font = hb.Font(hb.Face(path.read_bytes()))
            with TTFont(path) as ttfont:
                glyph_set = ttfont.getGlyphSet()
                for text, above in (("x\u0301\u0304", True),
                                    ("x\u0327\u0327", False),
                                    ("g\u0327\u0327", False)):
                    with self.subTest(ext=ext, text=text):
                        buffer = hb.Buffer()
                        buffer.add_str(text)
                        buffer.guess_segment_properties()
                        hb.shape(font, buffer)
                        self.assertEqual(len(buffer.glyph_infos), 3)
                        boxes = []
                        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
                            name = ttfont.getGlyphName(info.codepoint)
                            self.assertNotEqual(name, ".notdef")
                            pen = BoundsPen(glyph_set)
                            glyph_set[name].draw(pen)
                            boxes.append((pen.bounds[1] + pos.y_offset,
                                          pen.bounds[3] + pos.y_offset))
                        if above:
                            self.assertGreater(boxes[1][0], boxes[0][1])
                            self.assertGreater(boxes[2][0], boxes[1][1])
                        else:
                            self.assertLess(boxes[1][1], boxes[0][0])
                            self.assertLess(boxes[2][1], boxes[1][0])
                        self.assertGreaterEqual(min(b[0] for b in boxes),
                                                -ttfont["OS/2"].usWinDescent)
                        self.assertLessEqual(max(b[1] for b in boxes),
                                             ttfont["OS/2"].usWinAscent)

    def test_build_is_reproducible(self):
        with tempfile.TemporaryDirectory() as second:
            env = os.environ.copy()
            env["SOURCE_DATE_EPOCH"] = "0"
            subprocess.run([sys.executable, str(SCRIPT), "--output", second,
                            "--version", "1.2.3"], env=env, check=True)
            # Compare builds using the same timestamp setting.
            subprocess.run([sys.executable, str(SCRIPT), "--output", str(self.output),
                            "--version", "1.2.3"], env=env, check=True,
                           stdout=subprocess.DEVNULL)
            for ext in ("ttf", "otf"):
                name = f"GridLine-Regular.{ext}"
                self.assertEqual(hashlib.sha256((self.output / name).read_bytes()).digest(),
                                 hashlib.sha256((Path(second) / name).read_bytes()).digest())

    def test_font_revision_increases_with_semantic_version(self):
        revisions = []
        with tempfile.TemporaryDirectory() as output:
            for version in ("1.2.3", "1.2.4", "1.2.99", "1.3.0"):
                subprocess.run([sys.executable, str(SCRIPT), "--output", output,
                                "--version", version], check=True,
                               stdout=subprocess.DEVNULL)
                for ext in ("ttf", "otf"):
                    with TTFont(Path(output) / f"GridLine-Regular.{ext}") as font:
                        major, minor, patch = map(int, version.split("."))
                        self.assertEqual(font["name"].getDebugName(5),
                                         f"Version {major}.{minor:02d}{patch:02d}; release {version}")
                        if ext == "ttf":
                            revisions.append(font["head"].fontRevision)
                        else:
                            self.assertEqual(font["head"].fontRevision, revisions[-1])
        self.assertTrue(all(a < b for a, b in zip(revisions, revisions[1:])), revisions)

    def test_bad_version_rejected(self):
        for version in ("v1.2.3", "1.2", "01.2.3", "1.2.3;echo bad", "1.100.0", "1.0.100", "32768.0.0"):
            with self.subTest(version=version):
                result = subprocess.run([sys.executable, str(SCRIPT), "--version", version],
                                        capture_output=True)
                self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
