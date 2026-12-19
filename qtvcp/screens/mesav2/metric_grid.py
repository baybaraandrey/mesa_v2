"""Display intervals for metric job space. All pixel distances are logical."""

from dataclasses import dataclass
from math import ceil, floor, inf, isfinite, log10, nextafter


@dataclass(frozen=True)
class Spacing:
    major: float  # mm
    divisions: int
    unit: str

    @property
    def minor(self):
        return self.major / self.divisions if self.divisions else None

    def label(self, mm, interval=None):
        factor = 1000 if self.unit == "m" else 1
        precision = max(0, -floor(log10((interval or self.major) / factor)))
        return number(mm / factor, precision)


def number(value, precision=3):
    text = f"{value:.{precision}f}"
    if precision:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def spacing(pixels_per_mm, longest_pixels, previous=None):
    """Choose the nearest log step with a small dead band around transitions."""
    if not (
        isfinite(pixels_per_mm) and pixels_per_mm > 0 and isfinite(longest_pixels) and longest_pixels > 0
    ):
        return None
    desired = 100 / pixels_per_mm
    if not isfinite(desired):
        return None
    decade = 10.0 ** floor(log10(desired))
    options = [n * decade for n in (1, 2, 5, 10)]
    major = min(options, key=lambda step: abs(log10(step / desired)))
    if previous and previous.major in options:
        if abs(log10(previous.major / desired)) <= abs(log10(major / desired)) + 0.04:
            major = previous.major
    divisions = 4 if major == 2 * decade else 5
    if major * pixels_per_mm / divisions < 10:
        divisions = 0
    threshold = 2000 if not previous else (1900 if previous.unit == "m" else 2100)
    metres = major >= 200 and longest_pixels / pixels_per_mm >= threshold
    return Spacing(major, divisions, "m" if metres else "mm")


def indices(low, high, step):
    """Index in job space, never by repeated floating point addition."""
    if not step or step <= 0 or not all(map(isfinite, (low, high, step))):
        return range(0)
    # Include on-line edges such as 0.3 / 0.1 despite binary rounding.
    return range(ceil(nextafter(low / step, -inf)), floor(nextafter(high / step, inf)) + 1)
