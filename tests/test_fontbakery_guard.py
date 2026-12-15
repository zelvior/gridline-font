"""Ensure the deliberate open-A exception does not hide other warnings."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_fontbakery import is_unbarred_a_warning


class FontBakeryGuardTests(unittest.TestCase):
    def test_only_known_open_a_contour_findings_are_allowed(self):
        message = {'code': 'contour-count', 'message': (
            'The following glyphs do not have the recommended number of contours:\n'
            '\t- Glyph name: A\tContours detected: 1\tExpected: 2\n'
            '\t- Glyph name: Aacute\tContours detected: 2\tExpected: 3\n')}
        self.assertTrue(is_unbarred_a_warning(message))
        for extra in ('\t- Glyph name: B\tContours detected: 1\tExpected: 3\n',
                      '\t- Glyph name: A\tContours detected: 0\tExpected: 2\n',
                      '\t- Unknown additional finding\n'):
            self.assertFalse(is_unbarred_a_warning({**message, 'message': message['message'] + extra}))
        self.assertFalse(is_unbarred_a_warning({'code': 'other', 'message': message['message']}))
        self.assertFalse(is_unbarred_a_warning({'code': 'contour-count', 'message': 'No details'}))


if __name__ == '__main__':
    unittest.main()
