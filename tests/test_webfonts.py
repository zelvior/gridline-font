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


def shape(path, text):
    # The bundled HarfBuzz may not have WOFF2 support; decompress with FontTools
    # first, then verify actual glyph names and positions, not just table presence.
    with TTFont(path, recalcTimestamp=False) as original:
        original.flavor = None
        buf = io.BytesIO()
        original.save(buf)
    data = buf.getvalue()
    with TTFont(io.BytesIO(data)) as font:
        hb_font = hb.Font(hb.Face(data))
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(hb_font, buffer)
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
        subprocess.run([sys.executable, str(ROOT / "scripts/build_webfonts.py"),
                        "--source", str(cls.full), "--output", str(cls.site)], check=True)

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
        self.assertEqual(len(faces), 2)
        for face, file, expected in zip(faces, (text, symbols), (text_set, symbol_set)):
            self.assertIn(file.name, face)
            self.assertIn("font-display: swap", face)
            self.assertEqual(parse_ranges(re.search(r"unicode-range:\s*([^;]+)", face)[1]), expected)
        with zipfile.ZipFile(self.site / "GridLine-Webfonts.zip") as archive:
            self.assertEqual(set(archive.namelist()),
                             {"gridline.css", text.name, symbols.name, "LICENSE.txt"})
            self.assertIsNone(archive.testzip())

    def test_subsets_preserve_shaping(self):
        text = self.site / "GridLine-Regular-text.woff2"
        symbols = self.site / "GridLine-Regular-symbols.woff2"
        for sample in ("AV", "ÁV", "A\u0301V", "x\u0301\u0304", "Tö", "μ"):
            with self.subTest(sample=sample):
                self.assertEqual(shape(self.full, sample), shape(text, sample))
        for sample in ("∞⊕", "♥♠♣♦"):
            with self.subTest(sample=sample):
                self.assertEqual(shape(self.full, sample), shape(symbols, sample))

    def test_committed_cdn_assets_are_current(self):
        # These small generated files are deliberately tracked so jsDelivr can
        # serve a public commit/tag without relying on GitHub release redirects.
        for name in ("gridline.css", "GridLine-Regular-text.woff2",
                     "GridLine-Regular-symbols.woff2", "LICENSE.txt"):
            with self.subTest(file=name):
                self.assertEqual((self.site / name).read_bytes(), (ROOT / "cdn" / name).read_bytes(),
                                 "Run python scripts/sync_cdn.py and commit the results")

    def test_web_build_is_reproducible(self):
        other = self.root / "second"
        subprocess.run([sys.executable, str(ROOT / "scripts/build_webfonts.py"),
                        "--source", str(self.full), "--output", str(other)], check=True)
        for name in ("gridline.css", "GridLine-Regular-text.woff2",
                     "GridLine-Regular-symbols.woff2", "GridLine-Webfonts.zip"):
            self.assertEqual((self.site / name).read_bytes(), (other / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
