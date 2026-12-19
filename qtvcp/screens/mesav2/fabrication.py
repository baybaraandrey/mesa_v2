"""Metric template contours in the existing Curve model. Positive Y is up on the scan."""

from cmath import rect
from dataclasses import replace
from math import acos, sqrt, pi, tau, radians, isfinite, sin, cos
from profiles_xy import Curve, check, area, circle, polygon, line, unit, cross
from catalog import active_fields, LIBRARY, COUNTS, CHOICES, ANGLES, SIGNED

P = complex


def path(points, inside=False, closed=True):
    """An arc node is (end, centre, ccw). Plain nodes are straight moves."""
    first = prev = points[0]
    seg = []
    for pt in points[1:] + ([first] if closed else []):
        node = pt if isinstance(pt, tuple) else line(pt)
        if abs(prev - node[0]) > 1e-7 or node[1] is not None:
            seg.append(node)
        prev = node[0]
    check(seg, "Empty profile")
    c = Curve(first, tuple(seg), inside)
    if closed and (area(c.points()) > 0) != inside:
        c = c.reversed_loop()
    return c


def offset(curve, k):
    """Offset line/circle primitives to the left of travel. Intersect adjacent offsets locally."""
    if not k:
        return curve
    if len(curve.segments) == 1:
        z, o, ccw = curve.segments[0]
        r = abs(z - o) + (-k if ccw else k)
        check(r >= 0.01, "Opening smaller than kerf")
        z = o + unit(z - o) * r
        return replace(curve, start=z, segments=((z, o, ccw),))
    edges = []
    a = curve.start
    for b, c, ccw in curve.segments:
        if c is None:
            d = k * 1j * unit(b - a)
            edges.append((a + d, b + d, None))
        else:
            r = abs(b - c) + (-k if ccw else k)
            check(r >= 0.01, "Kerf consumes an arc")
            edges.append((c + unit(a - c) * r, c + unit(b - c) * r, c))
        a = b

    def join(one, two):
        a, b, c = one
        d, e, f = two
        if abs(b - d) < 1e-6:
            return b
        if c is None and f is None:
            det = cross(b - a, e - d)
            check(abs(det) > 1e-8, "Folded corner")
            return a + (b - a) * cross(d - a, e - d) / det
        if c is None or f is None:
            if c is not None:
                a, b, c, d, e, f = e, d, f, b, a, c
            u = unit(b - a)
            mid = a + u * ((f - a) / u).real
            h = abs(d - f) ** 2 - abs(mid - f) ** 2
        else:
            dist = abs(f - c)
            u = 1j * unit(f - c)
            mid = c + unit(f - c) * (abs(b - c) ** 2 - abs(d - f) ** 2 + dist**2) / (2 * dist)
            h = abs(b - c) ** 2 - abs(mid - c) ** 2
        check(h >= -1e-6, "Kerf removes tangency")
        span = u * sqrt(max(0, h))
        return min((mid + span, mid - span), key=lambda p: abs(p - b) + abs(p - d))

    starts = [join(edges[i - 1], e) for i, e in enumerate(edges)]
    steps = []
    for i, (a, b, c) in enumerate(edges):
        end = starts[(i + 1) % len(edges)]
        check(((end - starts[i]) / (b - a)).real > 1e-7, "Kerf consumes an edge")
        steps.append((end, c, curve.segments[i][2]))
    return replace(curve, start=starts[0], segments=tuple(steps))


def turn(c, angle=0, shift=0j):
    u = rect(1, radians(angle))
    return c.transform(lambda z: z * u + shift)


def box(w, h, r=0, inside=False, style="Round", corners=None):
    check(min(w, h) > 0 and 0 <= r < min(w, h) / 2, "Corner exceeds half side")
    return polygon(
        [P(-w, -h) / 2, P(w, -h) / 2, P(w, h) / 2, P(-w, h) / 2],
        inside,
        0,
        corners if corners is not None else {i: (style, r) for i in range(4) if r},
    )


def slot(w, h, inside=True):
    check(min(w, h) > 0, "Slot width and length must be positive")
    if w == h:
        return circle(0j, w / 2, inside)
    if w < h:
        return turn(slot(h, w, inside), 90)
    a = (w - h) / 2
    b = h * 0.5j
    return path([-b, a - b, (a + b, a, True), -a + b, (-a - b, -a, True)], inside)


def segment(inner, outer, a, b, start=0, end=0):
    check(0 < inner < outer and 0 < b - a < 360, "Check radii and angle range")
    u, v = rect(1, radians(a)), rect(1, radians(b))
    return path(
        [
            u * (inner - start * 1j),
            u * (outer - start * 1j),
            u * outer,
            (v * outer, 0j, True),
            v * (outer + end * 1j),
            v * (inner + end * 1j),
            v * inner,
            (u * inner, 0j, False),
        ]
    )


def process_mode(v):
    if "spec" not in v:
        return False
    return (
        LIBRARY[v["shape"]].family == "Chain"
        and v["spec"].get("route", "Chain diagram") == "Chain diagram"
    )


def blocked(v):
    if not process_mode(v):
        return ""
    return {
        "05": "Shared centreline",
        "07": "Multiple torches",
        "15": "Common diagonal",
        "47": "Linked paired cuts",
        "48": "Continuous row return",
    }.get(v["shape"][:2], "")


def process(code, v, k):
    """One continuous trace per row sequence. Never concatenate independent PHC programs."""
    w = v.get("w", v.get("d", 0)) + 2 * k
    h = v.get("h", v.get("d", 0)) + 2 * k
    s = v["s"]
    lead = v.get("stream", s)
    n = v.get("repeats", 2)
    check(0 < n <= 120 and min(s, lead) > 0, "Enter positive scrap, repeat count and approach")
    check(min(w, h) > 2 * k, "Chain dimensions must be positive")
    check(code != "04" or s < h, "Scrap must be smaller than row height")
    side = 1 if v["plate"] == "Left" else -1
    pts = []
    if code in ("04", "06"):
        pts = [w / 2 + s - 1j * lead]
        for j in range(n):
            y = 1j * j * (h + s)
            if code == "04":
                corner = w / 2 + y + h * 1j
                pts += [corner + s * (1 - 1j), corner, w / 2 + y, -w / 2 + y, -w / 2 + y + h * 1j, corner]
            else:
                c = y + h * 0.5j
                x = c + w / 2
                pts += [x + s, x, (x, c, False)]
            pts.append(pts[-1][0] + s * (1 + 1j) if code == "06" else corner + s)
        pts.append(pts[-1] + 1j * lead)
    elif code == "05":
        pts = [-1j * lead]
        for j in range(n):
            y = 1j * j * (h + s)
            pts += [
                y,
                y + side * w,
                y + side * w + 1j * h,
                y + 1j * h,
                y,
                y - side * w,
                y - side * w + 1j * h,
                y + 1j * h,
            ]
        pts.append(pts[-1] + 1j * lead)
    elif code == "07":
        # The return cuts point back to the plate corner. Dashed cross-rail moves are rapids.
        y0 = -(h * n + s * (n - 1)) * 0.5j
        return [
            path(
                [
                    y0 + 1j * j * (h + s) - side * w / 2 - (0 if j else lead) * 1j,
                    y0 + 1j * (j * (h + s) + h) - side * w / 2,
                    y0 + 1j * (j * (h + s) + h) + side * w / 2,
                ],
                closed=False,
            )
            for j in range(n)
        ]
    elif code == "15":
        b = v["bevel"]
        check(2 * b < min(w, h), "Bevel too large")
        pts = [0j, w + h * 1j, w + b * 1j, w - b, 0j]
        pts.extend([(h - b) * 1j, b + h * 1j, w + h * 1j])
        pts.extend(
            [
                w + 1j * (h + s),
                1j * (h + s + h),
                1j * (h + s + b),
                b + 1j * (h + s),
                w + 1j * (h + s),
                w + 1j * (2 * h + s - b),
                w - b + 1j * (2 * h + s),
                1j * (2 * h + s),
            ]
        )
        if side < 0:
            pts = [-z.conjugate() for z in pts]
    else:
        a, b = v["leg"], v["arm"]
        check(a < w and b < h, "Leg thickness exceeds bracket")
        if code == "47":
            check(2 * a + s < w, "Pair too wide. Use 48")
        pts = [w + lead + 1j * b, w + 1j * b, w, 0j, h * 1j, a + h * 1j, a + b * 1j, w + 1j * b]
        if code == "47":
            top = h + b + s
            pts.extend(
                [
                    P(w, b + s),
                    P(w, top),
                    top * 1j,
                    P(0, top - b),
                    P(w - a, top - b),
                    P(w - a, b + s),
                    P(w, b + s),
                ]
            )
        else:
            # Second bracket on the same side rail, showing the torch-on link.
            rise = 1j * (h + s)
            pts.extend([pts[0] + 1j * lead] + [z + rise for z in pts])
        pts.append(pts[-1] + lead * (1 + 1j))
    c = path(pts, closed=False)
    if code in ("47", "48"):
        c = replace(c, plate_guide=c.start + (lead if side == 1 else -w - lead) - 1j * b)
    if code in ("04", "05", "06"):
        # The plate corner changes the illustrative approach. LinuxCNC owns the actual rapid.
        c = replace(c, plate_guide=c.start + (side * w if code == "05" else s if side == 1 else -w - s))
    bb = c.points()
    center = (
        P(
            min(z.real for z in bb) + max(z.real for z in bb),
            min(z.imag for z in bb) + max(z.imag for z in bb),
        )
        / 2
    )
    return turn(c, shift=-center)


def dimensions(template, v):
    check(v.keys() == template.defaults.keys(), "Unexpected template fields")
    for key, val in v.items():
        if key in CHOICES:
            check(val in CHOICES[key], key)
        elif type(template.defaults[key]) == bool:
            check(type(val) is bool, key)
        else:
            check(
                type(val) in (float, int) and isfinite(val) and abs(val) <= 6000,
                key + " • dimension range",
            )
            if key in COUNTS:
                check(type(val) is int and 0 <= val <= 120, key + " • count")
            if key not in SIGNED | ANGLES:
                check(val >= 0, key + " • negative dimension")
    return v


def build(feature, scale, kerf, small):
    t = LIBRARY[feature["shape"]]
    v = dimensions(t, feature["spec"])
    code = t.code
    if process_mode(feature):
        c = process(code, v, kerf / 2 / scale)
        return [x.transform(lambda z: z * scale) for x in (c if isinstance(c, list) else [c])]
    out = []

    def hole(d, z=0j, optional=False):
        if d or not optional:
            check(d > 0, "Hole diameter must be positive")
            out.append(circle(z, d / 2, True, d * scale <= small))

    def bolts(suffix=""):
        n = v["n" + suffix]
        check(n <= 99, "Bolt count exceeds 99")
        check(not n or v["pcd" + suffix] > 0, "Enter a positive bolt circle diameter")
        for i in range(n):
            hole(
                v["bolt" + suffix],
                rect(v["pcd" + suffix] / 2, radians(v["clock" + suffix]) + tau * i / n),
            )

    def centered(nodes, centre=0j):
        out.append(turn(path(nodes), shift=-centre))

    w, h, d, r = v.get("w", 0), v.get("h", 0), v.get("d", 0), v.get("r", 0)
    a, b = v.get("a", w), v.get("b", w)
    sh, depth = v.get("sh", 0), v.get("dep", 0)
    active = active_fields(v)
    for key in ("w", "h", "od", "a", "b", "length", "dia", "low", "lheight", "rheight", "leg", "arm"):
        if key in active:
            check(v[key] > 0, key + " • enter positive dimension")
    if code == "01":
        check(
            v["first"] in (1, 3, 7, 9) and 0 <= v["leadangle"] <= 90,
            "Corner 1, 3, 7 or 9 and lead angle 0–90°",
        )
        nodes = [P(x * w, y * h) / 2 for x, y in [(-1, -1), (-1, 1), (1, 1), (1, -1)]]
        idx = [7, 1, 3, 9].index(v["first"])
        out.append(path(nodes[idx:] + nodes[:idx]))
    elif code in ("02", "03", "08", "S12"):
        if code in ("03", "08", "S12"):
            hole(v["bore"], optional=code != "03")
        if code in ("08", "S12"):
            bolts()
        if code == "S12":
            bolts("2")
        if v.get("form") == "Rounded plate":
            out.append(box(w, h, r))
        else:
            out.append(circle(0j, v.get("od", d) / 2, False))
        if code in ("02", "03"):
            keys = [6, 3, 2, 1, 4, 7, 8, 9]
            check(v["first"] in keys, "Choose a start key 1–9 except 5")
            out = [turn(c, 90 + 45 * keys.index(v["first"])) for c in out]
    elif code == "09":
        out.append(segment(v["bore"] / 2, v["od"] / 2, 45, 405 - v["cutangle"]))
    elif code == "10":
        out.append(segment(v["ir"], v["rad"], v["deg"], v["enddeg"]))
    elif code in ("11", "12", "13", "14"):
        R = w / 2 if code in ("11", "12") else r
        center = P(w / 2 - v["off"] if code == "13" else 0, R)
        check(0 < R <= w / 2 - abs(center.real) and h > R + sh, "Lug radius or shoulder too large")
        left, right = P(-w / 2, h), P(w / 2, h)

        def tangent(z, sign):
            a = z - center
            check(abs(a) > R, "No lug tangent")
            return center + a * P(R * R, sign * R * sqrt(abs(a) ** 2 - R**2)) / (abs(a) ** 2)

        u = right - sh * 1j
        z = left - sh * 1j
        nodes = [right, u, tangent(u, -1), (tangent(z, 1), center, False), z, left]
        if code == "12":
            t0 = v["t"]
            check(0 < t0 < R, "Wall must be less than radius")
            nodes += [left + t0, center - R + t0, (center + R - t0, center, True), right - t0]
        else:
            hole(d, center - h * 0.5j, True)
        centered(nodes, h * 0.5j)
    elif code == "15":
        g = v["s"]
        check(g > 2 * kerf / scale and 2 * v["bevel"] < min(w, h), "Check bevel and scrap")
        pts = [0j, w, h * 1j]
        tri = polygon(pts, False, 0, {0: ("Chamfer", v["bevel"])} if v["bevel"] else {})
        sep = unit(h + 1j * w) * g / 2
        tri = turn(tri, shift=-P(w, h) / 2 - sep)
        if v["plate"] == "Left":
            tri = tri.transform(lambda z: -z.conjugate(), True).reversed_loop()
        out.extend([tri, turn(tri, 180)])
    elif code in ("16", "17", "18", "19", "20", "21", "S03"):
        saddle = code == "S03"
        if saddle:
            r = v["dia"] / 2 + v["clr"]
            depth = v["seat"]
            foot = v["foot"]
            a = b = w + 2 * foot
            for sign in (-1, 1):
                check(v["slot"] >= v["fix"] > 0 and v["slot"] < foot, "Fixings must fit feet")
                out.append(turn(slot(v["slot"], v["fix"]), shift=P(sign * (w + foot) / 2, -h / 4)))
        check(0 < depth < h and min(a, b) > 0, "Check support width and depth")
        nodes = [P(a / 2, h), P(b / 2, 0)]
        if code in ("16", "17", "S03"):
            check(0 < depth <= r, "Seat depth exceeds radius")
            q = sqrt(2 * r * depth - depth**2)
            check(2 * q < (w if saddle else b), "Seat exceeds width")
            nodes.extend([q, (-q, (depth - r) * 1j, True)])
        else:
            q = v["neck"] / 2
            check(0 < q < b / 2, "Collar width invalid")
            if code in ("18", "19"):
                nodes = [
                    P(a / 2, h),
                    P(b / 2, depth),
                    P(q, depth),
                    q,
                    -q,
                    P(-q, depth),
                    P(-b / 2, depth),
                    P(-a / 2, h),
                ]
            else:
                nodes.extend([q, P(q, depth), P(-q, depth), -q])
        if code not in ("18", "19"):
            nodes.extend([-b / 2, P(-a / 2, h)])
        if saddle:
            # A stepped base with two low feet.
            nodes = (
                [P(a / 2, h), P(a / 2, h * 0.55), P(w / 2, h * 0.55), w / 2]
                + nodes[2:-2]
                + [-w / 2, P(-w / 2, h * 0.55), P(-a / 2, h * 0.55), P(-a / 2, h)]
            )
            out.append(turn(path(nodes), 180, h * 0.5j))
        else:
            centered(nodes, h * 0.5j)
    elif code in ("22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32"):
        if code == "31":
            eq = v["sym"]
            L, R, B, T = [v["bottom"] if eq else v[k] for k in ("left", "right", "bottom", "top")]
            check(min(L, R, B, T) > 0 and L + R < w and B + T < h, "Frame walls overlap")

            def corners(prefix, style):
                return {
                    i: (style, val)
                    for i, j in enumerate((1, 4, 3, 2))
                    if (val := v[prefix + str(1 if eq else j)])
                }

            style = "Chamfer" if v["bevelled"] else "Round" if v["convex"] else "Scoop"
            out.append(
                turn(
                    box(w - L - R, h - B - T, inside=True, corners=corners("z", "Round")),
                    shift=P(L - R, B - T) / 2,
                )
            )
            out.append(box(w, h, corners=corners("q", style)))
        else:
            if "innerw" in v:
                out.append(box(v["innerw"], v["innerh"], v.get("ir", 0), True))
            if "d" in v:
                hole(d, optional=True)
            out.append(
                box(
                    w,
                    h,
                    v.get("bevel", r),
                    code == "32",
                    "Chamfer" if "bevel" in v else "Scoop" if code in ("24", "28") else "Round",
                )
            )
    elif code in ("33", "34"):
        check(h > w if code == "33" else w > h, "Check vertical or horizontal slot dimensions")
        out.append(slot(w, h))
    elif code == "35":
        hole(d)
    elif code in ("36", "37", "38", "39", "40", "41", "42"):
        shift = v.get("offset", 0)
        if code == "36":
            y = v["rightsh"]
            check(0 < y < h and 0 < sh < h and 0 < shift and b + shift > a, "Check beam shoulders")
            nodes = [0j, b, P(b + shift, h - sh), P(b + shift, h), P(b + shift - a, h), y * 1j]
        elif code in ("37", "38"):
            check(0 <= sh < h, "Shoulder exceeds height")
            nodes = [-b / 2, b / 2, P(a / 2, h - sh), P(a / 2, h), P(-a / 2, h), P(-a / 2, h - sh)]
        elif code in ("39", "41"):
            nodes = [P(0, h), P(a, h), b - shift, -shift]
        elif code == "40":
            h = v["rheight"]
            check(0 < b < a and 0 < v["lheight"] < h, "Invalid bevel")
            nodes = [0j, b, P(a, h - v["lheight"]), P(a, h), h * 1j]
        else:
            h = v["lheight"]
            check(
                abs(a - v["low"] - v["lh"] - v["rh"]) < 1e-5 and abs(h - v["rise"] - v["rheight"]) < 1e-5,
                "Require A=B+E+G and D=C+F",
            )
            nodes = [P(0, h), P(a, h), a - v["rh"], P(v["lh"], v["rise"])]
        centered(nodes, P(min(z.real for z in nodes) + max(z.real for z in nodes), h) / 2)
    elif code in ("43", "44", "45", "S09"):
        if code == "S09":
            w, h = v["length"], w
        out.append(box(w, h, 0 if v.get("finish") == "Sharp" else r, style=v.get("finish", "Round")))
        nx = v.get("nx", v.get("n", 2))
        ny = v.get("ny", 1 if code == "44" else 2)
        check(nx <= 99 and ny <= 99 and nx * ny <= 1000, "Grid count exceeds limit")
        for j in range(ny):
            for i in range(nx):
                z = P(
                    (i - (nx - 1) / 2) * v.get("px", v.get("pitch", 0)),
                    (j - (ny - 1) / 2) * v.get("py", 0),
                )
                if code in ("43", "45"):
                    hole(v["bolt"], z)
                else:
                    length = v.get("sy", v.get("slot"))
                    check(length >= v["sw"], "Slot length below width")
                    out.append(
                        turn(slot(v["sw"], length), 90 if v.get("align") == "Horizontal" else 0, z)
                    )
        hole(v.get("bore", 0), optional=True)
    elif code == "46":
        R, S = v["lrad"], v["rrad"]
        span = w - R - S
        check(min(R, S) > 0 and span > abs(R - S), "No common external tangents")
        normal = rect(1, acos((R - S) / span))
        l = R - w / 2
        right = w / 2 - S
        centered(
            [
                l + normal * R,
                right + normal * S,
                (right + normal.conjugate() * S, right, False),
                l + normal.conjugate() * R,
                (l + normal * R, l, False),
            ]
        )
        if v["ld"]:
            hole(v["ld"], v["lx"] - w / 2)
            hole(v["rd"], v["lx"] - w / 2 + v["dist"], True)
    elif code in ("47", "48"):
        x, y = v["leg"], v["arm"]
        check(0 < x < w and 0 < y < h, "Leg exceeds L")
        g = v["s"]
        if code == "47":
            check(2 * x + g < w and y + g < h, "Use bracket 2 or reduce legs")
        c = turn(
            path([0j, w, w + y * 1j, x + y * 1j, x + h * 1j, h * 1j]),
            shift=-P(w, h if code == "48" else h + y + g) / 2,
        )
        out.append(c)
        if code == "47":
            out.append(turn(c, 180))
        if v["plate"] == "Right":
            out.reverse()
    elif code in ("49", "50"):
        R = v["od"] / 2
        H = v["t"] / 2
        sep = v["dist"]
        L = R if code == "49" else H
        check(0 < H < R and r >= 0, "Check neck and outer radius")
        gap = sqrt((R + r) ** 2 - (H + r) ** 2)
        start = gap if code == "49" else 0
        check(sep > gap + start, "Centres too close for neck")
        x = sep - gap
        f = P(x, H + r)
        e = P(start, H + r)
        a = sep + unit(f - sep) * R
        b = unit(e) * L
        pts = [P(start, H), P(x, H)]
        if r:
            pts.append((a, f, True))
        pts += [(a.conjugate(), sep, False)]
        if r:
            pts.append((P(x, -H), f.conjugate(), True))
        pts += [P(start, -H)]
        if r and start:
            pts.append((b.conjugate(), e.conjugate(), True))
        pts.append((b, 0j, False))
        if r and start:
            pts.append((P(start, H), e, True))
        shift = (sep + R - L) / 2
        if v["entry"] == "P1":
            # Split the right lobe at its upper 45 degree radial position.
            q = sep + rect(R, pi / 4)
            i = pts.index((a.conjugate(), sep, False))
            pts = [q] + pts[i:] + pts[1:i] + [(q, sep, False)]
        elif v["entry"] == "P2":
            q = P(x, H)
            pts = [q] + pts[2:] + [pts[0]]
        centered(pts, shift)
        hole(v["bore"], sep - shift, True)
    else:
        ship(code, v, out, hole, scale, kerf)
    result = []
    for c in out:
        c = c.transform(lambda z: z * scale)
        c = offset(c, kerf / 2)
        if v.get("direction") == "CCW":
            c = c.reversed_loop()
        simple(c)
        result.append(c)
    return result


def ship(code, v, out, hole, scale, kerf):
    w, h = v.get("w", 0), v.get("h", 0)
    r = v.get("r", 0)
    R = v.get("od", 0) / 2
    if code == "S01":
        a = v["dia"] / 2 + v["clr"]
        c = P(v["exx"], v["eyy"])
        half = v["split"] / 2
        if not half:
            out.append(circle(0j, R, False) if v["form"] == "Round" else box(w, h, r))
            hole(2 * a, c)
        else:
            check(0 < half < a and v["split"] * scale > kerf, "Split width must fit opening and kerf")
            pt = c + sqrt(a * a - half**2)
            y = c.imag
            if v["form"] == "Round":
                check(abs(c) + a < R, "Opening extends outside rim")
                top = P(sqrt(R**2 - (y + half) ** 2), y + half)
                bot = P(sqrt(R**2 - (y - half) ** 2), y - half)
                pts = [bot, (top, 0j, False)]
            else:
                check(
                    abs(y) + half < h / 2 - r and abs(y) + a < h / 2 and abs(c.real) + a < w / 2,
                    "Split must meet straight edge",
                )
                base = box(w, h, r)
                # Break the clockwise right edge and insert the bore and radial channel.
                pts = [base.start]
                for end, centre, ccw in base.segments:
                    if centre is None and abs(end.real - w / 2) < 1e-6 and end.imag < 0:
                        pts.extend(
                            [
                                P(w / 2, y + half),
                                pt + half * 1j,
                                (pt - half * 1j, c, True),
                                P(w / 2, y - half),
                            ]
                        )
                    pts.append((end, centre, ccw))
                out.append(path(pts))
                return
            out.append(path(pts + [pt + half * 1j, (pt - half * 1j, c, True)]))
    elif code == "S02":
        a = v["bore"] / 2
        g = v["gap"] / 2
        check(0 < g < a < R and 2 * g * scale > 2 * kerf, "Check split gap and diameters")
        x, y = sqrt(a * a - g * g), sqrt(R * R - g * g)
        c = path([P(-y, g), (P(y, g), 0j, False), P(x, g), (P(-x, g), 0j, True)])
        for angle in (v["clock"], v["clock"] + 180):
            out.append(turn(c, angle))
            if v["tabs"]:
                for sign in (-1, 1):
                    z = P(sign * (x + y) * 0.48, g + v["tabs"] * 1.3)
                    hole(v["tabs"], z * rect(1, radians(angle)))
    elif code in ("S04", "S10"):
        if code == "S10":
            h = v["length"]
        if v["edge"] in ("Left", "Right"):
            w, h = h, w
        dep = v["dep"]
        pts = [0j]
        if code == "S04":
            g = v["clr"]
            dep += g
            a = v["web"] / 2 + g
            f = v["flange"] - v["web"]
            ft = v["ft"] + g
            r = v["root"]
            check(v["web"] > 0 and v["dep"] > 0 and 0 < 2 * a < w and 0 < dep < h, "Web must fit host")
            pts = [-a]
            if v["kind"] == "Flat bar":
                pts.extend([P(-a, dep), P(a, dep)])
            else:
                check(v["ft"] > 0 and 0 < ft < dep and f > 0, "Check flange and depth")
                l = a + (f / 2 if v["kind"] == "T" else 0)
                b = a + (f / 2 if v["kind"] == "T" else f)
                check(max(l, b) < w / 2, "Flange exceeds edge")
                if l > a:
                    pts.extend([P(-a, dep - ft), P(-l, dep - ft)])
                pts.extend([P(-l, dep), P(b, dep), P(b, dep - ft), P(a, dep - ft)])
            pts.append(a)
            pts = [-w / 2] + pts + [w / 2, P(w / 2, h), P(-w / 2, h)]
            # Round the deepest internal corners with tangent root relief.
            if r:
                check(2 * r < min(ft if v["kind"] != "Flat bar" else dep, 2 * a), "Root too large")
                for i in reversed(range(len(pts))):
                    if pts[i].imag == dep:
                        z = pts[i]
                        u, t = unit(z - pts[i - 1]), unit(pts[i + 1] - z)
                        pts[i : i + 1] = [z - r * u, (z + r * t, z - r * u + r * t, False)]
        else:
            a = v["sw"] / 2
            check(0 < a < w / 2 and 0 <= r <= a and r < dep < h, "Check slot depth and end radius")
            pts = [-w / 2, -a, P(-a, dep - r)]
            if r:
                pts.append((P(-a + r, dep), P(-a + r, dep - r), False))
            pts.append(P(a - r, dep))
            if r:
                pts.append((P(a, dep - r), P(a - r, dep - r), False))
            pts.extend([a, w / 2, P(w / 2, h)])
            if v["tab"]:
                pts.extend([P(w / 6, h), P(w / 6, h + w / 6), P(-w / 6, h + w / 6), P(-w / 6, h)])
            pts.append(P(-w / 2, h))
        c = turn(path(pts), shift=-h * 0.5j)
        if v.get("hand") == "Left":
            c = c.transform(lambda z: -z.conjugate(), True).reversed_loop()
        out.append(turn(c, {"Bottom": 0, "Right": 90, "Top": 180, "Left": 270}[v["edge"]]))
    elif code == "S05":
        r, t, b = v["heel"], v["toe"], v["bow"]
        check(max(r, t) < min(w, h), "Heel or toe exceeds leg")
        A, B = P(w, t), P(t, h)
        pts = [r, w, A]
        if b:
            check(2 * b < abs(A - B), "Arc sag exceeds half chord")
            o = (A + B) / 2 + unit(B - A) * 1j * (abs(A - B) ** 2 / (8 * b) - b / 2)
            pts.append((B, o, True))
        else:
            pts.append(B)
        pts.extend([1j * h, r * 1j])
        if r:
            pts.append((r, 0j, False))
        out.append(turn(path(pts), shift=-P(w, h) / 2))
        hole(v["light"], P(-w, -h) / 5, True)
    elif code == "S06":
        w, h = v["length"], v["dep"]
        n, p, a = v["n"], v["pitch"], v["seat"]
        check(
            0 < n <= 120 and 0 < 2 * a < p and (n - 1) * p + 2 * a + 2 * r < w and 2 * r < h and a < h,
            "Check scallop pitch, count and end lands",
        )
        l, b, u, t = [r if v[k] else 0 for k in ("ll", "lr", "ul", "ur")]
        pts = [l, w - b]
        if b:
            pts.append((P(w, b), w, False))
        pts.append(P(w, h - t))
        if t:
            pts.append((P(w - t, h), P(w, h), False))
        for i in range(n):
            z = P(w / 2 + ((n - 1) / 2 - i) * p, h)
            pts.extend([z + a, (z - a, z, False)])
        pts.append(P(u, h))
        if u:
            pts.append((P(0, h - u), h * 1j, False))
        pts.append(l * 1j)
        if l:
            pts.append((l, 0j, False))
        out.append(turn(path(pts), shift=-P(w, h) / 2))
    elif code == "S07":
        from profiles_xy import generate

        t = v["wall"]
        check(t > 0 and w > h > 0, "Clear width must exceed height")
        for wall, inside in ((0, True), (t, False)):
            if v["oval"] == "Ellipse":
                out.extend(
                    generate(
                        dict(
                            shape="Ellipse",
                            width=w + 2 * wall,
                            height=h + 2 * wall,
                            radius=0,
                            side="Internal" if inside else "External",
                        ),
                        1,
                        0,
                        0,
                    )
                )
            else:
                out.append(slot(w + 2 * wall, h + 2 * wall, inside))
        if v["n"]:
            check(0 < v["inset"] < t, "Inset must lie in rim")
            a, b = w / 2 + t - v["inset"], h / 2 + t - v["inset"]
            for i in range(v["n"]):
                angle = tau * i / v["n"]
                if v["oval"] == "Ellipse":
                    z = P(a * cos(angle), b * sin(angle))
                else:
                    span = 2 * (a - b)
                    dist = (2 * span + tau * b) * i / v["n"]
                    flip = dist >= span + pi * b
                    dist %= span + pi * b
                    z = (
                        P(dist - span / 2, -b)
                        if dist < span
                        else span / 2 + rect(b, (dist - span) / b - pi / 2)
                    )
                    if flip:
                        z = -z
                hole(v["bolt"], z)
    elif code == "S08":
        c = segment(v["ir"], v["ir"] + v["wall"], 0, v["sweep"], v["ext1"], v["ext2"])
        if v["hand"] == "Left":
            c = c.transform(lambda z: -z.conjugate(), True).reversed_loop()
        out.append(c)
    elif code == "S11":
        a, b = v["slot"], v["sw"]
        x, y = v["px"], v["py"]
        l = v["land"]
        check(
            a >= b > 0
            and min(x - a, y - b, l) * scale >= v["minweb"] * scale + 2 * kerf
            and min(x, y) > 0,
            "Remaining web or pitch too small",
        )
        nx, ny = int((w - 2 * l - a - v["stagger"]) // x) + 1, int((h - 2 * l - b) // y) + 1
        check(nx > 0 and ny > 0 and nx * ny <= 10000, "Check lands or reduce opening count")
        out.append(box(w, h))
        cut = slot(a, b)
        for j in range(ny):
            for i in range(nx):
                out.append(
                    turn(
                        cut,
                        shift=P(
                            (i - (nx - 1) / 2) * x + (j % 2 - 0.5) * v["stagger"], (j - (ny - 1) / 2) * y
                        ),
                    )
                )
    else:
        raise ValueError("Unknown template")


def approach(c, v, s):
    """Scrap-side straight leads or tangent quarter arcs. Process length is chord length."""
    a, b = s["lead_in"], s["lead_out"]
    if not (a or b):
        return c
    p = c.start
    end, o, sense = c.segments[0]
    last, oc, back = c.segments[-1]
    prev = c.segments[-2][0] if len(c.segments) > 1 else last
    sign = (-1 if s.get("reflect_path") else 1) * (-1 if v.get("direction") == "CCW" else 1)
    u = unit(end - p if o is None else (p - o) * (1j if sense else -1j))
    t = unit(last - prev if oc is None else (last - oc) * (1j if back else -1j))
    enter = p + u * (-1 + 1j * sign) * a / sqrt(2) if a else None
    leave = p + t * (1 + 1j * sign) * b / sqrt(2) if b else None
    if "leadtype" in v:
        # 02/03 approach on a radius. Angled departures stay on the scrap side.
        radial = 1j * sign * u
        if a:
            enter = p + a * radial
        if b:
            leave = p + b * (radial if v["leadtype"] == "Same" else (radial + t) / sqrt(2))
    if "leadangle" in v and a:
        theta = radians(v["leadangle"])
        enter = p + a * P(sin(theta) * (1 if p.real > 0 else -1), cos(theta) * (1 if p.imag > 0 else -1))
    result = replace(
        c,
        entry=enter,
        exit=leave,
        in_center=p + sign * 1j * u * a / sqrt(2) if a and v.get("roundin") else None,
        out_center=p + sign * 1j * t * b / sqrt(2) if b and v.get("roundout") else None,
        lead_ccw=sign > 0,
    )
    from profiles_xy import outline, qpoint

    shape = outline(c.points())
    for pts in result.lead_points():
        for z in pts:
            check(
                all(shape.contains(qpoint(p + (z - p) * i / 16)) == c.inside for i in range(1, 17)),
                "Lead crosses finished profile",
            )
    return result


def simple(curve):
    """Sweep tessellated edges for non-adjacent crossings and self contact."""
    if len(curve.segments) < 3:
        return
    points = curve.points()
    segments = sorted(
        (min(a.real, b.real), max(a.real, b.real), i, a, b)
        for i, (a, b) in enumerate(zip(points, points[1:]))
    )
    active = []
    for left, right, i, a, b in segments:
        active = [edge for edge in active if edge[0] >= left - 1e-8]
        for _, j, c, d in active:
            if abs(i - j) == 1 or {i, j} == {0, len(segments) - 1}:
                continue
            if (
                max(a.imag, b.imag) < min(c.imag, d.imag) - 1e-8
                or max(c.imag, d.imag) < min(a.imag, b.imag) - 1e-8
            ):
                continue
            check(
                cross(b - a, c - a) * cross(b - a, d - a) > 1e-10
                or cross(d - c, a - c) * cross(d - c, b - c) > 1e-10,
                "Self-intersecting profile • check dimensions and kerf",
            )
        active.append((right, i, a, b))
