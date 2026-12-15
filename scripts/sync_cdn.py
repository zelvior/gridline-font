#!/usr/bin/env python3
"""Regenerate tracked web subsets and the website family download."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    for script in ("build_font.py", "build_variable.py"):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/build_webfonts.py"),
                    "--variable", str(ROOT / "build/GridLine-Variable.ttf")], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/package_family.py")], check=True)
    downloads = ROOT / "downloads"
    downloads.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "build/GridLine-Family.zip", downloads / "GridLine-Family.zip")
    print(f"Synced {downloads / 'GridLine-Family.zip'}")
    destination = ROOT / "cdn"
    destination.mkdir(exist_ok=True)
    for name in ("gridline.css", "GridLine-Regular-text.woff2",
                 "GridLine-Regular-symbols.woff2", "GridLine-Variable-text.woff2",
                 "GridLine-Variable-symbols.woff2", "LICENSE.txt", "THIRD_PARTY_NOTICES.md",
                 "LICENSES/GPL-3.0-previous.txt"):
        (destination / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "build" / "cdn" / name, destination / name)
        print(f"Synced {destination / name}")


if __name__ == "__main__":
    main()
