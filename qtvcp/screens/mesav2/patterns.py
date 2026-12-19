"""Finite, embedded patterns in the seed part's local XY system."""

from cmath import rect
from dataclasses import replace
from math import isfinite, radians
from copy import deepcopy

from profiles_xy import check, feature

LIMIT = 10000
MODES = ("Pitch", "Span", "Gap")
CHOICES = dict(
    mode=MODES,
    mode2=MODES,
    arc=("Full circle", "Partial arc", "Angle step"),
    orient=("Fixed", "Rotate", "Radial", "Tangential"),
    measure=("Radius", "PCD"),
)
BASE = dict(
    nx=2,
    ny=1,
    dx=120.0,
    dy=80.0,
    angle=0.0,
    angle2=90.0,
    mode="Pitch",
    mode2="Pitch",
    reverse=False,
    reverse2=False,
    centred=False,
    centred2=False,
    stagger=0.0,
)
POLAR = dict(
    ax=0.0,
    ay=0.0,
    cx=-100.0,
    cy=0.0,
    radius=100.0,
    measure="Radius",
    start=0.0,
    count=6,
    clockwise=False,
    arc="Full circle",
    sweep=180.0,
    step=30.0,
    orient="Fixed",
    offset=0.0,
)
COUNTS = {"nx", "ny", "count"}


def seed(v):
    return complex(v["ux"], v["uy"]) if v else 0j


def anchor(p, v):
    return seed(v) + complex(p.get("ax", 0), p.get("ay", 0))


def new(kind, v=None):
    values = (BASE if kind == "Linear" else POLAR).copy()
    if kind == "Polar":
        a = seed(v)
        values.update(cx=a.real - 100, cy=a.imag)
    return dict(kind=kind, skip=[], **values)


def validate_spec(p):
    check(type(p) is dict and p.get("kind") in ("Linear", "Polar"), "Invalid pattern")
    ref = new(p["kind"])
    check(p.keys() == ref.keys(), "Pattern must reference its embedded seed only")
    for k, d in ref.items():
        v = p[k]
        if k == "skip":
            check(
                isinstance(v, list)
                and len(v) <= LIMIT
                and all(type(x) is int and 0 <= x < 1000000 for x in v)
                and len(set(v)) == len(v),
                "Invalid exclusions",
            )
        elif k in COUNTS:
            check(type(v) is int and 1 <= v <= (LIMIT if k == "count" else 1000), "Invalid count")
        elif k in CHOICES:
            check(v in CHOICES[k], k)
        elif type(d) is bool:
            check(type(v) is bool, k)
        elif type(d) is float:
            check(type(v) in (int, float) and isfinite(v) and abs(v) <= 100000, k)
    count = p["nx"] * p["ny"] if p["kind"] == "Linear" else p["count"]
    check(count <= LIMIT, "Pattern maximum 10,000")
    return count


def pitch(p, second, curves, scale):
    n, dist = (p["ny"], p["dy"]) if second else (p["nx"], p["dx"])
    suffix = "2" if second else ""
    mode = p["mode" + suffix]
    angle = p["angle" + suffix]
    u = rect(-1 if p["reverse" + suffix] else 1, radians(angle))
    check(dist >= 0, "Use Reverse for negative pitch")
    if mode == "Span":
        dist = dist / (n - 1) if n > 1 else 0
    if mode == "Gap":
        # Project the original nominal curves, including exact arc extrema.
        pts = [z.real for c, _ in curves for z in c.transform(lambda z: z / u).points()]
        dist += (max(pts) - min(pts)) / scale
    check(n == 1 or dist > 1e-6, "Zero pitch • coincident instances")
    return u, dist


def polar_step(p):
    count = p["count"]
    step = p["step"]
    if p["arc"] == "Full circle":
        step = 360 / count
    elif p["arc"] == "Partial arc":
        check(count == 1 or 0 < p["sweep"] < 360, "Use Full circle for 360°")
        step = p["sweep"] / (count - 1) if count > 1 else 0
    step *= -1 if p["clockwise"] else 1
    return step


def placements(p, v=None, curves=(), scale=1):
    """(stable key, new anchor in unscaled local mm, rotation delta in degrees)."""
    count = validate_spec(p)
    a = anchor(p, v)
    if p["kind"] == "Linear":
        x, y = p["nx"], p["ny"]
        u, d = pitch(p, False, curves, scale)
        t, e = pitch(p, True, curves, scale)
        check(min(x, y) == 1 or abs((u / t).imag) > 1e-6, "Directions must be independent")
        origin = a - u * d * (x - 1) / 2 * p["centred"] - t * e * (y - 1) / 2 * p["centred2"]
        if y > 1 and p["centred"]:
            origin -= u * p["stagger"] / 2
        result = [
            (j * 1000 + i, origin + u * (d * i + (j % 2) * p["stagger"]) + t * e * j, 0.0)
            for j in range(y)
            for i in range(x)
        ]
    else:
        c = complex(p["cx"], p["cy"])
        r = p["radius"] / (2 if p["measure"] == "PCD" else 1)
        check(r >= 0 and (count == 1 or r > 0), "Radius must separate the anchors")
        step = polar_step(p)
        result = []
        for i in range(count):
            theta = p["start"] + step * i
            angle = {"Fixed": 0, "Rotate": step * i, "Radial": theta, "Tangential": theta + 90}[
                p["orient"]
            ]
            if p["orient"] in ("Radial", "Tangential") and v:
                angle -= v["rotate"]
            result.append((i, c + rect(r, radians(theta)), angle + p["offset"]))
    seen = set()
    for key, z, _ in result:
        coord = round(z.real, 6), round(z.imag, 6)
        check(coord not in seen, describe(p, key) + " • duplicate anchor")
        seen.add(coord)
    return result


def describe(p, key):
    return f"Polar {key + 1}" if p["kind"] == "Polar" else f"Row {key // 1000 + 1}, col {key % 1000 + 1}"


def expand(curves, obj, v, scale, cancel, index=None):
    p = obj.get("pattern")
    if p is None:
        return curves
    poses = placements(p, v, curves, scale)
    skip = set(p["skip"])
    check(len(curves) * len(poses) <= 49949, "Too many contours in pattern")
    result = []
    pivot = anchor(p, v) * scale
    for key, z, angle in poses:
        if key in skip:
            continue
        check(not cancel(), "Cancelled")
        u = rect(1, radians(angle))

        def move(pt):
            return (pt - pivot) * u + z * scale

        tag = describe(p, key)
        for n, c in curves:
            result.append(
                (
                    n.transform(move),
                    replace(
                        c.transform(move),
                        instance=tag + " " + c.instance,
                        owner=key if v is None else c.owner,
                        feature_key=c.feature_key if v is None else (index, key),
                    ),
                )
            )
    check(result, "Restore at least one instance")
    return result


def resolve(part, s, cancel=lambda: False):
    curves = []
    for index, v in enumerate(part["features"]):
        check(not cancel(), "Cancelled")
        pairs = feature(v, part["scale"], s)
        curves.extend(expand(pairs, v, v, part["scale"], cancel, index))
        check(len(curves) <= 49949, "Too many contours")
    return expand(curves, part, None, part["scale"], cancel)


def explode(part, index=None):
    """Return independent definitions at the exact current positions."""
    v = None if index is None else part["features"][index]
    obj = part if v is None else v
    p = obj["pattern"]
    single = deepcopy(obj)
    single.pop("pattern")
    s = dict(small=0, kerf=0, lead_in=0, lead_out=0)
    curves = feature(single, 1, s) if v else resolve(dict(single, scale=1), s)
    positions = placements(p, v, curves)
    skip = set(p["skip"])
    check(
        len(positions) - sum(i in skip for i, _, _ in positions) <= 500,
        "Explode supports up to 500 editor rows",
    )
    result = []
    for key, z, angle in positions:
        if key in skip:
            continue
        child = deepcopy(single)
        if v:
            z -= (anchor(p, v) - seed(v)) * rect(1, radians(angle))
            child.update(ux=z.real, uy=z.imag, rotate=child["rotate"] + angle)
        else:
            z -= anchor(p, v) * rect(1, radians(angle))
            for pose in child["places"]:
                check(pose and not pose[3], "Unlock and place the seed first")
                dz = complex(-z.real if child["mirror"] else z.real, -z.imag if child["flip"] else z.imag)
                dz *= rect(child["scale"], radians(pose[2]))
                pose[0] += dz.real
                pose[1] += dz.imag
                pose[2] += angle * (-1 if child["mirror"] != child["flip"] else 1)
        result.append(child)
    check(result, "Empty pattern")
    return result
