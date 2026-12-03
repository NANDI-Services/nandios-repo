#!/usr/bin/env python3
"""Checks (or fixes) sha256sums of the local source files of every PKGBUILD.

A local source is one without "://" (a file next to the PKGBUILD). Editing it
without updating its checksum breaks the CI build ("did not pass the validity
check"), so run this before committing:

    python scripts/check-local-sums.py          # report mismatches, exit 1 if any
    python scripts/check-local-sums.py --fix    # rewrite the wrong checksums

Only plain 'source=(...)' / 'sha256sums=(...)' arrays of the same length are
checked; packages that build them with variables or per architecture, and
'SKIP' entries, are left alone.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "packages"
ARRAY = r"^{name}=\((.*?)\)"


def items(body):
    return re.findall(r"""["']([^"']*)["']""", body)


def check(pkgbuild, fix):
    text = pkgbuild.read_text(encoding="utf-8")
    src_m = re.search(ARRAY.format(name="source"), text, re.S | re.M)
    sum_m = re.search(ARRAY.format(name="sha256sums"), text, re.S | re.M)
    if not src_m or not sum_m:
        return 0
    sources, sums = items(src_m.group(1)), items(sum_m.group(1))
    if len(sources) != len(sums):
        return 0  # arrays built with variables or per-arch: not checked here
    bad = 0
    new_body = sum_m.group(1)
    for src, old in zip(sources, sums):
        name = src.split("::")[0] if "::" in src else src
        if "://" in src or old == "SKIP" or "$" in name or not (pkgbuild.parent / name).is_file():
            continue
        real = hashlib.sha256((pkgbuild.parent / name).read_bytes()).hexdigest()
        if real != old:
            bad += 1
            print(f"{pkgbuild.parent.name}: {name} has a stale checksum")
            new_body = new_body.replace(old, real, 1)
    if bad and fix:
        start, end = sum_m.span(1)
        pkgbuild.write_text(text[:start] + new_body + text[end:], encoding="utf-8", newline="\n")
        print(f"{pkgbuild.parent.name}: fixed")
    return bad


def main():
    fix = "--fix" in sys.argv
    bad = sum(check(p, fix) for p in sorted(ROOT.glob("*/PKGBUILD")))
    if bad and not fix:
        sys.exit(1)
    print("local source checksums OK" if not bad else f"{bad} checksum(s) fixed")


if __name__ == "__main__":
    main()
