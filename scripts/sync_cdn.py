#!/usr/bin/env python3
"""Regenerate the small Git-tracked jsDelivr files using the committed VERSION."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    for script in ("build_font.py", "build_webfonts.py"):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True)
    destination = ROOT / "cdn"
    destination.mkdir(exist_ok=True)
    for name in ("gridline.css", "GridLine-Regular-text.woff2",
                 "GridLine-Regular-symbols.woff2", "LICENSE.txt"):
        shutil.copyfile(ROOT / "build" / "cdn" / name, destination / name)
        print(f"Synced {destination / name}")


if __name__ == "__main__":
    main()
