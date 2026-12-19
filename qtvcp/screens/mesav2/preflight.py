"""Collect machine-space bounds from LinuxCNC's native QtVCP preview canon."""
import hashlib
import math
import re
from pathlib import Path

import gcode
from cut_jobs import posted_job


def setup(s):
    return (s.g5x_index, *s.g5x_offset[:2], *s.g92_offset[:2], s.rotation_xy, *s.tool_offset[:2])


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def violations(box, limits):
    problems = []
    for label, v, limit, sign in zip(("X min", "Y min", "X max", "Y max"), box, limits, (-1, -1, 1, 1)):
        excess = (v - limit) * sign
        if excess > 1e-7:
            problems.append(f"{label} by {excess:.4g} mm")
    return ", ".join(problems)


def arc_extrema(start, end, center, turns):
    """Include cardinal tangencies, even between GL tessellation vertices."""
    cx, cy = center
    radius = math.dist(start, center)
    angle = lambda p: math.atan2(p[1] - cy, p[0] - cx)
    sign = 1 if turns > 0 else -1
    first = angle(start)
    sweep = (sign * (angle(end) - first)) % math.tau
    if abs(turns) > 1 or math.dist(start, end) < 1e-9:
        sweep = math.tau
    for i in range(4):
        a = i * math.pi / 2
        if (sign * (a - first)) % math.tau <= sweep + 1e-10:
            yield cx + radius * math.cos(a), cy + radius * math.sin(a)


def supported(text, fixture):
    # Narrow eligibility checks only. The native interpreter does all motion work.
    if re.search(r"\(\s*(AXIS|PREVIEW)\s*,", text, re.I):
        return False
    code = re.sub(r"\([^()]*\)|;[^\n]*", "", text.upper())
    code = re.sub(r"[ \t\r]", "", code)
    # The only accepted conditional body may release a request and abort.
    code = re.sub(r"(?m)^O(\d+)IF\[#5399EQ-1\]\n+(?:M65P0\n+)?O\1ENDIF$", "", code)
    if re.search(r"[#\[\]/OZABCUVW]|M0*(?:98|99)(?!\d)", code):
        return False
    allowed = {0, 1, 2, 3, 4, 17, 20, 21, 40, 49, 53, 61, 61.1, 64, 80, 90, 90.1, 91.1, 94}
    allowed.add(53 + fixture if fixture <= 6 else 59 + (fixture - 6) / 10)
    blocks = code.splitlines()
    first = next((i for i, line in enumerate(blocks) if re.search("[XY]", line)), None)
    if first is None or not all(axis in blocks[first] for axis in "XY"):
        return False

    def modes(lines):
        return {float(w) for w in re.findall(r"G(\d+(?:\.\d*)?)", "\n".join(lines))}
    words = modes(blocks)
    initial = modes(blocks[:first+1])
    if words & {2, 3} and (17 not in initial or not initial & {90.1, 91.1}):
        return False
    return (words <= allowed and 90 in initial and bool(initial & {20, 21})
            and bool(modes([blocks[first]]) & {0, 1}))


class Preflight:
    def __init__(self, graphics, stat, ini):
        self.parameters = Path(ini.find("RS274NGC", "PARAMETER_FILE"))
        self.estimate = self.posted = None
        self.stat = stat
        self.limits = tuple(float(ini.find("AXIS_" + a, key + "_LIMIT"))
                            for key in ("MIN", "MAX") for a in "XY")
        self.path = self.hash = ""
        self.box = self.origin = None
        self.problem = "NO PROGRAM"
        self.native = graphics.load_preview
        graphics.load_preview = self.preview

    def preview(self, filename, canon, *args):
        self.estimate = self.posted = None
        self.path = filename
        self.stat.poll()
        self.origin = setup(self.stat)
        self.box = None
        self.problem = "UNVERIFIED — preview unavailable"
        self.hash = digest(filename)
        text = Path(filename).read_text()
        points = []
        # LinuxCNC reads a private temporary parameter copy for preview. MDI
        # may not yet have written its latest active fixture back to disk.
        index, x, y, gx, gy, rotation, tx, ty = self.origin
        tmp = Path(canon.parameter_file)
        if tmp.samefile(self.parameters):
            return self.native(filename, canon, *args)
        params = {int(k): float(v) for k, v in (row.split() for row in tmp.read_text().splitlines() if row.strip())}
        base = 5200 + 20 * index
        params.update({5220: index, base + 1: x, base + 2: y, base + 10: rotation,
                       5210: int(bool(gx or gy)), 5211: gx, 5212: gy})
        tmp.write_text("".join(f"{k} {v:.12f}\n" for k, v in sorted(params.items())))
        rapid, feed, arc = canon.straight_traverse, canon.straight_feed, canon.arc_feed

        initial_rapid = False

        def move(method, *pos):
            nonlocal initial_rapid
            if not points:
                initial_rapid = method == rapid
            method(*pos)
            points.append(canon.lo[:2])

        def circle(x1, y1, cx, cy, turns, *rest):
            start = canon.lo[:2]
            center = canon.rotate_and_translate(cx, cy, *([0] * 7))[:2]
            arc(x1, y1, cx, cy, turns, *rest)
            end = canon.lo[:2]
            points.extend([start, end])
            points.extend(arc_extrema(start, end, center, turns))

        canon.straight_traverse = lambda *p: move(rapid, *p)
        canon.straight_feed = lambda *p: move(feed, *p)
        canon.arc_feed = circle
        try:
            result = self.native(filename, canon, *args)
        finally:
            canon.straight_traverse, canon.straight_feed, canon.arc_feed = rapid, feed, arc
        if result[0] > gcode.MIN_ERROR or not points or tx or ty or not supported(text, index):
            self.problem = "UNVERIFIED — check active fixture and static XY setup"
            return result
        box = tuple(op(p[i] for p in points) * 25.4 for op in (min, max) for i in (0, 1))
        if all(map(math.isfinite, box)) and self.hash == digest(filename):
            self.box = box
            # GLCanon records linear segments, including the tessellated arcs.
            # Its first rapid is implicit and depends on where the operator starts.
            if initial_rapid:
                code = re.sub(r"\([^()]*\)|;[^\n]*", "", text.upper())
                cycles = len(re.findall(r"(?m)^\s*M64\s*P0\s*$", code))
                rapid_mm = sum(math.dist(a[:2], b[:2]) for _, a, b, *_ in canon.traverse) * 25.4
                feed_mm = seconds = 0.
                for group in (canon.feed, canon.arcfeed):
                    for _, a, b, rate, *_ in group:
                        length = math.dist(a[:2], b[:2])
                        feed_mm += length * 25.4
                        seconds += length / rate if rate > 0 else math.inf
                if cycles != len(re.findall(r"M0*64\s*P0(?![.0-9])", code)):
                    cycles = None
                if cycles and cycles > 1:
                    self.posted = posted_job(text)
                self.estimate = (tuple(v * 25.4 for v in points[0]), rapid_mm, feed_mm,
                                 seconds + canon.dwell_time, cycles)
            error = violations(box, self.limits)
            self.problem = "OUT OF BOUNDS — " + error if error else ""
        return result

    def valid(self, path, verify=False):
        if not path or self.problem or path != self.path or self.origin != setup(self.stat):
            return False
        if verify:
            try:
                if digest(path) == self.hash:
                    return True
            except OSError:
                pass
            self.problem = "UNVERIFIED — file changed, reload"
            return False
        return True
