"""Standalone metric XY jobs. Keep the full contour list for controlled restarts."""
from dataclasses import dataclass
import math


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
            n = 100 + i * 2
            lines.extend((f"(MESA CONTOUR {i})", start, "M64 P0", "M66 P0 L3 Q30",
                          f"o{n} if [#5399 EQ -1]", " M65 P0", " (abort, Ready timeout)",
                          f"o{n} endif", *cut, "M66 P0 L0", "M65 P0", "M66 P2 L3 Q10",
                          f"o{n+1} if [#5399 EQ -1]", " (abort, Retract timeout)", f"o{n+1} endif"))
        return "\n".join(lines + ["M2", ""])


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
