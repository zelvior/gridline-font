#!/usr/bin/env python3
"""Package all currently implemented family styles into TTF and OTF folders."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("Regular", "Italic", "Condensed", "CondensedItalic", "Expanded", "ExpandedItalic")


def package(directory, output):
    files = [(directory / f"GridLine-{style}.{ext}", f".{ext}/GridLine-{style}.{ext}")
             for ext in ("ttf", "otf") for style in STYLES]
    files += [(directory / "GridLine-Variable.ttf", ".ttf/GridLine-Variable.ttf"),
              (ROOT / "LICENSE", "LICENSE.txt"),
              (ROOT / "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
              (ROOT / "LICENSES/GPL-3.0-previous.txt", "LICENSES/GPL-3.0-previous.txt")]
    missing = [str(path) for path, _ in files if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing family assets: " + ", ".join(missing))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, name in files:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    print(f"Built {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "build")
    parser.add_argument("--output", type=Path, default=ROOT / "build/GridLine-Family.zip")
    args = parser.parse_args()
    package(args.input, args.output)


if __name__ == "__main__":
    main()
