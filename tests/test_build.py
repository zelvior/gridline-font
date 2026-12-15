import hashlib
import json
import os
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
SOURCE_CHARS = set(json.loads((ROOT / "sources" / "glyphs.json").read_text(encoding="utf-8"))["glyphs"])
SPECIMEN = json.loads((ROOT / "sources" / "specimen-coverage.json").read_text(encoding="utf-8"))
EXPECTED = SOURCE_CHARS | {" ", "\u00a0"}
REQUIRED = set(string.ascii_letters + string.digits + string.punctuation + " ") | set(
    "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØŒÙÚÛÜÝŸŠŽ"
    "àáâãäåæçèéêëìíîïñòóôõöøœùúûüýÿšžß"
    "×÷±≠≈≤≥°€£¥¢←→↑↓↔∞∑√Δπµ…–—“”«»†‡§¶∫Π∂Ωμ∓∝∅∇⊕⊗⊙◇↕©®™•"
    "♥♦◆♠♣‰′″·‖△⌜⌝⌞⌟⌈⌉⌊⌋↖↗↘↙≡≃⋅∘β"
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
                self.assertEqual(font["name"].getDebugName(5), "Version 1.2.3")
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
                        self.assertEqual(font["hmtx"][name][0], 350)
                    else:
                        self.assertIsNotNone(pen.bounds, name)
                        advance, left_side_bearing = font["hmtx"][name]
                        if unicodedata.category(chr(char)).startswith("M"):
                            self.assertEqual(advance, 0, name)
                        else:
                            self.assertGreater(advance, 0, name)
                        self.assertAlmostEqual(left_side_bearing, pen.bounds[0], delta=1)
                        self.assertGreaterEqual(pen.bounds[1], -font["OS/2"].usWinDescent)
                        self.assertLessEqual(pen.bounds[3], font["OS/2"].usWinAscent)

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
                                 sum(p.x_advance for p in kerned), 90)
                # Accented forms inherit their base letter's kerning. Test both
                # precomposed and decomposed inputs, as well as either side.
                for text, adjustment in (("ÁV", 90), ("A\u0301V", 90),
                                         ("Tö", 75), ("Ýa", 60)):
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
                # The mark's fallback outline is already above the baseline;
                # GPOS raises it further to clear the cap's apex.
                self.assertGreater(positions[1].y_offset, 0)
                self.assertEqual(positions[1].x_offset, 0)

    def test_stacked_mark_positioning(self):
        from fontTools.pens.boundsPen import BoundsPen

        for ext in ("ttf", "otf"):
            path = self.output / f"GridLine-Regular.{ext}"
            font = hb.Font(hb.Face(path.read_bytes()))
            with TTFont(path) as ttfont:
                glyph_set = ttfont.getGlyphSet()
                for text, above in (("x\u0301\u0304", True),
                                    ("x\u0327\u0327", False)):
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
                            self.assertLess(boxes[1][1], boxes[0][1])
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
                        self.assertEqual(font["name"].getDebugName(5), f"Version {version}")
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
