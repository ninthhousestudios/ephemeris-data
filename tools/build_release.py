#!/usr/bin/env python3
"""Build manifest.json and stage the files a release has to upload.

    tools/build_release.py --tag v2026.12.16 --revision 2026121601 \\
        --previous manifest.json SOURCE_DIR...

Every .se1/.se3 file and asteroid_data.zip found in the source directories is
published, plus the sefstars.txt tracked in this repo (copies of it in the source
directories are ignored) and the third-party entries of external.json. A file
whose sha256 is unchanged since --previous keeps its old URL, so a release only
uploads what changed. Writes ./manifest.json and fills ./dist/<tag>/ for
`gh release create`.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ephe_files import SE3_ASTEROID_SPAN, jd_year, se_header

REPO = "ninthhousestudios/ephemeris-data"
CHUNK = re.compile(r"^(sepl|semo|seas)(_|m)(\d{2,3})\.se([13])$")
SATELLITE = re.compile(r"^sepm(9\d{3})\.se1$")
ASTEROID = re.compile(r"^se?(\d{5,6})s\.se1$")
# Published under fixed names. They cover no years: startYear and endYear are 0.
YEARLESS = {
    "sefstars.txt": ("fixedStars", "Fixed Stars Catalog"),
    "asteroid_data.zip": ("asteroidData", "Asteroid Names and Themes"),
}
CHUNK_FAMILY = {"sepl": "planets", "semo": "moon", "seas": "mainAsteroids"}
REQUIRED = {"filename", "family", "url", "sizeBytes", "sha256", "startYear", "endYear"}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def named_asteroid_count(path):
    """Data rows of asteroids.tsv in the pack: neither comment nor column header."""
    with zipfile.ZipFile(path) as z:
        (member,) = [n for n in z.namelist() if n.endswith("/asteroids.tsv")]
        rows = z.read(member).decode("utf-8").splitlines()
    count = sum(1 for r in rows if r[:1].isdigit())
    if count <= 0:
        sys.exit(f"{path}: no asteroids in {member}")
    return count


def describe(path, names):
    """Manifest fields for one file, or None when it is not published."""
    name = os.path.basename(path)
    if name in YEARLESS:
        family, display_name = YEARLESS[name]
        fields = {
            "family": family,
            "startYear": 0,
            "endYear": 0,
            "displayName": display_name,
        }
        if family == "asteroidData":
            fields["itemCount"] = named_asteroid_count(path)
        return fields
    if m := CHUNK.match(name):
        prefix, era, nn, fmt = m[1], m[2], int(m[3]), m[4]
        h = se_header(path)
        if prefix == "seas" and h["start_jd"] >= SE3_ASTEROID_SPAN[1]:
            return None  # nothing in it that SE3 will answer
        start = nn * 100 if era == "_" else -nn * 100
        # The first and last chunks stop where DE441 does.
        return {
            "family": "se3" if fmt == "3" else CHUNK_FAMILY[prefix],
            "startYear": max(start, jd_year(h["start_jd"])),
            "endYear": min(
                start + 600,
                jd_year(h["end_jd"] + 1) if h["end_jd"] > 7.8e6 else start + 600,
            ),
        }
    if m := SATELLITE.match(name):
        h = se_header(path)
        return {
            "family": "satellite",
            "subdir": "sat",
            "displayName": names["satellites"][m[1]],
            "startYear": jd_year(h["start_jd"] + 1),
            "endYear": jd_year(h["end_jd"]),
        }
    if m := ASTEROID.match(name):
        h = se_header(path)
        mpc = int(m[1])
        # A comet's number is a pseudo-MPC number, so it is left out of the name.
        comet = names["comets"].get(str(mpc))
        return {
            "family": "numberedAsteroid",
            "subdir": f"ast{mpc // 1000}",
            "mpcNumber": mpc,
            "displayName": comet or f"{names['asteroids'][str(mpc)]} ({mpc})",
            "startYear": jd_year(h["start_jd"] + 30),
            "endYear": jd_year(h["end_jd"]),
        }
    return None


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--tag", required=True)
    ap.add_argument(
        "--revision", type=int, required=True, help="YYYYMMDDNN; must increase"
    )
    ap.add_argument("--previous", help="manifest.json of the current release")
    ap.add_argument("sources", nargs="+")
    a = ap.parse_args()

    with open(os.path.join(ROOT, "names.json")) as f:
        names = json.load(f)
    with open(os.path.join(ROOT, "external.json")) as f:
        external = json.load(f)
    published = {}
    if a.previous:
        with open(a.previous) as f:
            old = json.load(f)
        if a.revision <= old["revision"]:
            sys.exit(f"revision must exceed {old['revision']}")
        published = {e["filename"]: e for e in old["files"]}

    dist = os.path.join(ROOT, "dist", a.tag)
    if os.path.exists(dist):
        sys.exit(f"{dist} already exists")
    os.makedirs(dist)

    files = [{"family": "jpl", **e} for e in external]
    skipped, uploads = [], 0
    for source in [ROOT, *a.sources]:
        for path in sorted(os.path.join(source, n) for n in os.listdir(source)):
            name = os.path.basename(path)
            # The star catalogue is maintained here: ROOT gives that file and no other.
            if (source == ROOT) != (name == "sefstars.txt"):
                continue
            if (
                not os.path.isfile(path)
                or not name.endswith((".se1", ".se3"))
                and name not in YEARLESS
            ):
                continue
            fields = describe(path, names)
            if fields is None:
                skipped.append(name)
                continue
            entry = {
                "filename": name,
                **fields,
                "sizeBytes": os.path.getsize(path),
                "sha256": sha256(path),
            }
            before = published.get(name)
            if before and before["sha256"] == entry["sha256"]:
                entry["url"] = before["url"]
            else:
                entry["url"] = (
                    f"https://github.com/{REPO}/releases/download/{a.tag}/{name}"
                )
                shutil.copyfile(path, os.path.join(dist, name))
                uploads += 1
            files.append(entry)

    # Apps list files in manifest order; keep it whatever the source dirs.
    position = {name: i for i, name in enumerate(published)}
    files.sort(key=lambda e: position.get(e["filename"], len(position)))

    seen = set()
    for e in files:
        missing = REQUIRED - e.keys()
        if (
            missing
            or e["filename"] in seen
            or not re.fullmatch(r"[0-9a-f]{64}", e["sha256"])
        ):
            sys.exit(
                f"bad entry {e['filename']}: missing {missing or 'nothing'}, duplicate or bad sha256"
            )
        seen.add(e["filename"])

    manifest = {
        "schema": 1,
        "revision": a.revision,
        # Numbered asteroids too many to list. No checksum exists for these.
        "asteroidUrlTemplate": "https://ephe.scryr.io/ephe/{subdir}/{filename}",
        "files": files,
    }
    text = (
        "{\n"
        + ",\n".join(
            f" {json.dumps(k)}: "
            + (
                "[\n  "
                + ",\n  ".join(json.dumps(e, ensure_ascii=False) for e in v)
                + "\n ]"
                if k == "files"
                else json.dumps(v)
            )
            for k, v in manifest.items()
        )
        + "\n}\n"
    )
    json.loads(text)
    for path in (
        os.path.join(ROOT, "manifest.json"),
        os.path.join(dist, "manifest.json"),
    ):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    for lic in ("LICENSE", "LICENSE.swisseph", "LICENSE.swisseph3"):
        shutil.copyfile(os.path.join(ROOT, lic), os.path.join(dist, lic))
    print(
        f"{len(files)} entries, {uploads} files to upload, not published: {skipped or 'none'}"
    )


if __name__ == "__main__":
    main()
