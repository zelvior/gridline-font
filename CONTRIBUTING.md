# Contributing to GridLine

GridLine is an experimental display-font project designed and built solely by
Zelvior in Pakistan. Feedback and contributions are welcome; please do not
represent the current font as complete or production-ready. Check the
[quality plan](docs/quality-plan.md) and [family status](docs/family.md) before
starting substantial work.

## Report an issue

Use the repository issue templates. For a glyph problem, include the character
and code point, font file and version, application and operating system, and a
screenshot or short sample if possible. Do not attach confidential artwork or
fonts you do not have permission to share. For a web issue, include the browser,
viewport, URL, and reproduction steps.

## Develop locally

1. Use Python 3.11 or newer and install `requirements-dev.txt` in a virtual
   environment. See the [README](README.md#source-and-local-build).
2. Edit `sources/glyphs.json` for glyph geometry. Intentional corrections to
   traced contours that must survive retracing belong in
   `sources/refinements.json`. Understand the trace overwrite warning first.
3. Run `python scripts/sync_cdn.py` to rebuild the tracked CDN assets and
   family ZIP. Run `python -m unittest discover -s tests -v`.
4. For the fuller audit, install `requirements-qa.txt` and run
   `python scripts/check_fontbakery.py`. Known exceptions are documented; a
   green regression guard does not mean the typeface is production-ready.
5. For website work, run `npm ci` and `npm run test:site` with `CHROME_PATH`
   pointing to an installed Chromium or Chrome binary. CI tests desktop and
   mobile and uploads screenshots. Preview from a local HTTP server as
   described in [deployment](docs/deployment.md).
6. Describe the change, limitations, tests, and before/after visual evidence in
   the pull request. Keep generated files limited to the tracked distribution
   assets and avoid committing the ignored build directory.

## Licensing and attribution

Only submit material you have the right to contribute. The current project
license is [GPL-3.0](LICENSE), without a font exception; see the license before
submitting or redistributing. Credit third-party material accurately and do not
introduce assets whose license is incompatible. The owner has not decided on a
separate font license.
