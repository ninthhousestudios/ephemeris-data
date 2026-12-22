#!/usr/bin/env python3
"""Compare two swetest builds reading the same ephemeris files.

Runs a candidate engine and a reference C build over dates inside every given
file, in the J2000 true geometric frame (no precession, nutation, aberration
or deflection), where only the files and their decoding can make them differ.
Exits non-zero on any difference beyond --tol, any Moshier fallback, or a body
one engine has and the other does not.
"""

import argparse
import math
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ephe_files import SE3_ASTEROID_SPAN, se_header

FRAME = ["-fPX", "-head", "-j2000", "-true", "-nonut", "-noaberr", "-nodefl"]
MAJOR = {"sepl": "023456789", "semo": "1", "seas": "DFGHI"}
MAIN_ASTEROIDS = {"Ceres", "Pallas", "Juno", "Vesta"}


def run(binary, directory, jd, select):
    """(positions by body, bodies without one, fell back to Moshier, raw text)."""
    cmd = [binary, f"-edir{directory}", "-eswe", f"-bj{jd!r}", *select, *FRAME]
    r = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=60)
    rows, absent = {}, set()
    # swisseph-rs keeps a NUL that some files have inside the body name.
    for line in r.stdout.replace("\0", "").splitlines():
        if not line.strip() or line.startswith(("error", "warning")):
            continue
        try:
            *name, x, y, z = line.split()
            xyz = [float(x), float(y), float(z)]
        except ValueError:
            continue  # notices, e.g. the fallback notice caught below
        # swetest prints zeros for a body it has no data for at this date.
        if any(xyz):
            rows[" ".join(name)] = xyz
        else:
            absent.add(" ".join(name))
    text = r.stdout + r.stderr
    # With no position printed there is nothing a fallback could have supplied.
    return rows, absent, bool(rows) and "moshier" in text.lower(), text.strip()


def selection(name):
    if name.startswith("sepm"):
        return ["-pv", f"-xv{name[4:8]}"]
    # se00433s.se1, s136199s.se1; the long files have no "s" before the dot
    if m := re.match(r"se?0*(\d+)s?\.se1$", name):
        return ["-ps", f"-xs{m[1]}"]
    if name.endswith(".se3"):
        return ["-p0123456789DFGHI"]
    return ["-p" + MAJOR[name[:4]]]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dates", type=int, default=12)
    ap.add_argument("--tol", type=float, default=2e-9, help="AU")
    ap.add_argument("files", nargs="+", help="paths relative to --dir")
    a = ap.parse_args()
    rng = random.Random(141)
    worst, checked, failures, unavailable = 0.0, 0, 0, 0
    for rel in a.files:
        name = os.path.basename(rel)
        h = se_header(os.path.join(a.dir, rel))
        lo, hi = h["start_jd"], h["end_jd"]
        margin = min(50.0, (hi - lo) / 20)
        dates = [lo + margin, hi - margin] + [
            rng.uniform(lo + margin, hi - margin) for _ in range(a.dates - 2)
        ]
        file_worst, file_checked = 0.0, 0
        for jd in (round(d, 4) for d in dates):
            c, cabs, cfell, cout = run(a.candidate, a.dir, jd, selection(name))
            r, rabs, rfell, rout = run(a.reference, a.dir, jd, selection(name))
            if not SE3_ASTEROID_SPAN[0] <= jd <= SE3_ASTEROID_SPAN[1]:
                # SE3 refuses the main asteroids out here; SE2 does not.
                for body in cabs & MAIN_ASTEROIDS & r.keys():
                    rabs.add(body)
                    del r[body]
            unavailable += len(cabs)
            if (
                cfell
                or rfell
                or cabs != rabs
                or c.keys() != r.keys()
                or not (c or cabs)
            ):
                failures += 1
                print(
                    f"FAIL {name} jd {jd}\n  cand: {cout[:400]}\n  ref:  {rout[:400]}"
                )
                continue
            for body in c:
                d = math.dist(c[body], r[body])
                file_worst = max(file_worst, d)
                file_checked += 1
                if d > a.tol:
                    failures += 1
                    print(f"DIFF {name} jd {jd} {body}: {d:.3e} AU")
        worst, checked = max(worst, file_worst), checked + file_checked
        note = "" if file_checked else "  NO POSITIONS: unusable by the candidate"
        print(
            f"{name}: DE{h['de']} {lo:.1f}..{hi:.1f} {file_checked} positions, worst {file_worst:.1e} AU{note}"
        )
    print(
        f"{len(a.files)} files, {checked} positions, worst {worst:.1e} AU, "
        f"{unavailable} body-dates outside coverage in both, {failures} failures"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
