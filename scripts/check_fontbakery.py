#!/usr/bin/env python3
"""Run offline FontBakery checks, allowing only documented known findings.

The full JSON reports remain available in build/quality. A successful process
means there were no *unexpected* results; it does not mean production readiness.
"""
import json
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("Regular", "Italic", "Condensed", "CondensedItalic", "Expanded", "ExpandedItalic")
KNOWN_FAILURES = {("opentype.code_pages", "no-code-pages")}
# Extra Windows clipping headroom is intentional for stacked below-marks on
# descenders; the static glyph extrema alone do not include GPOS attachment.
KNOWN_UNIVERSAL_FAILURES = {("family.win_ascent_and_descent", "descent")}
KNOWN_UNIVERSAL_WARNINGS = {
    ("caps_vertically_centered", "vertical-metrics-not-centered"),
}


# FontBakery expects a closed crossbar/counter in these conventional A forms.
# Only the intentional, crossbar-free A counts are acceptable; never blanket
# allow contour_count, since other glyphs could genuinely regress.
UNBARRED_A_COUNTS = {
    ('A', 1, 2), ('Agrave', 2, 3), ('Aacute', 2, 3),
    ('Acircumflex', 2, 3), ('Atilde', 2, 3), ('Adieresis', 3, 4),
}


def is_unbarred_a_warning(message):
    if not isinstance(message, dict) or message.get('code') != 'contour-count':
        return False
    text = message.get('message')
    if not isinstance(text, str):
        return False
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith('- ')]
    if not lines:
        return False
    for line in lines:
        match = re.fullmatch(r'- Glyph name: (\S+)\s+Contours detected: (\d+)\s+Expected: (\d+)', line)
        if not match or (match[1], int(match[2]), int(match[3])) not in UNBARRED_A_COUNTS:
            return False
    return True


def main():
    directory = ROOT / "build/quality"
    directory.mkdir(parents=True, exist_ok=True)
    groups = [
        ("opentype-ttf", "opentype", [ROOT / f"build/GridLine-{s}.ttf" for s in STYLES]),
        ("opentype-otf", "opentype", [ROOT / f"build/GridLine-{s}.otf" for s in STYLES]),
        ("opentype-variable", "opentype", [ROOT / "build/GridLine-Variable.ttf"]),
        ("universal-regular", "universal", [ROOT / "build/GridLine-Regular.ttf"]),
    ]
    unexpected = []
    for name, profile, files in groups:
        if any(not path.is_file() for path in files):
            raise FileNotFoundError(f"Missing fonts for {name}; build the family first")
        report = directory / f"{name}.json"
        # Remove old report to avoid mistaking a failed invocation for success.
        report.unlink(missing_ok=True)
        cmd = ["fontbakery", f"check-{profile}", "--skip-network", "--no-progress", "--no-colors",
               "--json", str(report), "--loglevel", "FAIL", *map(str, files)]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode not in (0, 1) or not report.is_file():
            raise RuntimeError(f"FontBakery invocation failed ({result.returncode}):\n{result.stdout}")
        data = json.loads(report.read_text(encoding="utf-8"))
        counts = data.get("result", {})
        if counts.get("(not finished)", 0):
            raise RuntimeError(f"FontBakery did not finish {name}: {counts}")
        print(f"{name}: {counts}")
        for section in data["sections"]:
            for check in section["checks"]:
                for log in check["logs"]:
                    status = log["status"]
                    if status not in ("WARN", "FAIL", "ERROR", "FATAL"):
                        continue
                    message = log["message"]
                    code = message.get("code") if isinstance(message, dict) else None
                    finding = (check["module"], code)
                    known = ((status == "FAIL" and finding in KNOWN_FAILURES) or
                             (profile == "universal" and status == "WARN" and
                              (finding in KNOWN_UNIVERSAL_WARNINGS or
                               (finding == ("contour_count", "contour-count") and
                                is_unbarred_a_warning(message)))) or
                             (profile == "universal" and status == "FAIL" and
                              finding in KNOWN_UNIVERSAL_FAILURES))
                    if not known:
                        unexpected.append((name, status, check.get("filename"), finding, message))
    if unexpected:
        for finding in unexpected:
            print(f"Unexpected: {finding}", file=sys.stderr)
        return 1
    print("No unexpected FontBakery findings. Known failures and warnings remain; see JSON reports and docs/quality-plan.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
