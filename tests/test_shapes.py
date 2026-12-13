import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qtvcp/screens/mesav2"))
from cut_jobs import SHAPES, shape_job

VALUES = dict(x=200, y=200, kerf=2, lead_in=1, lead_out=1, width=100, height=50, radius=10,
              diameter=80, inner=150, outer=300, pitch=240, holes=8, hole=22, angle=0,
              sides=6, feed=1500, side="External")


class Shapes(unittest.TestCase):
    def test_flange_order_and_offsets(self):
        job = shape_job("Flange", VALUES, "G55")
        self.assertEqual(10, len(job.contours))
        self.assertIn("J74.000000", job.contours[0][2])
        self.assertIn("X320.000000 Y190.000000", job.contours[1][1])
        self.assertIn("J151.000000", job.contours[-1][2])
        self.assertEqual(10, job.program().count("M66 P2 L3 Q10"))

    def test_all_closed_both_sides_and_rotation(self):
        for name in SHAPES:
            for side in ("Internal", "External"):
                job = shape_job(name, dict(VALUES, side=side, angle=37), "G54")
                for moves in job.contours:
                    self.assertEqual(moves[1].split()[1:3], moves[-2].split()[1:3], name)
                    self.assertEqual("G0", moves[0][:2])
                    first = [float(c[1:]) for c in moves[1].split()[1:]]
                    for lead in (moves[0], moves[-1]):
                        self.assertAlmostEqual(1, math.dist(first, [float(c[1:]) for c in lead.split()[1:]]), places=5)

    def test_impossible(self):
        for name, change in (("Slot", dict(width=20)), ("Circle", dict(diameter=1)),
                             ("Rounded rectangle", dict(radius=1)), ("Flange", dict(holes=60)),
                             ("Flange", dict(pitch=150)), ("Triangle", dict(lead_in=100)),
                             ("Polygon", dict(sides=2)), ("Ring", dict(inner=300))):
            with self.assertRaises(ValueError):
                shape_job(name, dict(VALUES, side="Internal", **change), "G54")
