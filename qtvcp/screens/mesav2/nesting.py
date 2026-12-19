"""Deterministic sheet layout. Qt paths are value objects, independent of widgets."""

from dataclasses import dataclass, field
from cmath import rect
from math import radians
import re
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPainterPath, QPainterPathStroker
from profiles_xy import area, outline, check, TOL
from cut_jobs import Job
from catalog import LIBRARY
from fabrication import blocked

DEFAULTS = dict(
    width=100,
    height=50,
    radius=10,
    diameter=80,
    outer=300,
    inner=150,
    pitch=240,
    hole=22,
    holes=8,
    sides=6,
    points=5,
    sweep=360,
    start=0,
    triangle="Base + height",
    a=80,
    b=75,
    c=100,
    alpha=60,
    beta=60,
    polygon="Vertex Ø",
    incline=90,
    treatment="Round",
    side="External",
    origin="Datum",
    ux=0,
    uy=0,
    rotate=0,
    **{"corner" + str(i): "Sharp" for i in range(4)},
    **{"r" + str(i): 8 for i in range(4)},
)
SEGMENT = dict(mode="End point", ex=80, ey=40, mx=25, my=45, length=80, bearing=20, arc_r=65, sense="CCW")
SETTINGS = dict(
    feed=1500,
    kerf=0,
    lead_in=0,
    lead_out=0,
    small=25,
    percent=100,
    grid=0,
    sx=0,
    sy=0,
    sw=600,
    sh=400,
    margin=5,
    gap=3,
    turns="0, 90, 180, 270",
    profile=None,
)


def new_feature(name):
    v = dict(DEFAULTS, shape=name, segments=[SEGMENT.copy()])
    if name in LIBRARY:
        v["spec"] = LIBRARY[name].defaults.copy()
    if name == "Sector":
        v.update(radius=75, sweep=90)
    if name == "Star":
        v.update(outer=120, inner=58)
    return v


def part(name="Rectangle", x=200, y=200):
    return dict(
        features=[new_feature(name)], scale=1, mirror=False, flip=False, qty=1, places=[[x, y, 0, False]]
    )


def transform(pair, place, p):
    x, y, angle, _ = place
    rot = rect(1, radians(angle))

    def move(z):
        return complex(x, y) + rot * complex(
            -z.real if p["mirror"] else z.real, -z.imag if p["flip"] else z.imag
        )

    return tuple(c.transform(move, p["mirror"] != p["flip"]) for c in pair)


def stroke(path, radius):
    brush = QPainterPathStroker()
    brush.setWidth(2 * radius)
    brush.setJoinStyle(Qt.RoundJoin)
    brush.setCapStyle(Qt.RoundCap)
    return brush.createStroke(path)


def envelope(n, c, r):
    points = c.points()
    start, end = c.lead_points()
    # Reserve the whole interior, including holes. Union avoids winding cancellation.
    path = stroke(outline(start + points + end), r)
    if abs(points[0] - points[-1]) < 1e-7:
        path = path.united(outline(n.points())).united(outline(points))
    elif c.plate_guide is not None:
        # A torch-on chain releases blanks despite having an open overall path.
        bounds = path.boundingRect()
        path = QPainterPath()
        path.addRect(bounds)
    return path


class Spatial:
    """Broad phase in job millimetres. Large objects stay in one overflow bucket."""

    def __init__(self):
        self.bins = {}
        self.all = []

    def keys(self, box):
        x, y = int(box.left() // 32), int(box.top() // 32)
        u, v = int(box.right() // 32), int(box.bottom() // 32)
        if (u - x + 1) * (v - y + 1) > 256:
            return [None]
        return [(i, j) for i in range(x, u + 1) for j in range(y, v + 1)]

    def add(self, path):
        box = path.boundingRect()
        for k in self.keys(box):
            self.bins.setdefault(k, []).append(len(self.all))
        self.all.append((path, box))

    def nearby(self, path):
        box = path.boundingRect()
        keys = self.keys(box)
        ids = (
            range(len(self.all))
            if keys == [None]
            else {i for k in keys + [None] for i in self.bins.get(k, ())}
        )
        for i in ids:
            other, b = self.all[i]
            if box.intersects(b):
                yield other


def local_geometry(p, s, cancel=lambda: False):
    from patterns import resolve

    check(0 < p["scale"] <= 100, "Scale out of range")
    curves = resolve(p, dict(s, reflect_path=p["mirror"] != p["flip"]), cancel)
    check(curves, "Empty group")
    curves.sort(key=lambda pair: not pair[1].inside)
    paths, shells, holes = Spatial(), Spatial(), Spatial()
    external_gap = Spatial()
    owners = {}
    # Check exteriors first for containment. Preserve the original output order.
    for n, c in sorted(curves, key=lambda pair: pair[1].inside):
        check(not cancel(), "Cancelled")
        points = c.points()
        closed = abs(points[0] - points[-1]) < 1e-7
        if closed:
            check(abs(area(points)) > 0.0001, "Contour has no area")
        before, after = c.lead_points()
        band = stroke(outline(before + points + after), s["kerf"] / 2 + TOL)
        prefix = c.instance or "Group "
        check(
            not any(band.intersects(prev) for prev in paths.nearby(band)),
            prefix + "• cuts or leads overlap",
        )
        paths.add(band)
        if not closed:
            continue
        shape = outline(n.points())
        if c.inside:
            check(
                not shells.all
                or any(
                    owners[id(parent)] == c.owner and parent.contains(band)
                    for parent in shells.nearby(band)
                ),
                prefix + "• internal feature outside parent",
            )
            check(
                not any(shape.intersects(other) for other in holes.nearby(shape)),
                prefix + "• overlapping holes",
            )
            holes.add(shape)
        else:
            check(
                not any(shape.intersects(prev) for prev in shells.nearby(shape)),
                prefix + "• overlapping external profiles, mark holes Internal",
            )
            if "pattern" in p and s["gap"]:
                check(
                    not any(border.intersects(band) for border in external_gap.nearby(band)),
                    prefix + "• below part gap",
                )
                external_gap.add(stroke(outline(before + points + after), s["kerf"] / 2 + s["gap"] + TOL))
            owners[id(shape)] = c.owner
            shells.add(shape)
    return curves


@dataclass
class Placement:
    key: tuple
    pose: list
    pairs: list
    path: QPainterPath
    error: str = ""

    @property
    def box(self):
        return self.path.boundingRect()


def placement(key, local, p, pose, s):
    pairs = [transform(pair, pose, p) for pair in local]
    path = QPainterPath()
    # Contained openings cannot enlarge an already reserved outer envelope.
    shell = any(not c.inside and abs(c.start - c.segments[-1][0]) < 1e-7 for _, c in pairs)
    for n, c in pairs:
        if shell and c.inside:
            continue
        env = envelope(n, c, s["kerf"] / 2 + TOL + 0.001)
        path.addPath(env)
    path.setFillRule(Qt.WindingFill)
    return Placement(key, pose, pairs, path)


def sheet(s):
    check(
        min(s[key] for key in ("kerf", "gap", "margin", "lead_in", "lead_out", "small")) >= 0,
        "Negative allowance",
    )
    m = s["margin"]
    check(s["sw"] > 2 * m and s["sh"] > 2 * m, "Sheet size must exceed both margins")
    return QRectF(s["sx"] + m, s["sy"] + m, s["sw"] - 2 * m, s["sh"] - 2 * m)


@dataclass
class Layout:
    settings: dict
    items: list = field(default_factory=list)
    missing: dict = field(default_factory=dict)
    requested: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def valid(self):
        return bool(
            self.items
            and not self.errors
            and not self.missing
            and len(self.items) == sum(self.requested)
            and all(not a.error for a in self.items)
        )

    def summary(self):
        counts = [
            sum(a.key[0] == i for a in self.items if not a.error) for i in range(len(self.requested))
        ]
        labels = [
            f"#{i + 1} {n}/{q} ({q - n} left)" for i, (n, q) in enumerate(zip(counts, self.requested))
        ]
        used = sum(
            abs(area(n.points())) * (-1 if n.inside else 1)
            for a in self.items
            if not a.error
            for n, c in a.pairs
            if abs(n.start - n.segments[-1][0]) < 1e-7
        )
        pct = max(0, 100 * used / (self.settings["sw"] * self.settings["sh"]))
        return f"{pct:.1f}% net • " + "   ".join(labels)

    def job(self, wcs):
        check(self.valid, "Review missing or conflicting parts before export")
        check(
            re.fullmatch(r"G5[4-9](?:\.[123])?", wcs) and ("." not in wcs or wcs.startswith("G59.")),
            "Check work coordinate system",
        )
        s = self.settings
        moves = tuple(c.moves(s["feed"], s["percent"]) for item in self.items for _, c in item.pairs)
        check(len(moves) <= 49949, "Too many contours")
        return Job("Conversation", moves, s["feed"], wcs)


def rotations(s):
    try:
        turns = list(dict.fromkeys(float(a) % 360 for a in s["turns"].split(",")))
        check(1 <= len(turns) <= 24 and all(0 <= a < 360 for a in turns), "Invalid rotations")
    except ValueError:
        raise ValueError("Rotations • enter 1–24 comma-separated angles")
    return turns


def validate(parts, s, cancel=lambda: False):
    rotations(s)
    stock = sheet(s)
    check(1 <= s["feed"] <= 6000 and 1 <= s["percent"] <= 100, "Feed or small hole % invalid")
    layout = Layout(s, requested=[p["qty"] for p in parts])
    buffers = Spatial()
    owners = {}
    count = 0
    for i, p in enumerate(parts):
        check(not cancel(), "Cancelled")
        try:
            local = local_geometry(p, s, cancel)
        except ValueError as exc:
            raise ValueError(f"Part {i + 1} • {exc}") from exc
        count += p["qty"] * len(local)
        check(count <= 49949, "Too many contours")
        for v in p["features"]:
            reason = blocked(v)
            if reason:
                layout.errors.append(f"Preview only • {reason} unsupported on Mesa V2")
        for j in range(p["qty"]):
            check(not cancel(), "Cancelled")
            if j >= len(p["places"]) or p["places"][j] is None:
                layout.missing[i] = "Unplaced • nest or enter position"
                continue
            obj = placement((i, j), local, p, p["places"][j], s)
            if not stock.adjusted(-1e-7, -1e-7, 1e-7, 1e-7).contains(obj.box):
                obj.error = "Outside sheet / margin including leads"
                for _, c in obj.pairs:
                    if c.instance:
                        pre, post = c.lead_points()
                        bb = outline(pre + c.points() + post).boundingRect()
                        radius = s["kerf"] / 2 + TOL + 0.001
                        if not stock.contains(bb.adjusted(-radius, -radius, radius, radius)):
                            obj.error += " • " + c.instance
                            break
            for buffer in buffers.nearby(obj.path):
                prev = owners[id(buffer)]
                if buffer.intersects(obj.path):
                    reason = "Overlap" if prev.path.intersects(obj.path) else "Below clear spacing"
                    for n, c in obj.pairs:
                        if c.instance and buffer.intersects(envelope(n, c, s["kerf"] / 2 + TOL + 0.001)):
                            reason += " • " + c.instance.strip()
                            break
                    obj.error = prev.error = (
                        reason + f" • #{prev.key[0] + 1}.{prev.key[1] + 1} / #{i + 1}.{j + 1}"
                    )
            layout.items.append(obj)
            buf = inflate(obj.path, s["gap"])
            buffers.add(buf)
            owners[id(buf)] = obj
    for a in layout.items:
        if a.error and a.error not in layout.errors:
            layout.errors.append(a.error)
    return layout


class Clearance:
    """Test the occupied path and its clearance band separately, avoiding an expensive union."""

    def __init__(self, path, gap):
        self.path = path
        self.band = stroke(path, gap + 0.001)
        self.box = path.boundingRect().united(self.band.boundingRect())

    def boundingRect(self):
        return self.box

    def intersects(self, other):
        return self.path.intersects(other) or self.band.intersects(other)


def inflate(path, gap):
    return Clearance(path, gap) if gap else path


def pack(parts, s, cancel=lambda: False):
    """Mutate a private snapshot. Candidates from placed edges plus a bounded grid."""
    stock = sheet(s)
    turns = rotations(s)
    fixed, work, variants = [], [], {}

    def checkpoint():
        check(not cancel(), "Cancelled")

    for i, p in enumerate(parts):
        checkpoint()
        local = local_geometry(p, s, cancel)
        p["places"] = (p["places"] + [None] * p["qty"])[: p["qty"]]
        variants[i] = []
        for t in turns:
            checkpoint()
            obj = placement((i, 0), local, p, [0, 0, t, False], s)
            variants[i].append((t, obj.path, obj.box))
        b = variants[i][0][2]
        for j, pose in enumerate(p["places"]):
            if pose and pose[3]:
                fixed.append(inflate(placement((i, j), local, p, pose, s).path, s["gap"]))
            else:
                p["places"][j] = None
                work.append((-b.width() * b.height(), i, j))
    exhausted = set()
    for _, i, j in sorted(work):
        checkpoint()
        if i in exhausted:
            continue
        best = None
        for angle, path, box in variants[i]:
            xmax, ymax = stock.right() - box.width(), stock.bottom() - box.height()
            if xmax < stock.left() or ymax < stock.top():
                continue
            xs, ys = {stock.left()}, {stock.top()}
            for prev in fixed:
                b = prev.boundingRect()
                xs.update([b.left(), b.right() + 0.005, b.left() - box.width() - 0.005])
                ys.update([b.top(), b.bottom() + 0.005, b.top() - box.height() - 0.005])
            # Samples inside bounding-box overlaps allow nesting concave profiles.
            for values, start, stop, step in (
                (xs, stock.left(), xmax, box.width()),
                (ys, stock.top(), ymax, box.height()),
            ):
                d = max(step / 6, (stop - start) / 48, 0.01)
                values.update(start + k * d for k in range(1, 49) if start + k * d <= stop)
                values.add(stop)
            found = False
            for y in sorted(ys):
                if found or y < stock.top() or y > ymax or best and y > best[0]:
                    continue
                for x in sorted(xs):
                    checkpoint()
                    if x < stock.left() or x > xmax or best and (y, x) >= best[:2]:
                        continue
                    dx, dy = x - box.x(), y - box.y()
                    trial = path.translated(dx, dy)
                    if any(
                        prev.boundingRect().intersects(trial.boundingRect()) and prev.intersects(trial)
                        for prev in fixed
                    ):
                        continue
                    best = y, x, [dx, dy, angle, False], trial
                    found = True
                    break
        if best:
            parts[i]["places"][j] = best[2]
            fixed.append(inflate(best[3], s["gap"]))
        else:
            exhausted.add(i)
    layout = validate(parts, s, cancel)
    for i in layout.missing:
        layout.missing[i] = "No fit found • review locks, angles, gap or quantity"
    return layout
