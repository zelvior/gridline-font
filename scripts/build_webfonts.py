#!/usr/bin/env python3
"""Build static, Unicode-range WOFF2 subsets for cross-origin font hosting."""
import argparse
import os
from pathlib import Path
import unicodedata
import zipfile

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]


def text_group(codepoint):
    """Keep letters and combining marks together so shaping works across them."""
    category = unicodedata.category(chr(codepoint))
    return (category.startswith(("L", "M")) or codepoint <= 0x024F or
            0x2000 <= codepoint <= 0x206F or 0x20A0 <= codepoint <= 0x20CF or
            codepoint == 0x2122)


def unicode_range(codepoints):
    """Return compact, exact CSS ranges: do not claim unsupported characters."""
    values = sorted(codepoints)
    spans = []
    start = end = values[0]
    for code in values[1:]:
        if code == end + 1:
            end = code
        else:
            spans.append((start, end))
            start = end = code
    spans.append((start, end))
    return ", ".join(f"U+{a:04X}" if a == b else f"U+{a:04X}-{b:04X}"
                     for a, b in spans)


def build(source, destination, variable_source=None):
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    destination.mkdir(parents=True, exist_ok=True)
    with TTFont(source, recalcTimestamp=False) as font:
        codepoints = set(font.getBestCmap())
    groups = {
        "text": {cp for cp in codepoints if text_group(cp)},
        "symbols": {cp for cp in codepoints if not text_group(cp)},
    }
    if any(not chars for chars in groups.values()):
        raise ValueError("Both text and symbols subsets must have mapped characters")
    faces = []
    filenames = []
    for name, chars in groups.items():
        filename = f"GridLine-Regular-{name}.woff2"
        options = subset.Options()
        options.layout_features = ["*"]
        options.name_IDs = ["*"]
        options.name_languages = ["*"]
        options.notdef_outline = True
        with TTFont(source, recalcTimestamp=False) as font:
            subsetter = subset.Subsetter(options=options)
            subsetter.populate(unicodes=chars)
            subsetter.subset(font)
            font.flavor = "woff2"
            font.save(destination / filename)
        filenames.append(filename)
        faces.append("\n".join([
            "@font-face {",
            "  font-family: 'GridLine';",
            "  font-style: normal;",
            "  font-weight: 400;",
            "  font-display: swap;",
            f"  src: url('./{filename}') format('woff2');",
            f"  unicode-range: {unicode_range(chars)};",
            "}",
        ]))
    if variable_source:
        for name, chars in groups.items():
            filename = f"GridLine-Variable-{name}.woff2"
            options = subset.Options()
            options.layout_features = ["*"]
            options.name_IDs = ["*"]
            options.name_languages = ["*"]
            options.notdef_outline = True
            with TTFont(variable_source, recalcTimestamp=False) as font:
                subsetter = subset.Subsetter(options=options)
                subsetter.populate(unicodes=chars)
                subsetter.subset(font)
                font.flavor = "woff2"
                font.save(destination / filename)
            filenames.append(filename)
            for style in ("normal", "oblique 0deg 12deg"):
                faces.append("\n".join([
                    "@font-face {",
                    "  font-family: 'GridLine Variable';",
                    f"  font-style: {style};",
                    "  font-weight: 400;",
                    "  font-stretch: 75% 125%;",
                    "  font-display: swap;",
                    f"  src: url('./{filename}') format('woff2');",
                    f"  unicode-range: {unicode_range(chars)};",
                    "}",
                ]))
    (destination / "gridline.css").write_text(
        "/* GridLine web fonts. See LICENSE.txt. */\n" + "\n\n".join(faces) + "\n",
        encoding="utf-8")
    (destination / "LICENSE.txt").write_bytes((ROOT / "LICENSE").read_bytes())
    (destination / "THIRD_PARTY_NOTICES.md").write_bytes((ROOT / "THIRD_PARTY_NOTICES.md").read_bytes())
    (destination / "LICENSES").mkdir(exist_ok=True)
    (destination / "LICENSES/GPL-3.0-previous.txt").write_bytes(
        (ROOT / "LICENSES/GPL-3.0-previous.txt").read_bytes())
    (destination / "index.html").write_text('''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GridLine web font</title><link rel="stylesheet" href="gridline.css">
<style>body{background:#080d09;color:#edf9ef;font:16px system-ui;max-width:900px;margin:4rem auto;padding:0 1.5rem;line-height:1.6}h1,.sample{font-family:GridLine,sans-serif}h1{font-size:3rem;color:#00ed76}.sample{font-size:1.6rem}code{overflow-wrap:anywhere;color:#7fffb0}a{color:#7fffb0}</style></head>
<body><h1>GridLine</h1><p>A work-in-progress tech-inspired display font.</p>
<p class="sample">ABCDEFGHIJKLMNOPQRSTUVWXYZ<br>abcdefghijklmnopqrstuvwxyz<br>0123456789 &amp; ∞</p>
<p>Add this stylesheet to your page, then use <code>font-family: GridLine, sans-serif</code>.</p>
<pre><code id="snippet">&lt;link rel="stylesheet" href="gridline.css"&gt;</code></pre>
<p>Characters load in two WOFF2 subsets; a page downloads only the subsets its text needs. Unsupported characters use a fallback font. This is a rolling, work-in-progress build.</p>
<p>Personal use is free with attribution under <a href="LICENSE.txt">ZLL-1.0</a>.
Commercial use, modification, and redistribution require prior written authorization. Authorized commercial exploitation is subject to a 25% gross revenue royalty. Earlier grants and third-party terms may still apply; see <a href="THIRD_PARTY_NOTICES.md">third-party notices</a>.</p>
<script>document.getElementById('snippet').textContent = '<link rel="stylesheet" href="' + new URL('gridline.css', location.href).href + '">';</script>
</body></html>''', encoding="utf-8")
    # The archive is intended for self-hosting; GitHub release asset redirect URLs
    # are not a stable relative-URL CDN for a stylesheet and its fonts.
    with zipfile.ZipFile(destination / "GridLine-Webfonts.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name in ["gridline.css", *filenames, "LICENSE.txt", "THIRD_PARTY_NOTICES.md",
                     "LICENSES/GPL-3.0-previous.txt"]:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, (destination / name).read_bytes())
    for name in filenames:
        print(f"Built {destination / name} ({(destination / name).stat().st_size} bytes)")
    print(f"Built {destination / 'gridline.css'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "build/GridLine-Regular.ttf")
    parser.add_argument("--output", type=Path, default=ROOT / "build/cdn")
    parser.add_argument("--variable", type=Path, help="Optional width/slant variable TTF")
    args = parser.parse_args()
    build(args.source, args.output, args.variable)


if __name__ == "__main__":
    main()
