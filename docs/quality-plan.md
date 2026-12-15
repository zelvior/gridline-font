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
  accents, and stacked marks. Web subsets are checked for exact coverage,
  matching shaping, and repeatable WOFF2 output.
- The `A`, `B`, `C`, `O`, and `0` outlines have initial manual geometric
  refinements recorded in `sources/refinements.json`. They are reapplied after
  retracing; all other traces still need individual review.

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
4. Decide on the intended font license. The current repository license is
   GPL-3.0 without a font exception; changing it requires the owner's decision.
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
