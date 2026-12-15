import io
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

from fontTools.ttLib import TTFont
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]


def cmap(path):
    with TTFont(path) as font:
        return set(font.getBestCmap())


def shape(path, text, variations=None, features=None):
    # The bundled HarfBuzz may not have WOFF2 support; decompress with FontTools
    # first, then verify actual glyph names and positions, not just table presence.
    with TTFont(path, recalcTimestamp=False) as original:
        original.flavor = None
        buf = io.BytesIO()
        original.save(buf)
    data = buf.getvalue()
    with TTFont(io.BytesIO(data)) as font:
        hb_font = hb.Font(hb.Face(data))
        if variations:
            hb_font.set_variations(variations)
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(hb_font, buffer, features or {})
        return [(font.getGlyphName(i.codepoint), p.x_advance, p.x_offset, p.y_offset)
                for i, p in zip(buffer.glyph_infos, buffer.glyph_positions)]


def parse_ranges(value):
    result = set()
    for item in value.split(","):
        span = item.strip().removeprefix("U+").split("-")
        start, end = int(span[0], 16), int(span[-1], 16)
        result.update(range(start, end + 1))
    return result


class WebFontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.full = cls.root / "fonts" / "GridLine-Regular.ttf"
        cls.site = cls.root / "site"
        subprocess.run([sys.executable, str(ROOT / "scripts/build_font.py"),
                        "--output", str(cls.full.parent)], check=True)
        cls.variable = cls.full.parent / "GridLine-Variable.ttf"
        subprocess.run([sys.executable, str(ROOT / "scripts/build_variable.py"),
                        "--source", str(cls.full), "--output", str(cls.full.parent)], check=True)
        subprocess.run([sys.executable, str(ROOT / "scripts/build_webfonts.py"),
                        "--source", str(cls.full), "--variable", str(cls.variable),
                        "--output", str(cls.site)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_subsets_and_css_match_exactly(self):
        text = self.site / "GridLine-Regular-text.woff2"
        symbols = self.site / "GridLine-Regular-symbols.woff2"
        text_set, symbol_set = cmap(text), cmap(symbols)
        self.assertFalse(text_set & symbol_set)
        self.assertEqual(text_set | symbol_set, cmap(self.full))
        self.assertTrue({ord(c) for c in "Aéμ\u0301\u0304"} <= text_set)
        self.assertTrue({ord(c) for c in "∞⊕♥"} <= symbol_set)
        self.assertLess(text.stat().st_size, self.full.stat().st_size)
        css = (self.site / "gridline.css").read_text(encoding="utf-8")
        faces = re.findall(r"@font-face\s*\{([^}]*)\}", css)
        self.assertEqual(len(faces), 6)
        for face, file, expected in zip(faces, (text, symbols), (text_set, symbol_set)):
            self.assertIn(file.name, face)
            self.assertIn("font-display: swap", face)
            self.assertEqual(parse_ranges(re.search(r"unicode-range:\s*([^;]+)", face)[1]), expected)
        with zipfile.ZipFile(self.site / "GridLine-Webfonts.zip") as archive:
            self.assertEqual(set(archive.namelist()),
                             {"gridline.css", text.name, symbols.name, "GridLine-Variable-text.woff2",
                              "GridLine-Variable-symbols.woff2", "LICENSE.txt", "THIRD_PARTY_NOTICES.md",
                              "LICENSES/GPL-3.0-previous.txt"})
            self.assertEqual(archive.read("LICENSE.txt"), (ROOT / "LICENSE").read_bytes())
            self.assertEqual(archive.read("LICENSES/GPL-3.0-previous.txt"),
                             (ROOT / "LICENSES/GPL-3.0-previous.txt").read_bytes())
            self.assertIsNone(archive.testzip())

    def test_webfont_versions_match_version_file(self):
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        major, minor, patch = map(int, version.split('.'))
        expected = f'Version {major}.{minor:02d}{patch:02d}; release {version}'
        for face in ('Regular', 'Variable'):
            for group in ('text', 'symbols'):
                path = self.site / f'GridLine-{face}-{group}.woff2'
                with self.subTest(path=path.name), TTFont(path) as font:
                    self.assertEqual(font['name'].getDebugName(5), expected)

    def test_subsets_preserve_shaping(self):
        text = self.site / "GridLine-Regular-text.woff2"
        symbols = self.site / "GridLine-Regular-symbols.woff2"
        for sample in ("AV", "ÁV", "A\u0301V", "x\u0301\u0304", "Tö", "μ", "¡Hola! (2+3=5) …", "Tø ØV", "×"):
            with self.subTest(sample=sample):
                self.assertEqual(shape(self.full, sample), shape(text, sample))
        for sample in ("∞⊕", "♥♠♣♦", "−≠∓", "≤≥≈≃≡⊕⊗⊙", "∝"):
            with self.subTest(sample=sample):
                self.assertEqual(shape(self.full, sample), shape(symbols, sample))

    def test_variable_math_symbols_survive_subsetting(self):
        symbols = self.site / 'GridLine-Variable-symbols.woff2'
        for location in ({'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12},
                         {'wdth': 87, 'slnt': -6}):
            full = shape(self.variable, '≤≥≈≃≡⊕⊗⊙∝', location)
            subset = shape(symbols, '≤≥≈≃≡⊕⊗⊙∝', location)
            self.assertEqual([g[1:] for g in full], [g[1:] for g in subset])
            self.assertEqual(len({g[1] for g in subset}), 1)

    def test_crossbar_free_capital_a_survives_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-text.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in 'AÀÁÂÃÄÅ':
                        with self.subTest(face=face, location=location, char=char):
                            outlines = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                outlines.append(pen.value)
                            self.assertEqual(*outlines)
                    for features in ({}, {'smcp': True, 'c2sc': True}):
                        self.assertEqual([g[1:] for g in shape(full, 'AÁa', location, features)],
                                         [g[1:] for g in shape(subset, 'AÁa', location, features)])

    def test_refined_math_outlines_survive_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-symbols.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in '∞∅∑√∫':
                        with self.subTest(face=face, location=location, char=char):
                            outlines = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                outlines.append(pen.value)
                            self.assertEqual(*outlines)
                    self.assertEqual([g[1:] for g in shape(full, '∞∅∑√∫', location)],
                                     [g[1:] for g in shape(subset, '∞∅∑√∫', location)])

    def test_triangle_outlines_survive_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for char, group in (('Δ', 'text'), ('△', 'symbols'), ('∇', 'symbols')):
            for face, full in (('Regular', self.full), ('Variable', self.variable)):
                subset = self.site / f'GridLine-{face}-{group}.woff2'
                locations = ({},) if face == 'Regular' else (
                    {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12},
                    {'wdth': 87, 'slnt': -6})
                for location in locations:
                    with self.subTest(char=char, face=face, location=location), \
                         TTFont(full) as original, TTFont(subset) as web:
                        recordings = []
                        for font in (original, web):
                            glyphs = font.getGlyphSet(location=location if location else None)
                            pen = RecordingPen()
                            glyphs[font.getBestCmap()[ord(char)]].draw(pen)
                            recordings.append(pen.value)
                        self.assertEqual(*recordings)
                        self.assertEqual([g[1:] for g in shape(full, char, location)],
                                         [g[1:] for g in shape(subset, char, location)])

    def test_reviewed_latin_outlines_survive_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-text.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12},
                {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in 'ABΒβCDEFGHIJKLMNSTUVWXYZÝŸŽabcdeéçfghijklmñnopqrstüvwxyýÿzž':
                        with self.subTest(face=face, location=location, char=char):
                            paths = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                paths.append(pen.value)
                            self.assertEqual(*paths)

    def test_currency_outlines_survive_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-text.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in '$€£¥¢%‰#§':
                        with self.subTest(face=face, location=location, char=char):
                            paths = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                paths.append(pen.value)
                            self.assertEqual(*paths)
                    full_shape = shape(full, '$€£¥¢%‰#§', location)
                    web_shape = shape(subset, '$€£¥¢%‰#§', location)
                    self.assertEqual([g[1:] for g in full_shape], [g[1:] for g in web_shape])

    def test_related_lowercase_bowls_survive_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-text.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in 'obdpqgøóö':
                        with self.subTest(face=face, location=location, char=char):
                            paths = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                paths.append(pen.value)
                            self.assertEqual(*paths)
                    for text in ('good dog', 'Tø ØV', 'ó o\u0301'):
                        self.assertEqual([g[1:] for g in shape(full, text, location)],
                                         [g[1:] for g in shape(subset, text, location)])

    def test_related_capitals_survive_web_subsetting(self):
        from fontTools.pens.recordingPen import RecordingPen

        for face, full in (('Regular', self.full), ('Variable', self.variable)):
            subset = self.site / f'GridLine-{face}-text.woff2'
            locations = ({},) if face == 'Regular' else (
                {'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}, {'wdth': 87, 'slnt': -6})
            for location in locations:
                with TTFont(full) as original, TTFont(subset) as web:
                    for char in 'OPRQØÓÖ':
                        with self.subTest(face=face, location=location, char=char):
                            paths = []
                            for font in (original, web):
                                gs = font.getGlyphSet(location=location or None)
                                pen = RecordingPen()
                                gs[font.getBestCmap()[ord(char)]].draw(pen)
                                paths.append(pen.value)
                            self.assertEqual(*paths)
                    for text in ('PROPORTION', 'QUALITY ØV', 'Ó O\u0301'):
                        self.assertEqual([g[1:] for g in shape(full, text, location)],
                                         [g[1:] for g in shape(subset, text, location)])

    def test_dotless_marks_survive_web_subsetting(self):
        text = self.site / 'GridLine-Regular-text.woff2'
        variable_text = self.site / 'GridLine-Variable-text.woff2'
        for sample in ('i\u0304', 'j\u0301', 'j\u0327\u0304'):
            with self.subTest(sample=sample):
                full = shape(self.full, sample)
                subset = shape(text, sample)
                self.assertEqual([g[1:] for g in full], [g[1:] for g in subset])
                self.assertNotEqual(subset[0][0], shape(text, sample[0])[0][0])
                for location in ({'wdth': 75, 'slnt': 0}, {'wdth': 125, 'slnt': -12}):
                    full = shape(self.variable, sample, location)
                    subset = shape(variable_text, sample, location)
                    self.assertEqual([g[1:] for g in full], [g[1:] for g in subset])
                    self.assertNotEqual(subset[0][0], shape(variable_text, sample[0], location)[0][0])

    def test_tabular_figure_subsets(self):
        text = self.site / "GridLine-Regular-text.woff2"
        full = shape(self.full, "0123456789", features={"tnum": True})
        subset = shape(text, "0123456789", features={"tnum": True})
        # Subsetting may strip names for alternate glyphs, but not positioning.
        self.assertEqual([g[1:] for g in full], [g[1:] for g in subset])
        self.assertEqual(len({g[1] for g in subset}), 1)
        variable_text = self.site / "GridLine-Variable-text.woff2"
        for width, slant in ((75, 0), (100, -12), (125, 0), (87, -6)):
            loc = {'wdth': width, 'slnt': slant}
            full = shape(self.variable, "0123456789", loc, {'tnum': True})
            subset = shape(variable_text, "0123456789", loc, {'tnum': True})
            self.assertEqual([g[1:] for g in full], [g[1:] for g in subset])
            self.assertEqual(len({g[1] for g in subset}), 1)

    def test_webfont_license_metadata(self):
        for face in ("Regular", "Variable"):
            for group in ("text", "symbols"):
                with self.subTest(face=face, group=group), TTFont(self.site / f"GridLine-{face}-{group}.woff2") as font:
                    self.assertEqual(font["name"].getDebugName(13), (ROOT / "LICENSE").read_text(encoding="utf-8").strip())
                    self.assertEqual(font["name"].getDebugName(0), "Copyright © Zelvior Labs. All rights reserved.")

    def test_variable_subset_shaping_at_axis_extremes(self):
        for width in (75, 100, 125):
            for slant in (-12, 0):
                for sample, features in (("AV x\u0304", {}), ("abcé x\u0304", {"smcp": True})):
                    with self.subTest(width=width, slant=slant, sample=sample):
                        location = {"wdth": width, "slnt": slant}
                        full = shape(self.variable, sample, location, features)
                        subset = shape(self.site / "GridLine-Variable-text.woff2", sample, location, features)
                        # WOFF2 subsetting strips names of unencoded small caps.
                        self.assertEqual([item[1:] for item in full], [item[1:] for item in subset])
                        if features:
                            plain = shape(self.site / "GridLine-Variable-text.woff2", sample, location)
                            self.assertNotEqual(subset[0][0], plain[0][0])

    def test_committed_cdn_assets_are_current(self):
        # These small generated files are deliberately tracked so jsDelivr can
        # serve a public commit/tag without relying on GitHub release redirects.
        for name in ("gridline.css", "GridLine-Regular-text.woff2",
                     "GridLine-Regular-symbols.woff2", "GridLine-Variable-text.woff2",
                     "GridLine-Variable-symbols.woff2", "LICENSE.txt", "THIRD_PARTY_NOTICES.md",
                     "LICENSES/GPL-3.0-previous.txt"):
            with self.subTest(file=name):
                self.assertEqual((self.site / name).read_bytes(), (ROOT / "cdn" / name).read_bytes(),
                                 "Run python scripts/sync_cdn.py and commit the results")

    def test_web_build_is_reproducible(self):
        other = self.root / "second"
        subprocess.run([sys.executable, str(ROOT / "scripts/build_webfonts.py"),
                        "--source", str(self.full), "--variable", str(self.variable), "--output", str(other)], check=True)
        for name in ("gridline.css", "GridLine-Regular-text.woff2",
                     "GridLine-Regular-symbols.woff2", "GridLine-Variable-text.woff2",
                     "GridLine-Variable-symbols.woff2", "GridLine-Webfonts.zip"):
            self.assertEqual((self.site / name).read_bytes(), (other / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
