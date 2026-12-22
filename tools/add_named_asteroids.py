#!/usr/bin/env python3
"""Add the asteroids of a WGSBN Bulletin e-mail to asteroid_data.zip.

    tools/add_named_asteroids.py --pack OLD.zip --out NEW.zip MESSAGE.eml

MESSAGE.eml is the swisseph list message with the naming citations, discovery
data and theme lists ("as in the popups of our asteroid lists"). Its HTML part is
read, because only that one gives the discovery sources and who computed the
ephemeris. Texts are copied unchanged. Anything unexpected in the message or
the pack stops the run without writing a file.
"""

import argparse
import email
import html
import os
import re
import sys
import unicodedata
import zipfile
from email import policy

TABLES = ("asteroids.tsv", "themes.tsv", "discovery.tsv", "naming.tsv")
CARD = re.compile(r'<div style="max-width:520px;')
HEADING = re.compile(r"\((\d+)\) ([^<]+)</div>")
# A note: its text, then its source in a nested div.
NOTE = re.compile(
    r'<div style="margin:0 0 8px 0;">([^<]+)<div style="[^"]*">([^<]+)</div></div>'
)
THEME = re.compile(r"astlist_(\w+)\.htm\"[^>]*>([^<]+)</a>")
COMPUTED = re.compile(r">Computed by ([^<(]+) \(years (-?\d+) to (-?\d+)\)</div>")
BULLETIN = re.compile(r"WGSBN Bull\. \d+, #\d+, \d+")


def clean(text):
    """HTML text as one line; the tables have no quoting, so no tab may remain."""
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def one(pattern, text, what):
    found = pattern.findall(text)
    if len(found) != 1:
        sys.exit(f"{what}: expected one match, found {len(found)}")
    return found[0]


def read_message(path):
    """Date of the message and its asteroids."""
    with open(path, "rb") as f:
        message = email.message_from_binary_file(f, policy=policy.default)
    part = message.get_body(("html",))
    if part is None:
        sys.exit(f"{path}: no HTML part")
    asteroids = []
    for card in CARD.split(part.get_content())[1:]:
        number, name = one(HEADING, card, "heading")
        name = clean(name)
        notes = [(clean(t), clean(s)) for t, s in NOTE.findall(card)]
        if (
            len(notes) != 2
            or not BULLETIN.fullmatch(notes[0][1])
            or not notes[1][0].startswith("Discovered ")
        ):
            sys.exit(f"({number}) {name}: unexpected notes {notes}")
        computed_by, start, end = one(COMPUTED, card, f"({number}) computed by")
        themes = [(k, clean(t)) for k, t in THEME.findall(card)]
        if card.count("astlist_") != len(themes):
            sys.exit(f"({number}) {name}: unreadable theme list")
        asteroids.append(
            {
                "number": int(number),
                "name": name,
                "themes": themes,
                "computed": [clean(computed_by), start, end],
                "naming": notes[0],
                "discovery": notes[1],
            }
        )
    # The introduction says how many there are.
    plain = message.get_body(("plain",))
    stated = one(
        re.compile(r"names\s+(\d+)\s+asteroids"),
        plain.get_content() if plain else "",
        "number of asteroids",
    )
    if int(stated) != len(asteroids):
        sys.exit(f"message announces {stated} asteroids, found {len(asteroids)}")
    return message["date"].datetime.date(), asteroids


class Table:
    """Comment lines, a header line and the rows of one .tsv."""

    def __init__(self, text):
        lines = text.removesuffix("\n").split("\n")
        n = next(i for i, line in enumerate(lines) if not line.startswith("#"))
        self.comments, self.header = lines[:n], lines[n].split("\t")
        self.rows = [line.split("\t") for line in lines[n + 1 :]]

    def add(self, row):
        if len(row) != len(self.header) or any(re.search(r"[\t\r\n]", c) for c in row):
            sys.exit(f"bad row {row}")
        self.rows.append(row)

    def text(self):
        lines = [*self.comments, *("\t".join(r) for r in [self.header, *self.rows])]
        return "\n".join(lines) + "\n"


def initial(name):
    """List letter: the first letter without its accent."""
    letter = unicodedata.normalize("NFD", name)[0].upper()
    if not "A" <= letter <= "Z":
        sys.exit(f"{name}: no list letter")
    return letter


def theme_counts(asteroids):
    counts = {}
    for row in asteroids.rows:
        for key in filter(None, row[3].split(",")):
            counts[key] = counts.get(key, 0) + 1
    return counts


def replace_once(text, old, new):
    if text.count(old) != 1:
        sys.exit(f"{old!r}: expected once, found {text.count(old)} times")
    return text.replace(old, new)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--pack", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("message")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"{a.out} already exists")

    day, new = read_message(a.message)
    with zipfile.ZipFile(a.pack) as z:
        members = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    by_name = {n.rsplit("/", 1)[-1]: n for n in members}
    tables = {t: Table(members[by_name[t]]) for t in TABLES}
    asteroids, themes = tables["asteroids.tsv"], tables["themes.tsv"]

    old_count = len(asteroids.rows)
    known = {int(r[0]) for r in asteroids.rows}
    titles = {r[0]: r[3] for r in themes.rows}
    order = list(titles)
    if theme_counts(asteroids) != {r[0]: int(r[4]) for r in themes.rows}:
        sys.exit("theme counts of the old pack do not match its asteroids")

    for x in new:
        number, name = str(x["number"]), x["name"]
        if x["number"] in known:
            sys.exit(f"({number}) {name} is already in the pack")
        known.add(x["number"])
        for key, title in x["themes"]:
            if titles.get(key) != title:
                sys.exit(f"({number}) {name}: unknown theme {key} {title!r}")
        keys = sorted((k for k, _ in x["themes"]), key=order.index)
        asteroids.add([number, name, initial(name), ",".join(keys), *x["computed"]])
        tables["discovery.tsv"].add([number, name, *x["discovery"]])
        tables["naming.tsv"].add([number, name, *x["naming"], "CC-BY-4.0", "", ""])

    counts = theme_counts(asteroids)
    for row in themes.rows:
        row[4] = str(counts[row[0]])
    version = f"# Version {day}, {len(asteroids.rows)} named asteroids."
    bulletin = new[0]["naming"][1].rsplit(",", 1)[0]
    change = (
        f"{len(new)} asteroids of {bulletin} added by Ninth House Studios on "
        f"the basis of Astrodienst's list message of {day}"
    )
    for t, table in tables.items():
        if t != "themes.tsv":
            table.rows.sort(key=lambda r: int(r[0]))
        at = [i for i, c in enumerate(table.comments) if c.startswith("# Version ")]
        if len(at) != 1:
            sys.exit(f"{t}: no version line")
        line = table.comments[at[0]]
        table.comments[at[0]] = re.sub(r"^# Version [^.]*\.", version, line)
        table.comments.insert(at[0] + 1, f"# Modified: {change}.")
        members[by_name[t]] = table.text()

    readme = by_name["README.md"]
    text = re.sub(
        rf"\({old_count} in \w+ \d{{4}}\)",
        f"({len(asteroids.rows)} in {day:%B %Y})",
        members[readme],
    )
    members[readme] = replace_once(
        text, "\n## Files\n", f"\nModified copy: {change}.\n\n## Files\n"
    )
    if f"({len(asteroids.rows)} in " not in members[readme]:
        sys.exit("README.md: number of asteroids not found")

    # Fixed dates and order: the same input gives the same file.
    with zipfile.ZipFile(a.out, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in members.items():
            info = zipfile.ZipInfo(name, (day.year, day.month, day.day, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, content.encode("utf-8"))
    print(f"{a.out}: {len(new)} added, {len(asteroids.rows)} named asteroids")


if __name__ == "__main__":
    main()
