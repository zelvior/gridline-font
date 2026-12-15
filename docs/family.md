# Family and web usage

GridLine is experimental. The reference-derived regular design and all derived
styles need glyph-by-glyph and cross-platform visual review. See
[quality-plan.md](quality-plan.md). This document describes what the build
actually produces, not a promise of an eventual finished family.

## Files

Run the build commands in the [README](../README.md). `GridLine-Family.zip`
contains `.ttf/` and `.otf/` directories (dot-prefixed folders can be hidden in
file managers), plus `LICENSE.txt`, third-party notices and the previous GPL text. Each contains Regular, Italic, Condensed,
CondensedItalic, Expanded and ExpandedItalic. `.ttf/` additionally contains
`GridLine-Variable.ttf`; a variable OTF is **not** available. Each static OTF
uses CFF outlines; static TTFs use glyf outlines. The variable is a glyf TTF.

The base is the traced regular source. Widths are simple horizontal transforms,
and "Italic" is a 12-degree mathematical oblique, not individually designed
italic glyphs. The original lowercase was already slanted in places, so its
resulting angle is not uniform. These styles need corrections for stroke
contrast, spacing, collisions, and legibility. Static and variable styles share
the same glyph coverage and provisional layout features as regular.

`wdth` ranges from 75 to 125 (default 100); `slnt` ranges from -12 to 0
(default 0). The variable masters transform both contours and positioning
anchors/kerning; they are not hand-drawn. The variable build tests endpoints and
selected shaping. It does not implement `wght` or a CFF2 variable font.

**Not yet implemented:** Thin/Hairline, Light, Medium, Semi-Bold, Bold, Bold
Italic, Extra-Bold and Black. Meaningful interpolation requires independently
reviewed, compatible weight masters; this project does not provide them. Some
applications may synthesize bold or italics automatically; that is an
application effect, not a supplied GridLine face.

## Small caps and text decorations

The OpenType `smcp` feature changes eligible lowercase letters to scaled capital
outlines. `c2sc` does the same to eligible uppercase letters. They are provisional
and apply to supported uppercase/lowercase pairs, not every Unicode character.
For a desktop application, enable the relevant OpenType small-caps feature where
supported; simply typing uppercase is not equivalent. On the web:

```css
.small-caps { font-feature-settings: 'smcp' 1, 'c2sc' 1; }
/* Or font-variant-caps: all-small-caps where supported. */
.underline { text-decoration-line: underline; }
.strike { text-decoration-line: line-through; }
```

Underline and strikethrough are renderer-provided decorations, not baked-in
outlines or separate installed fonts. They are not suitable substitutes if an
application explicitly requires permanent lines in the glyph outlines.

## Figures and numeric alignment

The figures are scaled to the common cap height. Proportional digits are the
normal default. Enable the OpenType `tnum` feature for equal-width digits in
columns, prices or clocks, for example:

```css
.numbers { font-variant-numeric: tabular-nums; }
/* Or font-feature-settings: 'tnum' 1; */
```

Tabular figures use the same drawn outlines with additional side spacing;
punctuation is not tabular. Browser and application OpenType support varies.
Check the result in your target environment.

## CDN and self-hosting

The single `cdn/gridline.css` stylesheet contains the `GridLine` regular face
and `GridLine Variable` face, each divided into exact Unicode-range text and
symbol subsets. Static italic/width effects are available through the variable
face's axes; static desktop OTF/TTF files are not individually served by the
stylesheet. For jsDelivr, githack, or the GitHub Pages copy, follow the
[README CDN instructions](../README.md#web-fonts-and-cdn). Do not use the
placeholder literally. To self-host, extract `GridLine-Webfonts.zip` and serve
its CSS and WOFF2 files from the same directory; allow cross-origin requests if
necessary.

```css
.normal { font-family: 'GridLine', sans-serif; }
.condensed { font-family: 'GridLine Variable', sans-serif;
             font-variation-settings: 'wdth' 75, 'slnt' 0; }
.expanded-oblique { font-family: 'GridLine Variable', sans-serif;
                    font-variation-settings: 'wdth' 125, 'slnt' -12; }
```

Only the required subsets and face are requested by a compatible browser;
unsupported characters fall back to another font. `font-variation-settings`
requires variable-font support. It does not create unsupported weight styles.
The variable subset is larger than regular; choose regular if its single style
is enough. CDN verification checks pinned bytes, MIME and CORS after pushes;
it does not prove layout quality in every browser.

## Manual proof

After building, serve the repository locally (see the README) and open
`docs/family-proof.html`. It lets reviewers edit the sample, inspect each static
face and variable width/slant, toggle small caps, tabular numbers and decorations, and print a
proof. Verify font loading and inspect at different sizes and in target apps;
the proof is a review aid, not an automated quality certification.

## License

The current Zelvior Labs-controlled materials are offered under
[ZLL-1.0](../LICENSE): personal use is free with attribution; commercial use,
modification, and redistribution require prior written authorization. Authorized
commercial exploitation is subject to a 25% gross revenue royalty. CDN use is subject to
the applicable license. Earlier GPL grants and third-party terms are not
revoked; see [licensing](licensing.md).
