# GridLine

[![DOI](https://zenodo.org/badge/github/1497971251.svg)](https://doi.org/10.5281/zenodo.25255984)

GridLine is a work-in-progress geometric, tech-inspired display font designed
and built solely by **Zelvior in Pakistan**, based on the
[provided specimen](docs/specimen-reference.png). The uppercase and lowercase
letters, numbers, the displayed diacritics, and many punctuation and technical
symbols have been traced from the raster reference; other glyphs are editable
interpretations. The image is low-resolution, so the outlines and spacing still
need visual review and refinement before this can be considered a finished match.

## Website and download

The promotional website is configured for GitHub Pages at
[zelvior.github.io/gridline-font](https://zelvior.github.io/gridline-font/).
It becomes available when these files are merged into the `main` branch and
GitHub Pages finishes deploying. Try the typeface, explore the available
styles and delivery options, or download the
[development family ZIP](downloads/GridLine-Family.zip). The font is still
experimental; see its current status below.

## Current coverage

The regular style includes **basic printable ASCII**, selected precomposed
Latin accented letters and ligatures, card suits, and selected typographic,
currency, mathematical, arrow, and technical-bracket symbols. The manually
transcribed [specimen coverage checklist](sources/specimen-coverage.json) is
checked in both built formats; ambiguous marks in the image may have other
interpretations. See [`sources/glyphs.json`](sources/glyphs.json) for the
editable characters, plus ordinary space and non-breaking space. The plain
lowercase leans forward. The reference draws plain and accented A differently;
the current font deliberately gives A a crossbar and builds accented forms
from the refined base and shared marks. These interpretations are not an exact
reproduction of the specimen.

There is OpenType positioning for nine combining marks, including basic
mark-to-mark stacking, and a set of kerning pairs covering supported
precomposed accented variants. Applications with OpenType shaping can position
these marks and use the pair adjustments; there is also a basic fallback
position for marks in simpler renderers. Full language coverage, comprehensive
kerning, a complete weight family, and a glyph-by-glyph visual match are not yet
implemented.
Unsupported characters may fall back to another font or display a missing-glyph
box. This is not yet a complete release of the full specimen.

## Family status

This is an **incomplete, experimental family**, not a production-ready typeface.
The following are built now:

| Style | TTF | CFF OTF | Notes |
| --- | --- | --- | --- |
| Regular | yes | yes | Reference-derived base |
| Italic | yes | yes | Mechanically slanted (oblique), not a separately drawn italic |
| Condensed / Expanded | yes | yes | 75% / 125% horizontal scaling |
| Condensed Italic / Expanded Italic | yes | yes | Combined width and oblique transforms |
| Variable | yes | no | Continuous `wdth` 75–125 and `slnt` −12–0; **no weight axis** |
| Small caps | OpenType feature | OpenType feature | Provisional scaled capitals, not separate fonts |
| Tabular figures | OpenType feature | OpenType feature | Equal-width digits through `tnum` |

Thin/Hairline, Light, Medium, Semi-Bold, Bold, Bold Italic, Extra-Bold and Black
are **not implemented**. They need individually drawn, interpolation-compatible
masters and visual review; changing a filename or stretching outlines would not
produce reliable weights. The variable font only covers width and slant, and is
TTF/OpenType glyf, not a variable CFF2 OTF. Some applications lack support for
variable fonts or small-cap features; use a static style where needed.

Small caps use `smcp` (lowercase to small caps) and `c2sc` (capitals to small
caps) for supported letter pairs. The preliminary shapes are mechanically
scaled rather than optically corrected, and substitutions are limited to the
characters with corresponding uppercase/lowercase outlines. Underline and
strikethrough are **text decorations**, not separate font files; use your
application's underline/strikethrough controls or CSS below. The font does not
bake lines into glyphs, so a line can extend across word spacing.
Figures are proportional by default. Enable `tnum` for equal-width digits; it
does not make punctuation tabular. See [family and usage details](docs/family.md)
for implementation and limitations.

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
python scripts/build_font.py --version 0.1.3
python scripts/build_variable.py
python scripts/package_family.py
python scripts/build_webfonts.py --variable build/GridLine-Variable.ttf
```

The family ZIP is `build/GridLine-Family.zip`, containing `.ttf/` and `.otf/`
folders and the license. The variable font is in `.ttf/` only; folders beginning
with a dot may be hidden by your file manager. Individual files are also in
`build/`. The web build creates `build/cdn/gridline.css`, regular and variable
WOFF2 subsets, and a self-hosting ZIP. The build directory is intentionally
untracked.
The build defaults to the committed `VERSION` file and deterministic timestamps;
set `SOURCE_DATE_EPOCH` to use a different reproducible timestamp. Version strings
must be numeric `major.minor.patch`, without a `v` prefix. Major is limited to
32767 and minor and patch to 99. To preserve version ordering in OpenType's
fixed-point `head.fontRevision`, `1.2.3` is encoded as approximately `1.0203`. Name ID 5 starts with
the matching numeric revision (`Version 1.0203; release 1.2.3`) and retains
the semantic release version after the semicolon. For building
without running tests, `requirements.txt` contains only the build dependencies.

The trace can be regenerated with `python scripts/trace_reference.py` after
installing `requirements-trace.txt`. **Regenerating overwrites direct edits to
traced outlines**; corrections stored in `sources/refinements.json` are reapplied,
and documented related contours are synchronized. The traced contours are
committed in the source, so ordinary builds do not need OpenCV.

### Preview

After building, run `python -m http.server 8000` from the repository root and
open `http://localhost:8000/docs/preview.html`. The page shows the built font,
a text input, and the mapped characters. When running a remote development
environment, use its forwarded port URL instead of localhost. Stop the server with
Ctrl+C when finished. Open `docs/family-proof.html` from the same server for
an editable, printable proof of each built style, variable axes, small caps,
tabular numbers and decorations. Review it manually; it does not certify visual quality.

## Web fonts and CDN

The `cdn/` assets are tracked for multiple delivery routes. Choose **one**
stylesheet, not all of them. jsDelivr and githack can serve an immutable
public commit SHA or release tag without release-asset redirects. Replace
`COMMIT_OR_TAG` with a published commit SHA or tag:

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/zelvior/gridline-font@COMMIT_OR_TAG/cdn/gridline.css">
```

Or use githack's production CDN, also pinned to a full commit SHA:

```html
<link rel="stylesheet" href="https://rawcdn.githack.com/zelvior/gridline-font/COMMIT_OR_TAG/cdn/gridline.css">
```

After this PR is merged and Pages has deployed, the repository's GitHub Pages
copy will also be available at:

```html
<link rel="stylesheet" href="https://zelvior.github.io/gridline-font/cdn/gridline.css">
```

Pages follows `main` and is **not** immutable or commit-pinned. Its deployment
and CORS availability should be checked before relying on cross-origin use.
Provider outages, caching, limits and policies are outside this repository's
control; self-hosting remains an option. CDN availability does not grant rights beyond
the applicable license; commercial use, modification and redistribution need
authorization under ZLL-1.0. The website's CDN examples use an
existing development commit, not a stable release.

```css
.brand { font-family: 'GridLine', sans-serif; }
/* Experimental width/slant variable face; values use registered OpenType axes. */
.wide { font-family: 'GridLine Variable', sans-serif;
        font-variation-settings: 'wdth' 125, 'slnt' -12; }
.small-caps { font-feature-settings: 'smcp' 1, 'c2sc' 1; }
.tabular { font-variant-numeric: tabular-nums; }
.underlined { text-decoration-line: underline; }
.struck { text-decoration-line: line-through; }
```

Use a specific commit or version tag rather than a moving branch or `latest`.
A tag is available only after the release workflow creates it. Current commits
are **work in progress**, not a reviewed stable release.

The CSS uses `font-display: swap` and exact `unicode-range` declarations:
browsers load the WOFF2 text and/or symbol subset needed for the page, rather
than the full TTF or OTF. The variable subsets cover the available condensed,
expanded, and oblique combinations; select `GridLine Variable` explicitly. This is subset-based, not a separate download per
glyph. Letters and combining marks stay together so shaping works. Unsupported
characters fall back to another font; text using both groups can load both.
No JavaScript is required on consuming pages.

To update the tracked CDN assets and website download after editing outlines or
`VERSION`, run `python scripts/sync_cdn.py` and commit the `cdn/` and
`downloads/` changes. Tests verify that the
checked-in files match a fresh build. A separate workflow fetches the
commit-pinned files on jsDelivr and githack and checks their bytes, font MIME
type, and cross-origin headers after CDN changes are pushed. For self-hosting, serve the files in
`GridLine-Webfonts.zip` together and allow cross-origin requests for the WOFF2
files if your stylesheet is used from other origins. GitHub release attachments
are downloads, not a reliable CSS CDN: release asset redirects do not preserve
relative stylesheet URLs.

See [deployment and discovery](docs/deployment.md) for GitHub Pages, CDN
verification, structured data, and the limits of search indexing.

## GitHub Actions and releases

The build workflow runs on pushes and pull requests, tests both formats, and
uploads development fonts, web subsets, and FontBakery JSON quality reports as
workflow artifacts. Some documented findings are allowed as a regression baseline;
a passing workflow does not mean the font is production-ready. It does **not**
create a tag or publish a release.

To publish, update and commit `VERSION` and the synchronized CDN assets, then
run **Release font** from the Actions tab on the desired branch or commit and
enter the exact version in `VERSION` (for example, `0.1.3`). It tests and builds
the font, verifies the CDN assets, then creates tag `v0.1.3` at the selected
commit and a GitHub **prerelease** with the
family ZIP, webfont ZIP, and license attached. The family ZIP contains only
the currently implemented styles listed above. It refuses to reuse an
existing tag. The workflow needs `contents: write` and the repository's Actions
settings and tag protection rules must allow release creation. Run it only for
commits you intend to release; a release contains the current incomplete font.

## Contributing and sharing

Feedback and contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md)
and the issue templates. The optional [launch kit](docs/launch-kit.md) contains
accurate project descriptions and a post-deployment checklist.

## License

GridLine was designed and built solely by **Zelvior** in Pakistan.
Copyright © 2026 Zelvior Labs. All rights reserved. Zelvior Labs-controlled
material in this version is offered under the unmodified
[Zelvior Labs Unified License v1.0 (ZLL-1.0)](LICENSE). Private,
non-commercial personal use is free with the required attribution. Commercial
use, modification, redistribution, and sublicensing require prior explicit
written authorization. The license requires a **25% total gross revenue**
royalty for authorized commercial use, commercial redistribution or other
authorized commercial exploitation, including revenue from products or
services incorporating the Work. Payment schedules, reporting and audit terms
are defined in the written authorization. Read the full license before use.

Third-party components retain their own licenses. Earlier public versions were
available under GPL-3.0, and rights already granted under that license are not
revoked. See [licensing details](docs/licensing.md), the preserved
[previous GPL-3.0 text](LICENSES/GPL-3.0-previous.txt), and
[third-party notices](THIRD_PARTY_NOTICES.md). Confirm rights and obtain any
necessary authorization before commercial use or redistribution.
