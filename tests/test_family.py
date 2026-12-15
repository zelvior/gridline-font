import io
import itertools
import string
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from fontTools.ttLib import TTFont
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.varLib.instancer import instantiateVariableFont
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("Regular", "Italic", "Condensed", "CondensedItalic", "Expanded", "ExpandedItalic")


def shape(path, text, features=None, variations=None):
    data = path.read_bytes()
    font = TTFont(io.BytesIO(data))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb_font = hb.Font(hb.Face(data))
    if variations:
        hb_font.set_variations(variations)
    hb.shape(hb_font, buf, features or {})
    return [(font.getGlyphName(g.codepoint), p.x_advance, p.x_offset, p.y_offset)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


class FamilyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name)
        subprocess.run([sys.executable, str(ROOT / "scripts/build_font.py"), "--output", str(cls.out)], check=True)
        cls.run_builder()
        subprocess.run([sys.executable, str(ROOT / "scripts/package_family.py"), "--input", str(cls.out),
                        "--output", str(cls.out / "family.zip")], check=True)

    @classmethod
    def run_builder(cls):
        subprocess.run([sys.executable, str(ROOT / "scripts/build_variable.py"),
                        "--source", str(cls.out / "GridLine-Regular.ttf"), "--output", str(cls.out)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_small_caps_shaping_and_marks(self):
        for style in STYLES:
            for ext in ("ttf", "otf"):
                path = self.out / f"GridLine-{style}.{ext}"
                self.assertEqual([x[0] for x in shape(path, "abcé", {"smcp": True})],
                                 ["A.sc", "B.sc", "C.sc", "Eacute.sc"])
                self.assertEqual([x[0] for x in shape(path, "ABC", {"c2sc": True})],
                                 ["A.sc", "B.sc", "C.sc"])
                self.assertEqual([x[0] for x in shape(path, "βΒ", {"smcp": True, "c2sc": True})],
                                 ["Beta.sc", "Beta.sc"])
                mark = shape(path, "x\u0304", {"smcp": True})
                self.assertEqual(mark[0][0], "X.sc")
                self.assertNotEqual(mark[1][2:], (0, 0))

    def test_formats_and_archive(self):
        for style in STYLES:
            ttf, otf = [TTFont(self.out / f"GridLine-{style}.{ext}") for ext in ("ttf", "otf")]
            self.assertEqual(ttf.getBestCmap(), otf.getBestCmap())
            self.assertEqual(ttf['hmtx'].metrics, otf['hmtx'].metrics)
            self.assertIn('CFF ', otf)
            glyph_sets = [ttf.getGlyphSet(), otf.getGlyphSet()]
            for name in ttf.getGlyphOrder():
                geometry = []
                for glyphs in glyph_sets:
                    bounds, area = BoundsPen(glyphs), AreaPen(glyphs)
                    glyphs[name].draw(bounds)
                    glyphs[name].draw(area)
                    geometry.append((bounds.bounds, abs(area.value)))
                self.assertEqual(geometry[0][0], geometry[1][0], name)
                self.assertAlmostEqual(geometry[0][1], geometry[1][1], delta=1, msg=name)
            self.assertEqual(shape(self.out / f"GridLine-{style}.ttf", "AVx\u0304"),
                             shape(self.out / f"GridLine-{style}.otf", "AVx\u0304"))
        with zipfile.ZipFile(self.out / "family.zip") as z:
            self.assertIsNone(z.testzip())
            expected = {f".{ext}/GridLine-{style}.{ext}" for ext in ("ttf", "otf") for style in STYLES}
            self.assertEqual(set(z.namelist()), expected | {".ttf/GridLine-Variable.ttf", "LICENSE.txt", "THIRD_PARTY_NOTICES.md",
                                                        "LICENSES/GPL-3.0-previous.txt"})
            self.assertEqual(z.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            notices = z.read("THIRD_PARTY_NOTICES.md").decode('utf-8')
            self.assertIn('GridLine', notices)
            self.assertIn('Zelvior', notices)
            self.assertIn('Zelvior-Labs/Zelvior-Labs-Unified-License', notices)
            self.assertEqual(z.read("LICENSES/GPL-3.0-previous.txt"),
                             (ROOT / "LICENSES/GPL-3.0-previous.txt").read_bytes())
        self.assertEqual((self.out / "family.zip").read_bytes(),
                         (ROOT / "downloads/GridLine-Family.zip").read_bytes(),
                         "Run python scripts/sync_cdn.py to refresh the website download")

    def test_packaged_font_versions_match_version_file(self):
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        major, minor, patch = map(int, version.split('.'))
        expected = f'Version {major}.{minor:02d}{patch:02d}; release {version}'
        with zipfile.ZipFile(self.out / 'family.zip') as archive:
            fonts = [name for name in archive.namelist() if name.endswith(('.ttf', '.otf'))]
            self.assertEqual(len(fonts), 13)
            for name in fonts:
                with self.subTest(name=name), TTFont(io.BytesIO(archive.read(name))) as font:
                    self.assertEqual(font['name'].getDebugName(5), expected)

    def test_family_metadata_and_decorations(self):
        for style in STYLES:
            for ext in ("ttf", "otf"):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f"GridLine-{style}.{ext}") as font:
                    self.assertEqual(font['name'].getDebugName(0), 'Copyright © Zelvior Labs. All rights reserved.')
                    self.assertEqual(font['name'].getDebugName(13),
                                     (ROOT / 'LICENSE').read_text(encoding='utf-8').strip())
                    self.assertEqual(font['name'].getDebugName(14), 'https://github.com/zelvior/gridline-font/blob/main/LICENSE')
                    self.assertEqual(font['OS/2'].version, 4)
                    self.assertTrue(font['OS/2'].fsSelection & (1 << 7))
                    italic = style.endswith("Italic")
                    self.assertEqual(bool(font['OS/2'].fsSelection & 1), italic)
                    self.assertEqual(bool(font['head'].macStyle & 2), italic)
                    self.assertEqual(font['post'].underlinePosition, -120)
                    self.assertEqual(font['post'].underlineThickness, 50)
                    self.assertEqual(font['OS/2'].yStrikeoutPosition, 300)
                    self.assertEqual(font['OS/2'].yStrikeoutSize, 50)
                    self.assertEqual(font['hhea'].ascent, font['OS/2'].sTypoAscender)
                    self.assertEqual(font['hhea'].descent, font['OS/2'].sTypoDescender)
                    self.assertEqual(font['hhea'].lineGap, font['OS/2'].sTypoLineGap)
                    self.assertAlmostEqual(math.degrees(math.atan2(-font['hhea'].caretSlopeRun,
                                                                    font['hhea'].caretSlopeRise)),
                                           font['post'].italicAngle, delta=0.1)
                    advances = [advance for advance, _ in font['hmtx'].metrics.values() if advance]
                    self.assertEqual(font['OS/2'].xAvgCharWidth, round(sum(advances) / len(advances)))
                    self.assertTrue(all(n.platformID != 1 for n in font['name'].names))
                    stat_tags = [a.AxisTag for a in font['STAT'].table.DesignAxisRecord.Axis]
                    self.assertEqual(stat_tags, ['wght', 'wdth', 'ital'])
                    if ext == "ttf":
                        self.assertEqual(font['prep'].program.getBytecode(), bytes.fromhex('b8 01 ff 85 b0 04 8d'))
        variable = TTFont(self.out / 'GridLine-Variable.ttf')
        self.assertEqual(variable['name'].getDebugName(1), 'GridLine Variable')
        self.assertEqual(variable['name'].getDebugName(13), (ROOT / 'LICENSE').read_text(encoding='utf-8').strip())
        self.assertEqual([a.AxisTag for a in variable['STAT'].table.DesignAxisRecord.Axis], ['wdth', 'slnt'])
        self.assertIn('MVAR', variable)
        inst = instantiateVariableFont(variable, {'wdth': 100, 'slnt': -12}, inplace=False)
        self.assertEqual((inst['hhea'].caretSlopeRise, inst['hhea'].caretSlopeRun), (1000, 213))

    def test_proportional_spacing_metrics_and_accents(self):
        font = TTFont(self.out / "GridLine-Regular.ttf")
        cmap = font.getBestCmap()
        glyf = font['glyf']
        self.assertEqual((font['hhea'].ascent, font['hhea'].descent), (1050, -550))
        self.assertLess(font['hhea'].ascent - font['hhea'].descent, 1800)
        for char in "AIilWm.,!?":
            name = cmap[ord(char)]
            glyph = glyf[name]
            advance, lsb = font['hmtx'][name]
            self.assertEqual(lsb, 70, char)
            self.assertEqual(advance - glyph.xMax, 70, char)
        self.assertLess(font['hmtx'][cmap[ord('I')]][0], 400)
        # For these variants the initial contours must be the exact base
        # translated horizontally, not separately traced substitute letters.
        for plain, accented in (("A", "Á"), ("a", "á"), ("c", "ç"), ("C", "Ç"), ("e", "ë"), ("n", "ñ"), ("u", "ü"), ("y", "ý"), ("z", "ž"), ("o", "ö"), ("o", "ó"), ("O", "Ö"), ("O", "Ó"), ("Z", "Ž"), ("Y", "Ý"), ("Y", "Ÿ")):
            base = glyf[cmap[ord(plain)]]
            variant = glyf[cmap[ord(accented)]]
            count = len(base.coordinates)
            shift = variant.coordinates[0][0] - base.coordinates[0][0]
            self.assertEqual([(x + shift, y) for x, y in base.coordinates],
                             list(variant.coordinates[:count]), accented)
            self.assertGreater(len(variant.coordinates), count)
        for accented in "íìîï":
            # Accents replace rather than duplicate the dot on lowercase i.
            self.assertEqual(glyf[cmap[ord(accented)]].numberOfContours, 3 if accented == "ï" else 2, accented)

    def test_reviewed_letters_across_styles(self):
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            with self.subTest(style=style):
                path = self.out / f'GridLine-{style}.ttf'
                self.assertEqual(shape(path, 'AG The future is looking sharp.'),
                                 shape(self.out / 'GridLine-Variable.ttf',
                                       'AG The future is looking sharp.',
                                       variations={'wdth': width, 'slnt': slant}))
                with TTFont(path) as font:
                    cmap = font.getBestCmap()
                    for char, count in (('A', 1), ('i', 2), ('j', 2)):
                        self.assertEqual(font['glyf'][cmap[ord(char)]].numberOfContours, count, char)

    def test_capital_a_is_crossbar_free_across_family(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'),
                  (125, -12, 'ExpandedItalic'))
        variable = self.out / 'GridLine-Variable.ttf'

        def check(font, width, slant, location=None):
            glyphs = font.getGlyphSet(location=location)
            for name in ('A', 'Agrave', 'Aacute', 'Acircumflex', 'Atilde',
                         'Adieresis', 'Aring', 'A.sc', 'Aacute.sc'):
                probes = (((366, 172), False), ((225, 172), True), ((507, 172), True)) if name.endswith('.sc') else (
                    ((414, 230), False), ((250, 230), True), ((579, 230), True))
                for (x, y), expected in probes:
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(glyphs, point)
                    glyphs[name].draw(pen)
                    self.assertEqual(pen.getResult(), expected, (name, point, location))

        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f'GridLine-{style}.{ext}') as font:
                    check(font, width, slant)
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', 'AÀÁÂÃÄÅ'),
                             shape(variable, 'AÀÁÂÃÄÅ', variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable) as font:
            for width, slant in ((87, -6), (110, -3)):
                check(font, width, slant, {'wdth': width, 'slnt': slant})

    def test_b_counters_across_family_and_variable_instances(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic'))
        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f'GridLine-{style}.{ext}') as font:
                    gs, cmap = font.getGlyphSet(), font.getBestCmap()
                    for char in 'BΒ':
                        for (x, y), filled in (((250, 460), False), ((250, 180), False),
                                               ((250, 310), True)):
                            point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                            pen = PointInsidePen(gs, point)
                            gs[cmap[ord(char)]].draw(pen)
                            self.assertEqual(pen.getResult(), filled, (char, point))
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', 'BΒβ ×∝'),
                             shape(self.out / 'GridLine-Variable.ttf', 'BΒβ ×∝',
                                   variations={'wdth': width, 'slnt': slant}))
        variable = TTFont(self.out / 'GridLine-Variable.ttf')
        for width, slant in ((87, -6), (110, -3)):
            gs = variable.getGlyphSet(location={'wdth': width, 'slnt': slant})
            for char in 'BΒ':
                for (x, y), filled in (((250, 460), False), ((250, 180), False),
                                       ((250, 310), True)):
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    gs[variable.getBestCmap()[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), filled, (width, slant, char, point))

    def test_djlz_geometry_and_family_instances(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'),
                  (125, -12, 'ExpandedItalic'))
        variable = self.out / 'GridLine-Variable.ttf'
        # Points are in the normalized Regular outline coordinates. Verify an
        # open D counter, unbroken stems and flat baseline bars, and Z diagonal.
        points = {'D': [((100, 310), True), ((320, 310), False)],
                  'J': [((90, 45), True), ((90, 200), False), ((620, 300), True)],
                  'L': [((100, 310), True), ((350, 45), True), ((350, 200), False)],
                  'Z': [((350, 310), True), ((120, 310), False), ((350, 45), True)]}
        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                path = self.out / f'GridLine-{style}.{ext}'
                with self.subTest(style=style, ext=ext), TTFont(path) as font:
                    gs, cmap = font.getGlyphSet(), font.getBestCmap()
                    for char, tests in points.items():
                        bounds = BoundsPen(gs)
                        gs[cmap[ord(char)]].draw(bounds)
                        self.assertEqual((bounds.bounds[1], bounds.bounds[3]), (0, 620), char)
                        for (x, y), ink in tests:
                            transformed = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                            pen = PointInsidePen(gs, transformed)
                            gs[cmap[ord(char)]].draw(pen)
                            self.assertEqual(pen.getResult(), ink, (char, transformed))
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', 'D J L Z Ž'),
                             shape(variable, 'D J L Z Ž', variations={'wdth': width, 'slnt': slant}))
        # Intermediate instances must retain the same counter and stroke topology.
        with TTFont(variable) as font:
            for width, slant in ((87, -6), (110, -3)):
                gs = font.getGlyphSet(location={'wdth': width, 'slnt': slant})
                for char, tests in points.items():
                    for (x, y), ink in tests:
                        point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                        pen = PointInsidePen(gs, point)
                        gs[font.getBestCmap()[ord(char)]].draw(pen)
                        self.assertEqual(pen.getResult(), ink, (char, point))

    def test_diagonal_capitals_and_interpolated_geometry(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        # Regular outline coordinates after sidebearing normalization. These
        # probes avoid edges and expose broken joins, collapsed arms and bowls.
        points = {
            'K': [((100, 310), True), ((500, 310), False)],
            'M': [((100, 310), True), ((369, 200), True), ((369, 450), False)],
            'V': [((414, 100), True), ((414, 450), False)],
            'W': [((499, 500), True), ((499, 250), False), ((310, 70), True)],
            'X': [((414, 310), True), ((414, 550), False)],
            'Y': [((414, 100), True), ((414, 550), False)],
        }
        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'),
                  (125, -12, 'ExpandedItalic'))
        variable = self.out / 'GridLine-Variable.ttf'

        def check_glyphs(font, width, slant, location=None):
            gs = font.getGlyphSet(location=location)
            cmap = font.getBestCmap()
            for char, tests in points.items():
                glyph = gs[cmap[ord(char)]]
                bounds = BoundsPen(gs)
                glyph.draw(bounds)
                self.assertEqual((bounds.bounds[1], bounds.bounds[3]), (0, 620), char)
                for (x, y), ink in tests:
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    glyph.draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, point, width, slant))

        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f'GridLine-{style}.{ext}') as font:
                    check_glyphs(font, width, slant)
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', 'KMVWXY ÝŸ'),
                             shape(variable, 'KMVWXY ÝŸ', variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable) as font:
            for width, slant in ((87, -6), (110, -3)):
                check_glyphs(font, width, slant, {'wdth': width, 'slnt': slant})

    def test_refined_lowercase_across_family(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        # Probe in editable source coordinates: enclosed counters, open bowls,
        # stem joins, the diagonal, and the descender must survive transforms.
        tests = {
            'a': (65, [((240, 150), False), ((100, 140), True), ((350, 50), True)]),
            'c': (65, [((100, 250), True), ((250, 250), False), ((250, 45), True)]),
            'e': (65, [((250, 350), False), ((250, 250), True), ((450, 150), False)]),
            'h': (65, [((100, 580), True), ((250, 250), False), ((400, 200), True)]),
            'm': (35, [((75, 200), True), ((200, 200), False), ((290, 200), True),
                       ((405, 200), False), ((500, 200), True)]),
            'n': (65, [((100, 200), True), ((260, 200), False), ((420, 200), True)]),
            'r': (65, [((100, 200), True), ((300, 200), False), ((300, 450), True)]),
            'u': (65, [((100, 300), True), ((250, 300), False), ((250, 45), True)]),
            'y': (70, [((270, 100), True), ((100, 250), False), ((200, -170), True)]),
            'z': (65, [((270, 250), True), ((100, 250), False), ((270, 40), True)]),
        }
        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'),
                  (125, -12, 'ExpandedItalic'))
        variable = self.out / 'GridLine-Variable.ttf'

        def check(font, width, slant, location=None):
            gs = font.getGlyphSet(location=location)
            for char, (min_x, probes) in tests.items():
                glyph = gs[font.getBestCmap()[ord(char)]]
                bounds = BoundsPen(gs)
                glyph.draw(bounds)
                self.assertEqual((bounds.bounds[1], bounds.bounds[3]),
                                 (-220 if char == 'y' else 0, 620 if char == 'h' else 500), char)
                for (x, y), ink in probes:
                    normalized_x = 70 + (x - min_x) * 1.3
                    point = (normalized_x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    glyph.draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, point, width, slant))

        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f'GridLine-{style}.{ext}') as font:
                    check(font, width, slant)
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', 'acehmnruyz áçéñüýÿž'),
                             shape(variable, 'acehmnruyz áçéñüýÿž',
                                   variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable) as font:
            for width, slant in ((87, -6), (110, -3)):
                check(font, width, slant, {'wdth': width, 'slnt': slant})

    def test_ascii_pairs_do_not_have_ink_collisions(self):
        # Check actual outlines at shaped positions, rather than only bounding
        # boxes. This detects hard collisions but is not an optical kerning audit.
        import pathops

        chars = string.ascii_letters + string.digits + ".,!?;:'\""
        styles = [(self.out / f'GridLine-{s}.ttf', None) for s in STYLES]
        styles += [(self.out / 'GridLine-Variable.ttf', {'wdth': 87, 'slnt': -6}),
                   (self.out / 'GridLine-Variable.ttf', {'wdth': 110, 'slnt': -3})]
        for path, location in styles:
            data = path.read_bytes()
            with self.subTest(font=path.name, location=location), TTFont(io.BytesIO(data)) as font:
                gs, cmap = font.getGlyphSet(location=location), font.getBestCmap()
                outlines = {}
                for char in chars:
                    outline = pathops.Path()
                    gs[cmap[ord(char)]].draw(outline.getPen())
                    outlines[char] = outline
                hb_font = hb.Font(hb.Face(data))
                if location:
                    hb_font.set_variations(location)
                for left, right in itertools.product(chars, repeat=2):
                    first, second = outlines[left], outlines[right]
                    _, y0, x1, y1 = first.bounds
                    next_x0, next_y0, _, next_y1 = second.bounds
                    if y1 <= next_y0 or next_y1 <= y0:
                        continue
                    buf = hb.Buffer()
                    buf.add_str(left + right)
                    buf.guess_segment_properties()
                    hb.shape(hb_font, buf)
                    self.assertEqual(len(buf.glyph_positions), 2, left + right)
                    p, q = buf.glyph_positions
                    shift = p.x_advance + q.x_offset - p.x_offset
                    if x1 <= shift + next_x0:
                        continue
                    overlap = pathops.op(first, second.transform(translateX=shift),
                                         pathops.PathOp.INTERSECTION)
                    self.assertLessEqual(abs(overlap.area), 1, (path.name, location, left + right))

    def test_refined_mathematical_symbols_across_family(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        # Source-space points are comfortably inside/outside ink, including
        # both infinity loops and both sides of the slashed empty-set counter.
        tests = {
            '∞': (-3, (152, 458), [((105, 305), False), ((455, 305), False),
                                   ((280, 305), True), ((40, 305), True)]),
            '∅': (60, (0, 620), [((150, 350), False), ((370, 280), False),
                                ((260, 310), True)]),
            '∑': (90, (-140, 620), [((250, 580), True), ((250, -100), True),
                                    ((290, 240), True), ((430, 240), False)]),
            '√': (30, (-120, 620), [((450, 580), True), ((200, 0), True), ((300, 300), True)]),
            '∫': (90, (-260, 700), [((210, 250), True), ((120, -220), True),
                                    ((350, 640), True), ((320, 250), False)]),
        }
        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'),
                  (125, -12, 'ExpandedItalic'))
        variable = self.out / 'GridLine-Variable.ttf'

        def check(font, width, slant, location=None):
            gs, cmap = font.getGlyphSet(location=location), font.getBestCmap()
            for char, (min_x, vertical, probes) in tests.items():
                glyph = gs[cmap[ord(char)]]
                bounds = BoundsPen(gs)
                glyph.draw(bounds)
                self.assertEqual((bounds.bounds[1], bounds.bounds[3]), vertical, char)
                for (x, y), ink in probes:
                    normal_x = 70 + (x - min_x) * 1.3
                    point = (normal_x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    glyph.draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, point, width, slant))

        for width, slant, style in styles:
            for ext in ('ttf', 'otf'):
                with self.subTest(style=style, ext=ext), TTFont(self.out / f'GridLine-{style}.{ext}') as font:
                    check(font, width, slant)
            self.assertEqual(shape(self.out / f'GridLine-{style}.ttf', '∞∅∑√∫'),
                             shape(variable, '∞∅∑√∫', variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable) as font:
            for width, slant in ((87, -6), (110, -3)):
                check(font, width, slant, {'wdth': width, 'slnt': slant})

    def test_stacked_mark_placement_and_windows_headroom(self):
        # Inspect shaped positions, not only the presence of GPOS tables. Glyph
        # extents do not themselves include the offsets applied to marks.
        variable = self.out / 'GridLine-Variable.ttf'
        for location in ({'wdth': 75, 'slnt': 0}, {'wdth': 100, 'slnt': 0},
                         {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6}):
            font = TTFont(variable)
            gs = font.getGlyphSet(location=location)
            for sample, direction in (('x\u0301\u0304', 'top'), ('A\u0304\u0304', 'top'),
                                      ('g\u0327\u0327', 'bottom')):
                positions = shape(variable, sample, variations=location)
                self.assertEqual(len(positions), 3, sample)
                boxes, cursor = [], 0
                for name, advance, xoff, yoff in positions:
                    pen = BoundsPen(gs)
                    gs[name].draw(pen)
                    x0, y0, x1, y1 = pen.bounds
                    boxes.append((x0 + cursor + xoff, y0 + yoff,
                                  x1 + cursor + xoff, y1 + yoff))
                    cursor += advance
                if direction == 'top':
                    self.assertGreater(boxes[1][1], boxes[0][3], (sample, location, boxes))
                    self.assertGreater(boxes[2][1], boxes[1][3], (sample, location, boxes))
                else:
                    self.assertLess(boxes[1][3], boxes[0][1], (sample, location, boxes))
                    self.assertLess(boxes[2][3], boxes[1][1], (sample, location, boxes))
                self.assertLessEqual(max(b[3] for b in boxes), font['OS/2'].usWinAscent)
                self.assertGreaterEqual(min(b[1] for b in boxes), -font['OS/2'].usWinDescent)

    def test_currency_and_percentage_symbols_across_family(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic'))
        variable_path = self.out / 'GridLine-Variable.ttf'
        for width, slant, style in styles:
            path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(path) as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char, count in (('$', 3), ('€', 1), ('£', 1), ('¥', 1),
                                    ('¢', 2), ('%', 5), ('‰', 7), ('#', 2), ('§', 2)):
                    self.assertEqual(font['glyf'][cmap[ord(char)]].numberOfContours, count, char)
                for char, point, filled in (('%', (167, 485), False), ('%', (492, 135), False),
                                             ('‰', (726, 135), False), ('¥', (350, 190), True)):
                    x, y = point
                    transformed = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, transformed)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), filled, (char, transformed))
                self.assertEqual(shape(path, '$€£¥¢ %‰#§'),
                                 shape(variable_path, '$€£¥¢ %‰#§',
                                       variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable_path) as font:
            for width, slant in ((87, -6), (110, -3)):
                gs = font.getGlyphSet(location={'wdth': width, 'slnt': slant})
                for char, (x, y), filled in (('%', (167, 485), False), ('‰', (726, 135), False),
                                             ('¥', (350, 190), True)):
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    gs[font.getBestCmap()[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), filled, (char, width, slant))

    def test_lowercase_bowl_counters_across_family(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic'))
        variable_path = self.out / 'GridLine-Variable.ttf'
        for width, slant, style in styles:
            path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(path) as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char in 'obdpqg':
                    self.assertEqual(font['glyf'][cmap[ord(char)]].numberOfContours, 2, char)
                    for (x, y), ink in (((340, 250), False), ((160, 250), True)):
                        point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                        pen = PointInsidePen(gs, point)
                        gs[cmap[ord(char)]].draw(pen)
                        self.assertEqual(pen.getResult(), ink, (char, point))
                for (x, y), ink in (((420, 150), False), ((220, 350), False), ((340, 250), True)):
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord('ø')]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, ('ø', point))
                for text in ('obdpqgø', 'ó ö ò õ ô', 'good dog bold'):
                    self.assertEqual(shape(path, text), shape(variable_path, text,
                                     variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable_path) as font:
            for width, slant in ((87, -6), (110, -3)):
                gs, cmap = font.getGlyphSet(location={'wdth': width, 'slnt': slant}), font.getBestCmap()
                for char in 'obdpqg':
                    x, y = 340, 250
                    pen = PointInsidePen(gs, (x * width / 100 + y * math.tan(math.radians(-slant)), y))
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertFalse(pen.getResult(), (char, width, slant))

    def test_related_capitals_across_family_and_variable_instances(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        styles = ((75, 0, 'Condensed'), (100, 0, 'Regular'), (125, 0, 'Expanded'),
                  (100, -12, 'Italic'), (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic'))
        variable_path = self.out / 'GridLine-Variable.ttf'
        probes = (('P', (320, 455), False), ('R', (320, 455), False),
                  ('P', (600, 100), False), ('R', (600, 100), True),
                  ('O', (320, 455), False), ('Q', (320, 455), False),
                  ('Q', (625, -50), True), ('Ø', (250, 400), False), ('Ø', (500, 200), False))
        for width, slant, style in styles:
            path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(path) as font:
                cmap, gs = font.getBestCmap(), font.getGlyphSet()
                for char in 'OPRQ':
                    self.assertEqual(font['glyf'][cmap[ord(char)]].numberOfContours, 2, char)
                self.assertEqual(font['glyf'][cmap[ord('Ø')]].numberOfContours, 3)
                for char, (x, y), ink in probes:
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, point))
                for text in ('OPRQØ', 'PARK PROPORTION QUALITY', 'Ö Ó Ò Õ Ô'):
                    self.assertEqual(shape(path, text), shape(variable_path, text,
                                     variations={'wdth': width, 'slnt': slant}))
        with TTFont(variable_path) as font:
            for width, slant in ((87, -6), (110, -3)):
                gs, cmap = font.getGlyphSet(location={'wdth': width, 'slnt': slant}), font.getBestCmap()
                for char, (x, y), ink in probes:
                    point = (x * width / 100 + y * math.tan(math.radians(-slant)), y)
                    pen = PointInsidePen(gs, point)
                    gs[cmap[ord(char)]].draw(pen)
                    self.assertEqual(pen.getResult(), ink, (char, width, slant, point))

    def test_math_symbols_across_family(self):
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(path) as font:
                for char in '⊕⊗⊙':
                    self.assertEqual(font['glyf'][font.getBestCmap()[ord(char)]].numberOfContours, 3, char)
                for sample in ('<>', '≤≥≈≃≡⊕⊗⊙'):
                    static = shape(path, sample)
                    variable = shape(self.out / 'GridLine-Variable.ttf', sample,
                                     variations={'wdth': width, 'slnt': slant})
                    self.assertEqual(static, variable)
                    self.assertEqual(len({g[1] for g in static}), 1)

    def test_triangle_glyphs_in_static_and_variable_styles(self):
        from fontTools.pens.pointInsidePen import PointInsidePen

        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(path) as font:
                cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
                for char in 'Δ△∇':
                    name = cmap[ord(char)]
                    self.assertEqual(font['glyf'][name].numberOfContours, 2, char)
                    # Probe a central counter point after the mechanical slant.
                    y = 250 if char != '∇' else 370
                    x = font['hmtx'][name][0] / 2 + y * (-math.tan(math.radians(slant)))
                    pen = PointInsidePen(glyphs, (x, y))
                    glyphs[name].draw(pen)
                    self.assertFalse(pen.getResult(), char)
                self.assertEqual(shape(path, 'Δ△∇'),
                                 shape(self.out / 'GridLine-Variable.ttf', 'Δ△∇',
                                       variations={'wdth': width, 'slnt': slant}))

    def test_cap_a_and_slashed_o_consistency(self):
        variable = self.out / 'GridLine-Variable.ttf'
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            ttf_path = self.out / f'GridLine-{style}.ttf'
            with self.subTest(style=style), TTFont(ttf_path) as font:
                glyphs = font.getGlyphSet()
                cap = BoundsPen(glyphs)
                glyphs['A'].draw(cap)
                self.assertEqual((cap.bounds[1], cap.bounds[3]), (0, 620))
                # Each slashed O must retain two open counters in all masters.
                for name in ('Oslash', 'oslash', 'Oslash.sc'):
                    self.assertEqual(font['glyf'][name].numberOfContours, 3, name)
                self.assertEqual([g[0] for g in shape(ttf_path, 'Øø', {'smcp': True, 'c2sc': True})],
                                 ['Oslash.sc', 'Oslash.sc'])
                for plain, slashed in (('OT', 'ØT'), ('OV', 'ØV'), ('To', 'Tø')):
                    def adjustment(text):
                        return (sum(g[1] for g in shape(ttf_path, text, {'kern': False})) -
                                sum(g[1] for g in shape(ttf_path, text)))
                    self.assertEqual(adjustment(plain), adjustment(slashed))
                    self.assertEqual(shape(ttf_path, slashed), shape(variable, slashed, variations={
                        'wdth': width, 'slnt': slant}))

    def test_cap_height_figures_and_tabular_numbers(self):
        digits = '0123456789'
        variable = self.out / 'GridLine-Variable.ttf'
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            for ext in ('ttf', 'otf'):
                path = self.out / f'GridLine-{style}.{ext}'
                with self.subTest(style=style, ext=ext), TTFont(path) as font:
                    regular = shape(path, digits)
                    tabular = shape(path, digits, {'tnum': True})
                    self.assertEqual(len({x[1] for x in tabular}), 1)
                    self.assertGreater(len({x[1] for x in regular}), 1)
                    self.assertTrue(all(t[0] == r[0] + '.tf' for r, t in zip(regular, tabular)))
                    self.assertEqual(sum(x[1] for x in shape(path, '1111', {'tnum': True})),
                                     sum(x[1] for x in shape(path, '8888', {'tnum': True})))
                    gs = font.getGlyphSet()
                    for r, t in zip(regular, tabular):
                        boxes, areas = [], []
                        for name in (r[0], t[0]):
                            box, area = BoundsPen(gs), AreaPen(gs)
                            gs[name].draw(box)
                            gs[name].draw(area)
                            boxes.append(box.bounds)
                            areas.append(abs(area.value))
                        self.assertEqual((boxes[0][1], boxes[0][3]), (0, 620), r[0])
                        # Master transforms round coordinates independently,
                        # so translated copies can differ by one unit at edges.
                        self.assertAlmostEqual(boxes[0][2] - boxes[0][0],
                                               boxes[1][2] - boxes[1][0], delta=1)
                        self.assertEqual((boxes[0][1], boxes[0][3]), (boxes[1][1], boxes[1][3]))
                        self.assertAlmostEqual(areas[0], areas[1], delta=max(1, areas[0] * 0.02))
                    self.assertEqual(tabular, shape(variable, digits, {'tnum': True},
                                                     {'wdth': width, 'slnt': slant}))
        # Interpolated positions must keep every digit the same width too.
        for width, slant in ((87, -6), (112, -3)):
            figures = shape(variable, digits, {'tnum': True}, {'wdth': width, 'slnt': slant})
            self.assertEqual(len({x[1] for x in figures}), 1)

    def test_dotless_attachment_for_combining_marks(self):
        variable = self.out / 'GridLine-Variable.ttf'
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            for ext in ('ttf', 'otf'):
                path = self.out / f'GridLine-{style}.{ext}'
                with self.subTest(style=style, ext=ext), TTFont(path) as font:
                    self.assertEqual(shape(path, 'i')[0][0], 'i')
                    self.assertEqual(shape(path, 'j\u0327')[0][0], 'j')
                    self.assertEqual(shape(path, 'i\u0301')[0][0], 'iacute')
                    for text, expected in (('i\u0304', 'i.dotless'),
                                           ('j\u0301', 'j.dotless'),
                                           ('i\u0304\u0301', 'i.dotless'),
                                           ('j\u0327\u0304', 'j.dotless')):
                        positioned = shape(path, text)
                        self.assertEqual(positioned[0][0], expected, text)
                        self.assertEqual(positioned, shape(variable, text, variations={
                            'wdth': width, 'slnt': slant}))
                        gs = font.getGlyphSet()
                        boxes = []
                        for name, _, _, dy in positioned:
                            pen = BoundsPen(gs)
                            gs[name].draw(pen)
                            boxes.append((pen.bounds[1] + dy, pen.bounds[3] + dy))
                        # The final above mark clears the stem; below marks may
                        # appear between base and above mark in canonical order.
                        self.assertGreater(boxes[-1][0], boxes[0][1], text)
                    for text, expected in (('i\u0304', 'I.sc'), ('j\u0301', 'J.sc')):
                        self.assertEqual(shape(path, text, {'smcp': True})[0][0], expected)
                        self.assertEqual(shape(path, text, {'smcp': True}),
                                         shape(variable, text, {'smcp': True},
                                               {'wdth': width, 'slnt': slant}))

    def test_mark_clearance_across_static_and_variable_styles(self):
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            path = self.out / f'GridLine-{style}.ttf'
            with TTFont(path) as font:
                for text, above in (("g\u0327\u0327", False), ("A\u0304\u0301", True)):
                    with self.subTest(style=style, text=text):
                        positioned = shape(path, text)
                        self.assertEqual(positioned, shape(self.out / 'GridLine-Variable.ttf', text,
                                                          variations={'wdth': width, 'slnt': slant}))
                        self.assertEqual(len(positioned), 3)
                        boxes = []
                        gs = font.getGlyphSet()
                        for name, _, _, y_offset in positioned:
                            pen = BoundsPen(gs)
                            gs[name].draw(pen)
                            boxes.append((pen.bounds[1] + y_offset, pen.bounds[3] + y_offset))
                        if above:
                            self.assertGreater(boxes[1][0], boxes[0][1])
                            self.assertGreater(boxes[2][0], boxes[1][1])
                        else:
                            self.assertLess(boxes[1][1], boxes[0][0])
                            self.assertLess(boxes[2][1], boxes[1][0])
                        self.assertGreaterEqual(min(b[0] for b in boxes), -font['OS/2'].usWinDescent)
                        self.assertLessEqual(max(b[1] for b in boxes), font['OS/2'].usWinAscent)

    def test_variable_axes_and_static_match(self):
        var = TTFont(self.out / "GridLine-Variable.ttf")
        self.assertEqual({a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in var['fvar'].axes},
                         {'wdth': (75, 100, 125), 'slnt': (-12, 0, 0)})
        for width, slant, style in ((75, 0, 'Condensed'), (100, 0, 'Regular'),
                                    (125, 0, 'Expanded'), (100, -12, 'Italic'),
                                    (75, -12, 'CondensedItalic'), (125, -12, 'ExpandedItalic')):
            instance = instantiateVariableFont(var, {'wdth': width, 'slnt': slant}, inplace=False)
            static = TTFont(self.out / f'GridLine-{style}.ttf')
            for text, features in (("AV x\u0304", {}), ("abcé x\u0304", {"smcp": True})):
                static_shape = shape(self.out / f'GridLine-{style}.ttf', text, features)
                variable_shape = shape(self.out / 'GridLine-Variable.ttf', text, features,
                                       {'wdth': width, 'slnt': slant})
                self.assertEqual(static_shape, variable_shape)
            for name in instance.getGlyphOrder():
                left, right = instance['glyf'][name], static['glyf'][name]
                self.assertEqual(left.numberOfContours, right.numberOfContours, name)
                if left.numberOfContours > 0:
                    self.assertEqual(len(left.coordinates), len(right.coordinates), name)
                    self.assertEqual(left.endPtsOfContours, right.endPtsOfContours, name)
                    for actual, expected in zip(left.coordinates, right.coordinates):
                        self.assertAlmostEqual(actual[0], expected[0], delta=1, msg=name)
                        self.assertAlmostEqual(actual[1], expected[1], delta=1, msg=name)
                for actual, expected in zip(instance['hmtx'][name], static['hmtx'][name]):
                    self.assertAlmostEqual(actual, expected, delta=1, msg=name)
        self.assertNotEqual(list(instantiateVariableFont(var, {'slnt': -12}, inplace=False)['glyf']['A'].coordinates),
                            list(var['glyf']['A'].coordinates))

    def test_reproducibility(self):
        files = sorted(self.out.glob('GridLine-*'))
        before = {path.name: path.read_bytes() for path in files}
        self.run_builder()
        for path in files:
            self.assertEqual(before[path.name], path.read_bytes(), path.name)
        archive = (self.out / 'family.zip').read_bytes()
        subprocess.run([sys.executable, str(ROOT / 'scripts/package_family.py'), '--input', str(self.out),
                        '--output', str(self.out / 'family.zip')], check=True)
        self.assertEqual(archive, (self.out / 'family.zip').read_bytes())


if __name__ == '__main__':
    unittest.main()
