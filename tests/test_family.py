import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from fontTools.ttLib import TTFont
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
                mark = shape(path, "x\u0304", {"smcp": True})
                self.assertEqual(mark[0][0], "X.sc")
                self.assertNotEqual(mark[1][2:], (0, 0))

    def test_formats_and_archive(self):
        for style in STYLES:
            ttf, otf = [TTFont(self.out / f"GridLine-{style}.{ext}") for ext in ("ttf", "otf")]
            self.assertEqual(ttf.getBestCmap(), otf.getBestCmap())
            self.assertEqual(ttf['hmtx'].metrics, otf['hmtx'].metrics)
            self.assertIn('CFF ', otf)
            self.assertEqual(shape(self.out / f"GridLine-{style}.ttf", "AVx\u0304"),
                             shape(self.out / f"GridLine-{style}.otf", "AVx\u0304"))
        with zipfile.ZipFile(self.out / "family.zip") as z:
            self.assertIsNone(z.testzip())
            expected = {f".{ext}/GridLine-{style}.{ext}" for ext in ("ttf", "otf") for style in STYLES}
            self.assertEqual(set(z.namelist()), expected | {".ttf/GridLine-Variable.ttf", "LICENSE.txt"})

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
            for name in ('A', 'x', 'A.sc', 'acutecomb'):
                for actual, expected in zip(instance['glyf'][name].coordinates, static['glyf'][name].coordinates):
                    self.assertAlmostEqual(actual[0], expected[0], delta=1)
                    self.assertAlmostEqual(actual[1], expected[1], delta=1)
                self.assertEqual(instance['hmtx'][name], static['hmtx'][name])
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
