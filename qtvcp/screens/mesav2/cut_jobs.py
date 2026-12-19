"""Standalone metric XY jobs. Keep the full contour list for controlled restarts."""
from dataclasses import dataclass
import math
import re


def _phc_blocks(contour):
    """One shared template for generated jobs and checking posted contours."""
    n = 100 + 2 * contour
    start = ["M64 P0", "M66 P0 L3 Q30", f"o{n} if [#5399 EQ -1]", " M65 P0",
             " (abort, Ready timeout)", f"o{n} endif"]
    end = ["M66 P0 L0", "M65 P0", "M66 P2 L3 Q10", f"o{n+1} if [#5399 EQ -1]",
           " (abort, Retract timeout)", f"o{n+1} endif"]
    return start, end


@dataclass(frozen=True)
class Job:
    name: str
    contours: tuple
    feed: float
    wcs: str
    first: int = 1

    def program(self):
        if not 0 < self.feed <= 6000 or not self.contours:
            raise ValueError("Expected contours and a feed from 0 to 6000 mm/min")
        lines = ["(MESA V2 XY 1)", f"G21 G17 G40 G49 G80 G90 G91.1 G94 G61 {self.wcs}",
                 "M48", f"F{self.feed:.3f}"]
        for i, moves in enumerate(self.contours, self.first):
            start, *cut = moves
            request, release = _phc_blocks(i)
            lines.extend((f"(MESA CONTOUR {i})", start, *request, *cut, *release))
        return "\n".join(lines + ["M2", ""])


@dataclass(frozen=True)
class PostedJob(Job):
    """Keep the original post header, traverses, feeds, leads and guards verbatim."""
    header: tuple = ()

    def program(self):
        return "\n".join((*self.header, *self.contours, "M65 P0", "M65 P1", "M2", ""))


def posted_job(text):
    """Recognize only the standalone Mesa XY posts. LinuxCNC checks the geometry."""
    lines = text.splitlines()
    if not lines or lines[0] != "(MESA V2 XY 1)" or lines[-3:] != ["M65 P0", "M65 P1", "M2"]:
        return None
    i = 1
    metadata = re.compile(r"\((?:MACHINE:|POST[: ]|GCODE CONTRACT:|NOMINAL |PART |KERF )[^(),]*\)")
    while metadata.fullmatch(lines[i]):
        i += 1
    modes = ["G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54", "M65 P0", "M65 P1", "M48"]
    if lines[i:i+len(modes)] != modes:
        return None
    i += len(modes)
    if not re.fullmatch(r"F\d+(?:\.\d+)?", lines[i]):
        return None
    feed = float(lines[i][1:])
    if not 0 < feed <= 6000:
        return None
    i += 1
    header = tuple(lines[:i])
    num = r"-?\d+(?:\.\d+)?"
    point = rf" X{num} Y{num}"
    rapid = re.compile("G0" + point)
    move = re.compile(rf"(?:G1{point}|G[23]{point} I{num} J{num})(?: F(\d+(?:\.\d+)?))?")
    blocks = []
    while i < len(lines)-3:
        start = i
        # Intermediate traverses belong to the following approach.
        while rapid.fullmatch(lines[i]):
            i += 1
        cid = len(blocks) + 1
        if lines[i] != f"(MESA CONTOUR {cid})" or not rapid.fullmatch(lines[i+1]):
            return None
        i += 2
        request, release = _phc_blocks(cid)
        if lines[i:i+len(request)] != request:
            return None
        i += len(request)
        first_cut = i
        while (m := move.fullmatch(lines[i])):
            if (i == first_cut and not m[1]) or (m[1] and not 0 < float(m[1]) <= 6000):
                return None
            i += 1
        if i == first_cut or lines[i:i+len(release)] != release:
            return None
        i += len(release)
        blocks.append("\n".join(lines[start:i]))
    if blocks and i == len(lines)-3:
        return PostedJob("CAM", tuple(blocks), feed, "G54", header=header)
    return None


def xy(x, y):
    return f"X{x:.6f} Y{y:.6f}"


def line_job(start, direction, length, feed, wcs):
    if not 0 < length <= 6000:
        raise ValueError("Length must be positive and no greater than 6000 mm")
    dx, dy = {"X+": (1, 0), "X-": (-1, 0), "Y+": (0, 1), "Y-": (0, -1)}[direction]
    end = start[0] + dx * length, start[1] + dy * length
    moves = ("G0 " + xy(*start), "G1 " + xy(*end))
    return Job("Single", (moves,), feed, wcs), end


def machine_point(work, stat):
    a = math.radians(stat.rotation_xy)
    x, y = (work[i] + stat.g92_offset[i] for i in (0, 1))
    return (x * math.cos(a) - y * math.sin(a) + stat.g5x_offset[0],
            y * math.cos(a) + x * math.sin(a) + stat.g5x_offset[1])


# Regular vertex and bolt-circle equations adapted from LinuxCNC 2.9.4
# plasmac/polygon.py and bolt_circle.py. Copyright (C) 2020–2022
# Phillip A Carter and Gregory D Carl. SPDX-License-Identifier: GPL-2.0-or-later
SHAPES = {
    "Rectangle": "width height side angle",
    "Rounded rectangle": "width height radius side angle",
    "Circle": "diameter side",
    "Ring": "outer inner",
    "Flange": "outer inner pitch holes hole angle",
    "Bolt pattern": "pitch holes hole angle",
    "Triangle": "width height side angle",
    "Polygon": "diameter sides side angle",
    "Slot": "width height side angle",
}


def shape_job(shape, values, wcs, receive=None):
    """Closed convex centerlines. Each primitive starts at the lower edge."""
    v = values
    keys = SHAPES[shape].split()
    total = "x y kerf lead_in lead_out feed".split() + [k for k in keys if k != "side"]
    if any(not math.isfinite(v[k]) for k in total):
        raise ValueError("All dimensions must be finite")
    if any(v[k] <= 0 for k in keys if k not in ("side", "angle")):
        raise ValueError("Dimensions must be positive")
    if min(v["kerf"], v["lead_in"], v["lead_out"]) < 0:
        raise ValueError("Kerf and leads cannot be negative")
    k = v["kerf"] / 2
    internal = v.get("side") == "Internal" and "side" in keys
    delta = -k if internal else k
    a = math.radians(v["angle"] if "angle" in keys else 0)
    contours = []

    def emit(center, depth, segments, inside, lead_max):
        # Segments are CCW (end point, optional arc center). Reflection gives
        # the clockwise external cut. Lead endpoints lie in the scrap.
        if depth < .01:
            raise ValueError("Kerf leaves no usable contour")
        if max(v["lead_in"], v["lead_out"]) > min(depth, lead_max):
            raise ValueError("Shorten the lead for this compensated contour")

        def point(x, y):
            x = center[0] + (x if inside else -x)
            y += center[1]
            return (v["x"] + x * math.cos(a) - y * math.sin(a),
                    v["y"] + x * math.sin(a) + y * math.cos(a))

        def lead(length, sign):
            d = length / math.sqrt(2)
            return point(sign * d, -depth + (d if inside else -d))

        pos = point(0, -depth)
        moves = ["G0 " + xy(*lead(v["lead_in"], -1))]
        if v["lead_in"]:
            moves.append("G1 " + xy(*pos))
        first = complex(*pos)
        geometry = []
        for end, arc_center in segments:
            target = point(*end)
            if arc_center is None:
                if math.dist(target, pos) < 1e-7:
                    continue
                moves.append("G1 " + xy(*target))
            else:
                cx, cy = point(*arc_center)
                code = "G3" if inside else "G2"
                moves.append(f"{code} {xy(*target)} I{cx-pos[0]:.6f} J{cy-pos[1]:.6f}")
            geometry.append((complex(*target), None if arc_center is None else complex(cx,cy), inside))
            pos = target
        if receive:
            receive(first, tuple(geometry), inside)
        if v["lead_out"]:
            moves.append("G1 " + xy(*lead(v["lead_out"], 1)))
        contours.append(tuple(moves))

    def circle(diameter, inside, center=(0, 0)):
        radius = diameter / 2 + (-k if inside else k)
        emit(center, radius, [((0, -radius), (0, 0))], inside, radius)

    if shape == "Circle":
        circle(v["diameter"], internal)
    elif shape in ("Flange", "Ring", "Bolt pattern"):
        if shape != "Bolt pattern":
            if v["outer"] - v["inner"] <= 4 * k:
                raise ValueError("Insufficient ring width")
            circle(v["inner"], True)
        if shape != "Ring":
            count = int(v["holes"])
            if count != v["holes"] or not 2 <= count <= 120:
                raise ValueError("Choose 2 to 120 holes")
            if v["pitch"] * math.sin(math.pi / count) <= v["hole"] + 2 * k:
                raise ValueError("Bolt holes overlap or have insufficient separation")
            if shape == "Flange" and min(v["outer"] - v["pitch"], v["pitch"] - v["inner"]) <= v["hole"] + 4 * k:
                raise ValueError("Bolt circle conflicts with bore or rim")
            for i in range(count):
                t = math.tau * i / count
                circle(v["hole"], True, (v["pitch"] / 2 * math.cos(t), v["pitch"] / 2 * math.sin(t)))
        if shape != "Bolt pattern":
            circle(v["outer"], False)
    elif shape in ("Rectangle", "Rounded rectangle", "Slot"):
        w, h = v["width"] / 2 + delta, v["height"] / 2 + delta
        if min(w, h) < .01:
            raise ValueError("Kerf exceeds the available width or height")
        r = 0
        if shape != "Rectangle":
            r = h if shape == "Slot" else v["radius"] + delta
            if r < .01 or r > h or r >= w:
                raise ValueError("Check corner radius, kerf and slot length")
        u, b = w-r, h-r
        segments = []
        for x, y in ((1,-1), (1,1), (-1,1), (-1,-1)):
            c = x*u, y*b
            pair = [((x*u, y*h), None), ((x*w, y*b), c)]
            if x*y > 0:
                pair = [((x*w, y*b), None), ((x*u, y*h), c)]
            segments.extend(pair if r else pair[:1])
        emit((0,0), h, segments + [((0,-h), None)], internal, u)
    else:
        if shape == "Triangle":
            w, h = v["width"] / 2, v["height"]
            incircle = w*h / (w + math.hypot(w, h))
            depth = incircle + delta
            scale = depth / incircle
            points = [(w*scale, -depth), (0, (h-incircle)*scale), (-w*scale, -depth)]
        else:
            n = int(v["sides"])
            if n != v["sides"] or not 3 <= n <= 100:
                raise ValueError("Choose 3 to 100 sides")
            depth = v["diameter"]/2 * math.cos(math.pi/n) + delta
            radius = depth / math.cos(math.pi/n)
            angles = [(2*i+1)*math.pi/n - math.pi/2 for i in range(n)]
            points = [(radius*math.cos(t), radius*math.sin(t)) for t in angles]
        emit((0,0), depth, [(p, None) for p in points+[(0,-depth)]],
             internal, points[0][0]/2)
    return Job(shape.replace(" ", "_"), tuple(contours), v["feed"], wcs)
