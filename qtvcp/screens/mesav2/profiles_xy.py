"""Metric part geometry. Keep circular arcs exact until painting/clearance checks."""

from dataclasses import dataclass, replace
from cmath import phase, rect
from math import acos, ceil, cos, pi, radians, sin, sqrt, tau
from PyQt5.QtCore import QPointF
from PyQt5.QtGui import QPainterPath, QPolygonF
from cut_jobs import SHAPES, shape_job, xy

TOL = 0.02
EXTRA = ("Ellipse", "Star", "Gusset", "Sector", "Line / arc")
NAMES = tuple(SHAPES) + EXTRA
MODES = ("End point", "Polar line", "Three points", "End + radius", "Polar + radius")
TRIANGLES = ("Base + height", "SSS", "SAS", "ASA", "AAS")
POLYGONS = ("Vertex Ø", "Across flats", "Side length")


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def cross(a, b):
    return (a.conjugate() * b).imag


def area(points):
    return sum(cross(a, b) for a, b in zip(points, points[1:])) / 2


def qpoint(z):
    return QPointF(z.real, z.imag)


def outline(points):
    path = QPainterPath()
    path.addPolygon(QPolygonF([qpoint(z) for z in points]))
    return path


def unit(z):
    check(abs(z) >= 0.0001, "Endpoints must be distinct")
    return z / abs(z)


@dataclass(frozen=True)
class Curve:
    start: complex
    # Each segment holds endpoint, optional center, CCW flag.
    segments: tuple
    inside: bool
    entry: complex = None
    exit: complex = None
    slow: bool = False
    in_center: complex = None
    out_center: complex = None
    lead_ccw: bool = True
    instance: str = ""
    plate_guide: complex = None  # construction only, excluded from motion and bounds
    owner: int = 0
    feature_key: tuple = None

    def lead_points(self):
        first, last = [], []
        if self.entry is not None:
            first = Curve(self.entry, ((self.start, self.in_center, self.lead_ccw),), False).points()[:-1]
        if self.exit is not None:
            last = Curve(
                self.segments[-1][0], ((self.exit, self.out_center, self.lead_ccw),), False
            ).points()[1:]
        return first, last

    def transform(self, f, reflection=False):
        return Curve(
            f(self.start),
            tuple(
                (f(end), None if c is None else f(c), ccw ^ reflection) for end, c, ccw in self.segments
            ),
            self.inside,
            None if self.entry is None else f(self.entry),
            None if self.exit is None else f(self.exit),
            self.slow,
            None if self.in_center is None else f(self.in_center),
            None if self.out_center is None else f(self.out_center),
            self.lead_ccw ^ reflection,
            self.instance,
            None if self.plate_guide is None else f(self.plate_guide),
            self.owner,
            self.feature_key,
        )

    def reversed_loop(self):
        """Restore material on the right after reflecting a closed profile."""
        starts = [self.start] + [p for p, _, _ in self.segments[:-1]]
        back = tuple((a, c, not ccw) for a, (_, c, ccw) in reversed(list(zip(starts, self.segments))))
        return replace(self, segments=back)

    def points(self):
        out = [self.start]
        for end, c, ccw in self.segments:
            start = out[-1]
            if c is not None:
                r = abs(start - c)
                check(r >= 0.01 and abs(r - abs(end - c)) < 0.00001, "Arc radius or center invalid")
                sign = 1 if ccw else -1
                sweep = (sign * phase((end - c) / (start - c))) % tau if abs(end - start) > 1e-7 else tau
                n = max(2, ceil(sweep / min(pi / 12, 2 * acos(max(-1, 1 - TOL / r)))))
                check(n <= 10000, "Arc radius too large")
                # Include exact cardinal extrema for the lower-left datum and stock checks.
                angles = [sweep * i / n for i in range(1, n)]
                for i in range(4):
                    t = (sign * (i * pi / 2 - phase(start - c))) % tau
                    if 1e-9 < t < sweep - 1e-9 and abs(t * n / sweep - round(t * n / sweep)) > 1e-8:
                        angles.append(t)
                out.extend(c + (start - c) * rect(1, sign * t) for t in sorted(angles))
            out.append(end)
        return out

    def moves(self, feed, percent):
        def coord(p):
            return xy(p.real, p.imag)

        out = ["G0 " + coord(self.start if self.entry is None else self.entry)]
        if self.entry is not None:
            out.append("G1 " + coord(self.start))
            if self.in_center is not None:
                ij = self.in_center - self.entry
                out[-1] = (
                    f"G{3 if self.lead_ccw else 2} {coord(self.start)} I{ij.real:.6f} J{ij.imag:.6f}"
                )
        pos = self.start
        for end, c, ccw in self.segments:
            if c is None:
                check(abs(end - pos) > 0.00001, "Zero length edge")
                out.append("G1 " + coord(end))
            else:
                ij = c - pos
                out.append(f"G{3 if ccw else 2} {coord(end)} I{ij.real:.6f} J{ij.imag:.6f}")
            pos = end
        if self.exit is not None:
            out.append("G1 " + coord(self.exit))
            if self.out_center is not None:
                ij = self.out_center - pos
                out[-1] = f"G{3 if self.lead_ccw else 2} {coord(self.exit)} I{ij.real:.6f} J{ij.imag:.6f}"
        if percent < 100:
            out[1] += f" F{feed * (percent / 100 if self.slow else 1):.3f}"
        return tuple(out)


def line(p):
    return p, None, False


def circle(c, r, inside, slow=False):
    check(r >= 0.01, "Diameter too small for kerf")
    p = c - r * 1j
    return Curve(p, ((p, c, inside),), inside, slow=slow)


def leads(curve, a, b):
    """Material is always to the right of a correctly wound cut."""
    if not (a or b):
        return curve
    p = curve.start
    end, c, ccw = curve.segments[0]
    t = unit(end - p if c is None else (p - c) * (1j if ccw else -1j))
    check(
        max(a, b)
        <= (
            abs(end - p)
            if c is None and len(curve.segments) < 40
            else abs(p - c)
            if c is not None
            else 6000
        ),
        "Lead too long at start edge",
    )
    entry = p + t * (-1 + 1j) * a / sqrt(2) if a else None
    exit = p + t * (1 + 1j) * b / sqrt(2) if b else None
    path = outline(curve.points())
    for z in (entry, exit):
        if z is not None:
            check(
                all(path.contains(qpoint(p + (z - p) * i / 16)) == curve.inside for i in range(1, 17)),
                "Lead crosses finished profile",
            )
    return replace(curve, entry=entry, exit=exit)


def polygon(vertices, inside, delta, corners=None):
    """CCW stock outline, parallel offset edges, tangent rounds or chamfers."""
    if area(vertices + [vertices[0]]) < 0:
        vertices.reverse()
    edges = [unit(b - a) for a, b in zip(vertices, vertices[1:] + vertices[:1])]
    pieces = []
    for i, p in enumerate(vertices):
        u, v = edges[i - 1], edges[i]
        bis = u + v
        check(abs(bis) > 1e-5, "Angle too acute")
        shift = -2j * delta / bis.conjugate()
        tip = p + shift
        style, r = corners.get(i, ("Sharp", 0)) if corners else ("Sharp", 0)
        if style == "Sharp":
            pieces.append((tip, line(tip)))
            continue
        check(r > 0, "Corner radius must be positive")
        half = (pi - phase(v / u)) / 2
        check(0 < half < pi / 2, "Corner angle invalid")
        if style == "Chamfer":
            d = r + abs(shift) * (1 - sin(half)) / cos(half) * (1 if delta > 0 else -1)
            check(d > 0, "Chamfer too small for kerf")
            pieces.append((tip - d * u, line(tip + d * v)))
        elif style == "Scoop":
            check(abs(half - pi / 4) < 1e-6 and r - delta > abs(delta), "Scoop too small for kerf")
            d = sqrt((r - delta) ** 2 - delta**2)
            pieces.append((p - u * (d + 1j * delta), (p + v * (d - 1j * delta), p, False)))
        else:
            radius = r + delta
            check(radius >= 0.01, "Corner radius too small for kerf")
            d = radius * cos(half) / sin(half)
            pieces.append((tip - d * u, (tip + d * v, tip - d * u + u * 1j * radius, True)))
    for i, (p, _) in enumerate(pieces):
        check(
            ((p - pieces[i - 1][1][0]) / edges[i - 1]).real > 0.0001,
            "Corner, kerf or angle consumes an edge",
        )
    mid = (pieces[0][1][0] + pieces[1][0]) / 2
    segments = []
    for p, seg in pieces[1:] + pieces[:1]:
        segments.append(line(p))
        if abs(p - seg[0]) > 1e-7:
            segments.append(seg)
    segments.append(line(mid))
    if not inside:
        starts = [mid] + [p for p, _, _ in segments[:-1]]
        segments = [(start, c, not ccw) for start, (_, c, ccw) in reversed(list(zip(starts, segments)))]
    return Curve(mid, tuple(segments), inside)


def chain(values, scale):
    p, steps = 0j, []
    for seg in values:
        mode = seg["mode"]
        if "Polar" in mode:
            check(seg["length"] > 0, "Length must be positive")
        end = (
            p + rect(seg["length"] * scale, radians(seg["bearing"]))
            if "Polar" in mode
            else complex(seg["ex"], seg["ey"]) * scale
        )
        chord = end - p
        u = unit(chord)
        center, ccw = None, seg["sense"] == "CCW"
        if mode == "Three points":
            a = complex(seg["mx"], seg["my"]) * scale - p
            det = 2 * cross(a, chord)
            check(abs(det) > 0.00001, "Through point must be off the chord")
            center = p + 1j * (a * abs(chord) ** 2 - chord * abs(a) ** 2) / det
            check(abs(center - p) < 100000, "Through point nearly collinear")
            ccw = det > 0
        elif "radius" in mode:
            r = seg["arc_r"] * scale
            check(abs(r) >= abs(chord) / 2, "Arc |radius| must be at least half the chord")
            center = (p + end) / 2 + 1j * u * sqrt(r * r - abs(chord) ** 2 / 4) * (
                1 if ccw == (r > 0) else -1
            )
        steps.append((end, center, ccw))
        p = end
    return Curve(0j, tuple(steps), False)


def triangle(v, scale):
    mode = v["triangle"]
    a, b, c = [v[x] * scale for x in ("a", "b", "c")]
    A, B = radians(v["alpha"]), radians(v["beta"])
    if mode == "SSS":
        check(min(a, b, c) > 0 and abs(b - c) < a < b + c, "Sides must satisfy triangle inequality")
        A = acos((b * b + c * c - a * a) / (2 * b * c))
    elif mode != "SAS":
        check(A > 0 and B > 0 and A + B < pi, "Angles must total less than 180°")
        if mode == "AAS":
            c = a * sin(A + B) / sin(A)
        b = c * sin(B) / sin(A + B)
    check(0 < A < pi and min(b, c) > 0, "Angle A or side invalid")
    z = rect(b, A)
    a = abs(z - c)
    pivot = (b * c + c * z) / (a + b + c)
    return [-pivot, c - pivot, z - pivot]


def generate(v, scale, kerf, small):
    """Return local geometry before placement. No controller access."""
    if "spec" in v:
        from fabrication import build

        return build(v, scale, kerf, small)
    name = v["shape"]
    w, h, r = (v[n] * scale for n in ("width", "height", "radius"))
    inside = v["side"] == "Internal"
    delta = (-1 if inside else 1) * kerf / 2
    if name == "Line / arc":
        check(kerf == 0, "Line / arc uses the centerline • set kerf to 0")
        return [chain(v["segments"], scale)]
    if name in ("Ring", "Flange", "Bolt pattern", "Circle"):
        if name == "Circle":
            d = v["diameter"] * scale
            check(d > 0, "Diameter must be positive")
            return [circle(0j, d / 2 + delta, inside, inside and d <= small)]
        od, bore, pcd, d = [v[k] * scale for k in ("outer", "inner", "pitch", "hole")]
        circles = []
        if name != "Bolt pattern":
            check(od - bore > 2 * kerf, "Bore conflicts with rim")
            circles.append(circle(0j, (bore - kerf) / 2, True, bore <= small))
        if name != "Ring":
            n = int(v["holes"])
            check(2 <= n <= 120, "Holes must be 2–120")
            sweep = v["sweep"]
            check(0 < sweep <= 360, "Sweep must be 0–360°")
            step = radians(sweep) / (n if sweep == 360 else n - 1)
            check(pcd * sin(min(step, tau - step * (n - 1)) / 2) > d + kerf, "Pitch Ø • holes too close")
            if name == "Flange":
                check(min(od - pcd, pcd - bore) > d + 2 * kerf, "Pitch Ø conflicts with bore or rim")
            for i in range(n):
                circles.append(
                    circle(
                        rect(pcd / 2, radians(v["start"]) + step * i), (d - kerf) / 2, True, d <= small
                    )
                )
        if name != "Bolt pattern":
            circles.append(circle(0j, (od + kerf) / 2, False))
        return circles
    if name in ("Rectangle", "Rounded rectangle", "Slot", "Ellipse", "Gusset", "Triangle"):
        check(
            min(w, h) > 0 or (name == "Triangle" and v["triangle"] != "Base + height"),
            "Width and height must be positive",
        )
    if name == "Rectangle":
        pts = [complex(x * w, y * h) / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        corners = {i: (v["corner" + str(i)], v["r" + str(i)] * scale) for i in range(4)}
        return [polygon(pts, inside, delta, corners)]
    if name == "Gusset":
        check(0 < v["incline"] < 180, "Included angle must be between 0 and 180°")
        return [polygon([0j, w, rect(h, radians(v["incline"]))], inside, delta, {0: (v["treatment"], r)})]
    if name == "Star":
        n, outer, inner = int(v["points"]), v["outer"] * scale / 2, v["inner"] * scale / 2
        check(3 <= n <= 100 and 0 < inner < outer * cos(pi / n), "Star • check points and root Ø")
        pts = [rect(inner if i % 2 else outer, i * pi / n) for i in range(2 * n)]
        return [polygon(pts, inside, delta)]
    if name == "Ellipse":
        check(min(w, h) ** 2 / (2 * max(w, h)) + delta > 0.01, "Kerf exceeds ellipse curvature")
        n = max(40, ceil(pi / acos(1 - min(0.9, TOL / max(w, h)))))
        return [
            polygon(
                [complex(w * cos(i * tau / n), h * sin(i * tau / n)) / 2 for i in range(n)], inside, delta
            )
        ]
    if name == "Sector":
        t = radians(v["sweep"])
        check(0 < t < tau and r + delta > abs(delta), "Sector • check radius, sweep and kerf")
        tip = rect(-delta / sin(t / 2), t / 2)
        b = complex(sqrt((r + delta) ** 2 - delta**2), -delta)
        c = b.conjugate() * rect(1, t)
        check(b.real > tip.real and 0 < t + 2 * phase(b.conjugate()) < tau, "Sweep too narrow for kerf")
        m = (tip + b) / 2
        segments = (
            (line(b), (c, 0j, True), line(tip), line(m))
            if inside
            else (line(tip), line(c), (b, 0j, False), line(m))
        )
        return [Curve(m, segments, inside)]
    if name == "Triangle" and v["triangle"] != "Base + height":
        return [polygon(triangle(v, scale), inside, delta)]
    if name == "Slot":
        check(w > h, "Overall L must exceed End Ø")
    if name == "Rounded rectangle":
        check(0 < r <= h / 2 and r < w / 2, "Radius must fit both edges")
    # Reuse the original tested rounded rectangle, slot, isosceles and polygon equations.
    data = dict(
        v,
        x=0,
        y=0,
        angle=0,
        lead_in=0,
        lead_out=0,
        kerf=kerf,
        feed=1,
        width=w,
        height=h,
        radius=r,
        diameter=v["diameter"] * scale,
    )
    if name == "Polygon":
        n = v["sides"]
        check(3 <= n <= 100, "Sides must be 3–100")
        data["diameter"] /= (1, cos(pi / n), sin(pi / n))[POLYGONS.index(v["polygon"])]
    result = []

    def receive(start, segments, inside):
        result.append(Curve(start, segments, inside))

    shape_job(name, data, "G54", receive)
    return result


def feature(v, scale, settings):
    nominal = generate(v, scale, 0, settings["small"])
    cuts = generate(v, scale, settings["kerf"], settings["small"])
    if "spec" in v:
        from fabrication import process_mode, approach

        if process_mode(v):
            check(
                not (settings["lead_in"] or settings["lead_out"]),
                "Chain uses its own lead • set PROCESS leads to zero",
            )
        else:
            if settings.get("reflect_path"):
                cuts = [c.reversed_loop() for c in cuts]
                nominal = [c.reversed_loop() for c in nominal]
            cuts = [approach(c, v["spec"], settings) for c in cuts]
    elif settings.get("reflect_path") and v["shape"] != "Line / arc":
        # Reverse after creating the scrap-side leads so their lengths stay independent.
        normal = cuts
        cuts = []
        for c in normal:
            rev = leads(c, settings["lead_out"], settings["lead_in"]).reversed_loop()
            cuts.append(replace(rev, entry=rev.exit, exit=rev.entry))
        nominal = [c.reversed_loop() for c in nominal]
    elif v["shape"] == "Line / arc":
        check(not (settings["lead_in"] or settings["lead_out"]), "Line / arc • draw leads as segments")
    else:
        cuts = [leads(c, settings["lead_in"], settings["lead_out"]) for c in cuts]
    origin = 0j
    if v["origin"] == "Lower left" and v["shape"] != "Line / arc":
        points = [p for curve in nominal for p in curve.points()]
        origin = complex(min(z.real for z in points), min(z.imag for z in points))

    def place(z):
        return (z - origin) * rect(1, radians(v["rotate"])) + scale * complex(v["ux"], v["uy"])

    return [(n.transform(place), c.transform(place)) for n, c in zip(nominal, cuts)]
