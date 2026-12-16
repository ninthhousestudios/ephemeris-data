"""Read the spans that Swiss Ephemeris (.se1/.se3) and JPL (.eph) files declare."""

import math
import struct

# Swiss Ephemeris 3 answers Ceres, Pallas, Juno and Vesta only inside this JD
# span (-7800 .. 8400), whatever the files hold.
SE3_ASTEROID_SPAN = (-1127891.5, 4789096.5)

_LE_TEST = b"cba\0"  # int32 0x616263, little-endian


def se_header(path):
    """Signature version, DE number and JD span of a .se1/.se3 file.

    Text lines ending in CRLF, then int32 endianness test, int32 file length,
    int32 DE number, double start JD, double end JD.
    """
    with open(path, "rb") as f:
        head = f.read(4096)
    if not head.startswith(b"SWISSEPH"):
        raise ValueError(f"{path}: not a Swiss Ephemeris file")
    at = head.find(b"\r\n" + _LE_TEST)
    if at < 0:
        raise ValueError(f"{path}: no little-endian header found")
    at += 2 + len(_LE_TEST)
    length, de, start, end = struct.unpack_from("<iidd", head, at)
    with open(path, "rb") as f:
        actual = f.seek(0, 2)
    if length != actual:
        raise ValueError(f"{path}: header says {length} bytes, file has {actual}")
    version = head[: head.index(b"\r\n")].decode("ascii").split()[-1]
    return {"version": version, "de": de, "start_jd": start, "end_jd": end}


def jpl_header(path):
    """JD span of a JPL binary: three doubles after 3*84 title + 400*6 names."""
    with open(path, "rb") as f:
        f.seek(252 + 2400)
        raw = f.read(24)
    for order in "<>":
        start, end, step = struct.unpack(order + "3d", raw)
        if 1 <= step <= 200 and start < end:
            return {"start_jd": start, "end_jd": end, "byte_order": order}
    raise ValueError(f"{path}: no JPL header found")


def jd_year(jd):
    """Astronomical proleptic Gregorian year containing Julian Day `jd`."""
    z = math.floor(jd + 0.5)
    a = z + 32044
    b = (4 * a + 3) // 146097
    c = a - 146097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return 100 * b + d - 4800 + m // 10
