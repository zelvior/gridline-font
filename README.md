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
need individually drawn outlines to match the reference more closely. Reviewed
vector corrections live in [`sources/refinements.json`](sources/refinements.json)
and survive retracing. See the [quality plan](docs/quality-plan.md) for what is
verified and what remains.

Requires Python 3.11 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python scripts/build_font.py --version 0.1.0
python scripts/build_webfonts.py
```

The output files are `build/GridLine-Regular.ttf` and
`build/GridLine-Regular.otf`. The web build creates `build/cdn/gridline.css`,
two WOFF2 subsets, and a self-hosting ZIP. The build directory is intentionally
untracked.
The build defaults to the committed `VERSION` file and deterministic timestamps;
set `SOURCE_DATE_EPOCH` to use a different reproducible timestamp. Version strings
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

## Web fonts and CDN

The small `cdn/` files are intentionally tracked so jsDelivr can serve them
from a **public commit or release tag** without GitHub Pages or release-asset
redirects. Replace `COMMIT_OR_TAG` with a published commit SHA or tag:

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/zelvior/gridline-font@COMMIT_OR_TAG/cdn/gridline.css">
```

```css
.brand { font-family: 'GridLine', sans-serif; }
```

Use a specific commit or version tag rather than a moving branch or `latest`.
A tag is available only after the release workflow creates it. Current commits
are **work in progress**, not a reviewed stable release.

The CSS uses `font-display: swap` and exact `unicode-range` declarations:
browsers load the WOFF2 text and/or symbol subset needed for the page, rather
than the full TTF or OTF. This is subset-based, not a separate download per
glyph. Letters and combining marks stay together so shaping works. Unsupported
characters fall back to another font; text using both groups can load both.
No JavaScript is required on consuming pages.

To update the tracked CDN assets after editing outlines or `VERSION`, run
`python scripts/sync_cdn.py` and commit the `cdn/` changes. Tests verify that the
checked-in files match a fresh build. A separate workflow fetches the
commit-pinned CDN files and checks their bytes, font MIME type, and cross-origin
headers after CDN changes are pushed. For self-hosting, serve the files in
`GridLine-Webfonts.zip` together and allow cross-origin requests for the WOFF2
files if your stylesheet is used from other origins. GitHub release attachments
are downloads, not a reliable CSS CDN: release asset redirects do not preserve
relative stylesheet URLs.

## GitHub Actions and releases

The build workflow runs on pushes and pull requests, tests both formats, and
uploads development fonts and web subsets as workflow artifacts. It does **not**
create a tag or publish a release.

To publish, update and commit `VERSION` and the synchronized CDN assets, then
run **Release font** from the Actions tab on the desired branch or commit and
enter the exact version in `VERSION` (for example, `0.1.0`). It tests and builds
the font, verifies the CDN assets, then creates tag `v0.1.0` at the selected
commit and a GitHub Release with the
consistently named TTF, OTF, webfont ZIP, and license attached. It refuses to reuse an
existing tag. The workflow needs `contents: write` and the repository's Actions
settings and tag protection rules must allow release creation. Run it only for
commits you intend to release; a release contains the current incomplete font.

## License

This repository currently uses [GPL-3.0](LICENSE). No font-specific license or
font exception has been chosen yet; decide on the intended licensing before
publishing or distributing the font broadly.
