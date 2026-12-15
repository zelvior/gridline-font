# GridLine

GridLine is a work-in-progress geometric, tech-inspired display font based on the
[provided specimen](docs/specimen-reference.png). The uppercase and lowercase
letters, numbers, the displayed diacritics, and many punctuation and technical
symbols have been traced from the raster reference; other glyphs are editable
interpretations. The image is low-resolution, so the outlines and spacing still
need visual review and refinement before this can be considered a finished match.

## Current coverage

The regular style includes **basic printable ASCII**, selected precomposed
Latin accented letters and ligatures, card suits, and selected typographic,
currency, mathematical, arrow, and technical-bracket symbols. The manually
transcribed [specimen coverage checklist](sources/specimen-coverage.json) is
checked in both built formats; ambiguous marks in the image may have other
interpretations. See [`sources/glyphs.json`](sources/glyphs.json) for the
editable characters, plus ordinary space and non-breaking space. The
plain A has no crossbar, and the plain lowercase leans forward. The specimen's
diacritics panel draws some forms differently (for example, accented A has a
crossbar); those differences are preserved in the traces.

There is OpenType positioning for nine combining marks, including basic
mark-to-mark stacking, and a set of kerning pairs covering supported
precomposed accented variants. Applications with OpenType shaping can position
these marks and use the pair adjustments; there is also a basic fallback
position for marks in simpler renderers. Full language coverage, comprehensive
kerning, additional styles, and a glyph-by-glyph visual match are not yet
implemented.
Unsupported characters may fall back to another font or display a missing-glyph
box. This is not yet a complete release of the full specimen.

## Source and local build

The editable source is [`sources/glyphs.json`](sources/glyphs.json): glyphs use
polylines, filled polygons, or closed contours in font units. The builder strokes
and unions those paths, applies individual advance widths where specified,
widens the glyphs, slants lowercase forms that have not already been traced, and
creates TrueType outlines and CFF OpenType outlines with FontTools. The basic
kerning and mark positioning rules live in `scripts/build_font.py`. This is
an initial construction method, not a final design constraint; some glyphs may
need individually drawn outlines to match the reference more closely.

Requires Python 3.11 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python scripts/build_font.py --version 0.1.0
```

The output files are `build/GridLine-Regular.ttf` and
`build/GridLine-Regular.otf`. The build directory is intentionally untracked.
The build defaults to version `0.1.0` and deterministic timestamps; set
`SOURCE_DATE_EPOCH` to use a different reproducible timestamp. Version strings
must be numeric `major.minor.patch`, without a `v` prefix. Major is limited to
32767 and minor and patch to 99. To preserve version ordering in OpenType's
fixed-point `head.fontRevision`, `1.2.3` is encoded as approximately `1.0203`;
the name table and release retain the full semantic version. For building
without running tests, `requirements.txt` contains only the build dependencies.

The trace can be regenerated with `python scripts/trace_reference.py` after
installing `requirements-trace.txt`. **Regenerating overwrites edits to the
alphabet, digits, traced diacritics, punctuation, and technical symbols**, as
well as the bases of other accented forms. The traced contours are committed in
the source, so ordinary builds do not need OpenCV.

### Preview

After building, run `python -m http.server 8000` from the repository root and
open `http://localhost:8000/docs/preview.html`. The page shows the built font,
a text input, and the mapped characters. When running a remote development
environment, use its forwarded port URL instead of localhost. Stop the server with
Ctrl+C when finished.

## GitHub Actions and releases

The build workflow runs on pushes and pull requests, tests both formats, and
uploads development fonts as a workflow artifact. It does **not** create a tag
or publish a release.

To publish, run **Release font** from the Actions tab on the desired branch or
commit and enter a new version such as `0.1.0`. It tests and builds the font,
then creates tag `v0.1.0` at the selected commit and a GitHub Release with the
consistently named TTF, OTF, and license attached. It refuses to reuse an
existing tag. The workflow needs `contents: write` and the repository's Actions
settings and tag protection rules must allow release creation. Run it only for
commits you intend to release; a release contains the current incomplete font.

## License

This repository currently uses [GPL-3.0](LICENSE). No font-specific license or
font exception has been chosen yet; decide on the intended licensing before
publishing or distributing the font broadly.
