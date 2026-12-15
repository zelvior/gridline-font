# GridLine quality plan

The reference is a low-resolution raster with some conflicting letterforms, so
tracing it is a starting point, not proof of a professional finish or an exact
match. In particular, its plain A and accented A have different crossbars.

## Checks in the build

- TTF and OTF are built reproducibly with matching bounds, areas, and metrics.
- Duplicate line segments are removed before export; important counters are
  checked for correct winding and the manually transcribed specimen coverage is
  checked against both font maps.
- Shaping tests exercise selected kerning pairs, composed and decomposed
  accents, and stacked marks. Contextual dotless i/j substitutions are tested
  with above and below combining marks. Web subsets are checked for exact
  coverage, matching shaping, and repeatable WOFF2 output.
- Every ASCII letter/digit and selected punctuation pair is checked for actual
  outline intersections in static styles and two intermediate variable
  instances. Passing this does not establish optically correct spacing.
- The `A`, `B`, `C`, `O`, and `0` outlines have initial manual refinements in
  `sources/refinements.json`, reapplied after retracing. Decomposable accented
  forms now use their base letter plus a shared mark; other traces still need
  individual review. Proportional spacing and shorter typographic line metrics
  reduce the former excessive padding and selection height.
- Figures are scaled uniformly to the common 620-unit cap height; proportional
  figures are the default, with a `tnum` alternate for equal-width digits.
  Static, variable and web subsets are checked for shaping and alignment.
- Capital A has no crossbar and is aligned to the common cap height;
  accented A forms and small caps use the same crossbar-free base. Slashed Ø/ø derive from the finished O/o shapes, with matching
  kerning classes and tested open counters;
  this deliberately resolves inconsistencies in the reference's separate traces.
- The C/D/E/F/G/H/I/J/K/L/M/N/S/T/U/V/W/X/Y/Z capitals and a/b/c/d/e/f/g/h/i/j/k/l/m/n/o/p/q/r/t/u/v/w/x/y/z lowercase have
  editable corrections for legibility, ascender height, dots or distorted traced
  strokes. D has a consistent open counter; J, L and Z now sit on the
  shared cap baseline rather than their uneven traced edges. K/M/V/W/X/Y
  have corrected joins and baseline alignment, with symmetric M/V/W/X/Y
  outlines; V mirrors the unbarred A and accented Y follows the updated Y.
  Lowercase a/c/e/m/n/r/u/y/z have cleaner counters, joins and baselines; h
  shares its shoulder with n while keeping an editable ascender. Accented
  variants follow their base shapes. B and Greek Β now have two counters;
  lowercase β has a distinct
  open lower bowl. P and R share a bowl; Q and Ø derive from the corrected O
  with independently editable tails or slash.
  The b/d/p/q/g bowls now derive from the final o contour with separate editable
  stems and descenders; ø continues to derive from o with a slash. Open counters
  and accented o forms are tested across the family. These are first-pass
  redraws, not a comprehensive type-design review.
- Selected punctuation, paired brackets, comparison signs, circled arithmetic
  symbols and the related Δ/△/∇ triangles have editable vector refinements.
  Their baselines, mirrored dimensions, dash hierarchy, math-sign widths and
  open counters are regression-tested. Multiplication and proportional signs
  now use the common math-sign width. Currency signs, percent/per-mille, hash
  and section signs have been redrawn; dollar and euro reuse final S/C contours.
  The infinity, empty-set, summation, radical and integral signs now have
  heavier, more consistent strokes, with open counters tested in font formats.
  They are interpretations, not original vector artwork, and the remaining
  symbols still need individual review.
- The larger Windows descent accommodates stacked below-marks on descenders,
  which extend beyond the glyph extrema inspected by FontBakery. It triggers a
  known `family.win_ascent_and_descent` failure; typographic metrics are shorter.
  Applications differ in their choice of line metrics, so verify clipping and
  selection boxes in target applications.

## Before calling the face finished

1. Review every outline at display and small sizes against the specimen. Remove
   raster artifacts, align baselines and diagonals, and refine stroke weights,
   counters, joins, and overshoots without erasing intentional details.
2. Review accented forms and symbols alongside the alphabet, resolving the
   reference's inconsistencies deliberately. Test the remaining glyphs for
   spacing collisions and build out kerning with representative words and pairs.
3. Test font installation and rendering in major desktop applications and
   browsers, including small-size rasterization and cross-origin web loading.
   The current builds are unhinted and have not had comprehensive cross-platform
   visual testing.
4. Review ZLL-1.0, third-party rights and the earlier GPL-3.0 grants with
   qualified counsel before commercial distribution. Reporting, payment timing,
   and the treatment of taxes, refunds, and bundled sales need clarification.
5. Review final coverage, naming, and release assets before publishing a stable
   version. A CDN URL pinned to a development commit is not a substitute for a
   reviewed release.

## Family-specific work still needed

- Draw and review compatible weight masters before claiming Thin through Black,
  Bold Italic, or a `wght` axis. The current transformations only change width
  and slant, not stroke weight.
- Correct transformed widths and obliques optically (the regular lowercase is
  already slanted in places), inspect counters and collisions, and review small
  caps individually rather than relying on scaled capitals.
- Test `smcp`/`c2sc`, variable axes, and static installation in target desktop
  apps and browsers; add a variable CFF2 OTF only when properly supported and
  tested. Automation verifies selected shaping, not comprehensive rendering.

## Automated audit and known findings

To reproduce the pinned FontBakery 1.1.0 audit offline after building all files:

```sh
python -m pip install -r requirements-qa.txt
python scripts/check_fontbakery.py
```

CI runs this regression guard and uploads four complete JSON reports. It checks
the OpenType profile for static TTFs, static OTFs and the variable TTF as
separate groups, plus the universal profile for Regular TTF. It fails on any
unexpected warning, failure, fatal error, unfinished run or tool error. **The
following known findings are explicitly allowed**, so a green CI run is not a
full FontBakery pass or a production-readiness certification:

- `opentype/code_pages` fails for all fonts. No legacy Windows code-page range
  is advertised because coverage is incomplete; setting a bit just to satisfy
  the check would claim coverage the font does not have. This can cause legacy
  applications to fall back to another font. Complete and verify coverage
  before choosing the correct bits.
- The Regular universal profile flags Windows descent as excessive compared
  with unpositioned glyph bounds. This extra clipping headroom accommodates
  tested stacked marks on descenders, which FontBakery's check cannot see.
- The Regular universal profile warns that A and several accented A forms have
  fewer contours than conventional crossbarred designs. This is intentional:
  the capital A is crossbar-free. The guard accepts only the documented A glyphs
  and counts, and rejects other contour-count findings. The math-sign width
  warning remains disallowed. Other glyphs still need visual review.

FontBakery does not determine aesthetic quality. The family still needs the
missing weight masters, optical and spacing corrections, complete coverage,
hinting/small-size review, browser and desktop tests, and licensing review.
The new TrueType prep table enables smart dropout control; it is **not** full
hinting. Validation records are development artifacts, not proof of release
quality. The release workflow creates prereleases until the project is ready
for an explicitly approved stable release.

For weight development, a preliminary geometric offset experiment was rejected:
even modest erosion closed the `a` and `q` counters in the current traced
outlines, and larger expansion merged details in several symbols. Static files
or a variable `wght` axis produced from those unreviewed offsets would not be
trustworthy. Actual compatible weight masters and their intermediate instances
must be designed, proofed and corrected before publishing those styles.
