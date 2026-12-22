# ephemeris-data

Ephemeris files and the download manifest for
[Ephemeris Dashboard](https://github.com/ninthhousestudios/ephemeris-dashboard).

The binaries are **release assets**, not files in this tree. The one data file
tracked here is the star catalogue, [`sefstars.txt`](#star-catalogue). The app fetches

    https://github.com/ninthhousestudios/ephemeris-data/releases/latest/download/manifest.json

and offers what it lists, so files can be added, moved or withdrawn by
publishing a release here, without releasing the app.

## Where the files come from

| Files | Source |
|---|---|
| `sepl*`, `semo*`, `seas*` `.se1`, `sepm*.se1` | [aloistr/swisseph](https://github.com/aloistr/swisseph) `ephe/` and `ephe/sat/` at `e28c26536716e03c4530c93d08996e8d1fbb6a23` |
| `sepl*.se3` | [aloistr/swisseph3](https://github.com/aloistr/swisseph3) `ephe/` at `f36abaa1ba417114fffac2967e4deba451433af7`; `seplm42.se3` and `seplm132.se3` at `c9a4dbe5e37322446349f6c201250594870b021c` |
| `se*s.se1`, `s*s.se1` (19 named asteroids) | `https://ephe.scryr.io/ephe/`, fetched 2026-12-16 |
| `s9990*s.se1` (6 comets) | An existing install, files dated 2026-04-15. `ephe.scryr.io/ephe/ast999/` is now empty |
| `sefstars.txt` | Tracked in this repo: the Swiss Ephemeris star catalogue with additions |
| `asteroid_data.zip` | [aloistr/swisseph3](https://github.com/aloistr/swisseph3) `asteroids/` at `9dd14616ed09b3362b9e74fe0492fb3ac4d61737`, with [later names added](#asteroid-data-pack) |

They are unmodified copies, apart from `sefstars.txt` and `asteroid_data.zip`
as noted. All `.se1` and
`.se3` files here are the 2026 generation, based on JPL DE441. They replace
older files **of the same names** with different contents, so do not assume
that two files called `sepl_18.se1` are the same.

Not published: `seas_84.se1`, because Swiss Ephemeris 3 computes the main
asteroids only for years -7800 to 8400.

### Star catalogue

`sefstars.txt` in this repo is the master copy. Edit it here, then copy it to the
projects that carry their own (Ephemeris Dashboard `assets/ephe/`, libaditya
`libaditya/ephe/`, swisseph-rs `ephe/`); never edit those. The first version is
the one published in `v2026.12.16`.

After an edit, copy it to swisseph-rs and run `cargo test --test sefstars_file`
there. That checks the record order, that every designation also has a name line,
and that the two copies are identical.

### Comets

Made by Astrodienst on 2026-04-10 from JPL Horizons orbits, under pseudo-MPC
numbers: 999032 67P, 999043 NEOWISE, 999044 Halley, 999045 'Oumuamua,
999046 Hale-Bopp, 999047 West (fragment A). They start in 1600; 67P and NEOWISE
end in 2100, the others in 2199.

Checked against Horizons on 2026-12-16, geocentric, every 10 years and daily
for 60 days either side of a perihelion:

- Typically within 0.05". The worst days near perihelion are 3.1" for
  'Oumuamua and 2.4" for West; the others stay under 0.3".
- 67P before its 1959 Jupiter encounter is only as good as the orbit is
  knowable: the file is 1" from today's Horizons in 1900, 20" in 1800 and
  about 0.5 degrees in 1600 (over 1 degree at close approaches). JPL's own
  solutions for different apparitions differ from each other by far more.

### Asteroid data pack

`asteroid_data.zip` (pack version 2026-12-21) holds no positions. It has the
names, theme lists, discovery notes and naming notes of all 26,692 named
asteroids, as tab-separated tables, with its own `README.md` describing them.
Its texts have several licences, see [Licence](#asteroid-naming-texts).

It is Astrodienst's pack of 2026-12-07 plus the 28 asteroids named in WGSBN
Bulletin 6, #20 (21 December 2026), taken from Astrodienst's message to the
[swisseph list](https://groups.io/g/swisseph/message/13760). The pack says so in
its `README.md` and in the comment lines of each table. To add the names of a
later bulletin, save that message as `.eml` and run

    tools/add_named_asteroids.py --pack dist/<tag>/asteroid_data.zip \
        --out <new dir>/asteroid_data.zip MESSAGE.eml

then publish the result as below. First check whether `swisseph3/asteroids` has
a newer pack that already includes them; if so, publish that one instead.

The positions of these asteroids are not published here: their `.se1` files come
from `ephe.scryr.io` like those of other numbered asteroids.

### Linked, not hosted

The JPL `.eph` files are linked at their existing hosts, with the sha256 of
what those hosts served on 2026-12-16 (`external.json`). de431 and de441 also
exceed GitHub's 2 GiB asset limit.

- `de440.eph` is JPL's own `linux_p1550p2650.440`; the copy that
  `ephe.scryr.io` lists is gone (404).
- The MD5 sums printed on the `ephe.scryr.io` index are out of date for de200
  and de441. Its de441 is byte-identical to JPL's `linux_m13000p17000.441`;
  its de200 has the length its header calls for, and three engines read it
  alike.

Other numbered asteroids are fetched from `ephe.scryr.io` through
`asteroidUrlTemplate`. There is no checksum for those.

## Manifest

```
schema               1; the app ignores a manifest with any other schema
revision             YYYYMMDDNN, increases with every release
asteroidUrlTemplate  {subdir} = ast<number / 1000>, {filename}
files[]              filename, family, subdir?, startYear, endYear, sizeBytes,
                     sha256, url, displayName?, mpcNumber?, itemCount?
```

`itemCount` is only on the `asteroidData` entry: the number of named asteroids
in the pack, counted from its `asteroids.tsv` when the release is built. It is
for display before the pack is installed; apps that do not know it ignore it.

Years are astronomical (0 = 1 BCE). Families: `planets`, `moon`,
`mainAsteroids`, `numberedAsteroid`, `satellite`, `fixedStars`, `jpl`, `se3`
(one file holds planets, Moon and main asteroids), and `asteroidData` (the
asteroid data pack, a zip). `fixedStars` and `asteroidData` cover no years;
their `startYear` and `endYear` are 0. Apps skip families
they do not know, so adding one does not break older versions.

Removing an entry stops the file being offered. It never touches a copy
someone has installed.

## Publishing

1. Check new `.se1`/`.se3` files against a reference C build:

       tools/verify_engine.py --candidate <our swetest> --reference <C swetest> \
           --dir <ephe dir> <files>

   Use the `swisseph` build for `.se1`. For `.se3`, build `swisseph3` with
   `-DSE3_NOBUILTIN`, or it may answer from compiled-in data.
2. Build the manifest; only changed files are staged for upload:

       tools/build_release.py --tag v2027.01.31 --revision 2027013101 \
           --previous manifest.json <source dirs>

   `sefstars.txt` always comes from this repo. Every source directory must be
   given each time: a file that is not found is dropped from the manifest. Never
   delete an old release, because the manifest still points at its unchanged
   files.

   The published files come from these sibling checkouts:

   | Files | Source directory |
   |---|---|
   | `sepl_*`, `semo_*`, `seas_*` `.se1` | `../swisseph/ephe` |
   | `sepm9*.se1` (planetary moons) | `../swisseph/ephe/sat` |
   | `.se3` | `../swisseph3/ephe` |
   | `asteroid_data.zip` | none for the current one: `../swisseph3/asteroids` lacks the added names |
   | Numbered asteroids and comets | none: only in `dist/<tag>/` |

   The numbered asteroids, comets and asteroid pack have no source copy on disk, so the
   directories above cannot rebuild the manifest by themselves. When only some
   files change, build from what is already published instead: make one
   directory of symlinks, each pointing at
   `dist/<tag>/<file>` (the tag from the file's URL in the current
   `manifest.json`), add the new files to it, and pass that one directory.
   `v2026.12.18` was built this way. It needs `dist/` to keep every earlier
   release. `dist/` is not tracked; restore a missing one with
   `gh release download <tag> -D dist/<tag>`. Check that `git diff manifest.json` changes only the entries you
   meant to change.
3. Commit `manifest.json`, push, then
   `gh release create v2027.01.31 dist/v2027.01.31/*`. GitHub must mark it
   "latest"; that is what the app reads.

Verified for `v2026.12.16` with the engine in swisseph_rs 0.5.0 (swisseph-rs
`1bb3bcc`): identical positions to the C library, to the 9 printed decimals,
at 12 dates in each published `.se1` and `.se3` file.

The comets, added in `v2026.12.16.2`, were checked the same way at 40 dates
each, with swisseph-rs `2dd51fd`.

`v2026.12.17.2` replaces `seplm42.se3` and `seplm132.se3` with the files that
Astrodienst rebuilt on 2026-11-22. The old ones stopped too early, so dates at
the very end of their range, such as 1 January -3600 (Julian), gave an "upper
limit" error. Checked the same way at 60 dates each, with swisseph-rs
`2c71bdc`.

`v2026.12.18` republishes only `sefstars.txt`: the swisseph3 test records
(AA11, GCRS00, Zero2000, ZerL2000, Sun Pole, Test) are commented out, following
swisseph3 `2b19744`/`44da1c6`, and 52 exact duplicate lines are dropped.

`v2026.12.18.2` uploads no files. Its manifest adds `itemCount` (26,664) to
the `asteroid_data.zip` entry.

`v2026.12.22` republishes only `asteroid_data.zip`, with the 28 names of WGSBN
Bulletin 6, #20. The naming texts were compared with the JPL Small-Body
Database (identical), and the asteroids' short and long `.se1` files on
`ephe.scryr.io` were checked as above at 12 dates each, with swisseph-rs
`380dcdf`.

## Licence

The Swiss Ephemeris files are redistributed under the GNU Affero General
Public License (`LICENSE`), one of the two licences their copyright holders
offer. Their notices are kept verbatim in `LICENSE.swisseph` (`.se1`) and
`LICENSE.swisseph3` (`.se3`) and must accompany any copies. The scripts and
manifest here are AGPL-3.0-or-later. This project is not affiliated with the
Swiss Ephemeris project or with JPL.

### Asteroid naming texts

In `asteroid_data.zip`, the tables `asteroids.tsv`, `themes.tsv` and
`discovery.tsv`, and the compilation and layout of `naming.tsv`, are part of
Swiss Ephemeris, under the same terms as above (`LICENSE.swisseph3`). The
naming texts are **not**: their copyright stays with their sources, and the
`licence` column of `naming.tsv` says, row by row, which terms apply.

| `licence` | Source of the text | Terms |
|---|---|---|
| `MPC` | Minor Planet Circulars, from the IAU Minor Planet Center database | [Freely available to the public](https://docs.minorplanetcenter.net/mpc-ops-docs/faqs/); name the Minor Planet Center as the source |
| `CC-BY-4.0` | WGSBN Bulletin, IAU Working Group Small Bodies Nomenclature | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); keep the source |
| `CC-BY-SA-4.0` | English Wikipedia, shortened and edited by Astrodienst | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); keep the source, share changes under the same licence |
| `JPL` | JPL Small-Body Database | Keep the source |
| `SE` | Astrodienst's own text | Swiss Ephemeris licence, as above |

The `meaning` column is from English Wikipedia, under CC BY-SA 4.0. Anything
that displays a text must show its `source` with it.
