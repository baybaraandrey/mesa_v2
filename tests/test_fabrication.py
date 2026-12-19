"""Offline drawing, pattern, LinuxCNC interpreter and real widget regression checks."""

import copy
import json
import hashlib
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qtvcp/screens/mesav2"))
from PyQt5 import QtWidgets as W, QtCore as C
from PyQt5.QtTest import QTest
from workspace import Conversation, validate_document, fields, label
from profiles_xy import generate, outline, area
from catalog import LIBRARY, CODES
from nesting import part, validate, pack, SETTINGS
from patterns import new, placements, explode
from drawings import Plot, Sketch
from fabrication_examples import example
from test_commissioning import preview
from preflight import supported


def layout(state):
    return validate(state["parts"], state["settings"])


def geom(code, **overrides):
    v = example(code)["parts"][0]["features"][0]
    v["spec"].update(overrides)
    return generate(v, 1, 0, 0)


def bounds(c):
    return outline(c.points()).boundingRect()


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def native(self, data):
        code = data.job("G54").program()
        count = sum(len(a.pairs) for a in data.items)
        self.assertTrue(supported(code, 1))
        self.assertEqual(code.count("M64 P0"), count)
        self.assertEqual(code.count("M66 P0 L3 Q30"), count)
        self.assertEqual(code.count("M66 P2 L3 Q10"), count)
        self.assertEqual(code.count("M66 P0 L0\nM65 P0"), count)
        self.assertEqual(code.count("M2\n"), 1)
        self.assertEqual(code.count("G21 "), 1)
        labels = re.findall(r"^o(\d+) if ", code, re.M)
        self.assertEqual(len(set(labels)), 2 * count)
        self.assertEqual(labels, re.findall(r"^o(\d+) endif", code, re.M))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.ngc"
            path.write_text(code)
            parsed = preview(path)
        distance = 0
        for obj in data.items:
            for _, c in obj.pairs:
                pre, post = c.lead_points()
                points = pre + c.points() + post
                distance += sum(abs(y - x) for x, y in zip(points, points[1:]))
        native = sum(math.dist(x, y) * 25.4 for _, x, y, *rest in parsed.feed + parsed.arcfeed)
        self.assertAlmostEqual(distance, native, delta=0.002 * distance + 0.01)

    def test_all_sheets(self):
        self.assertEqual(len(LIBRARY), 62)
        # Nominal envelope and inside / outside / open counts in drawing order.
        # 10 has a quadrant extremum. 15 separates its blanks along the diagonal normal.
        envelopes = (
            """
        140x90 100x100 120x120 88x148 90x148 68x138 55x148 180x180 145x145 156.954x103.177
        100x140 110x140 145x160 145x165 100.8x78.4
        """.split()
            + ["160x120"] * 15
            + """
        180x140 85x50 28x85 85x28 50x50 165x160 160x145 150x155 130x120 155x135
        160x120 165x140 200x105 200x110 180x140 190x108 130x122 130x82 254x104 215x104
        180x180 174.817x175 236x100 200x145 195x158 260x110 266x180 147x143 260x175
        135x155 250x175 245x245
        """.split()
        )
        roles = """
        O O IO P P P PP IIIIIIIO O O
        IO O IO IO OO O O O O O
        O IO IO IO IO IO IO IO IO IO
        IO I I I I O O O O O
        O O IIIIIIIIO IIIIO IIIIIO IIO OO O IO IO
        IO IIIIOO IIO O IO O IIIIIIIIIIIO O IIIIIIIO O IIIIIIIIIIIIIIIIIIIIO IIIIIIIIIIIIIIIO
        """.split()
        manual = (ROOT / "docs/shapes-patterns.md").read_text()
        sketch = Sketch()
        sketch.resize(515, 186)
        for code, size, expected in zip(CODES, envelopes, roles, strict=True):
            with self.subTest(code=code):
                state = example(code)
                v = state["parts"][0]["features"][0]
                spec = v["spec"]
                keys = fields(v, v["segments"][0])
                self.assertEqual(set(keys), {"@" + k for k in spec} | {"origin"})
                self.assertTrue(all(label(k, v) for k in keys))
                sketch.v = v
                sketch.active = keys[0]
                self.assertFalse(sketch.grab().isNull())
                data = layout(state)
                pairs = data.items[0].pairs
                row = next(
                    line for line in manual.splitlines() if line.startswith("| " + CODES[code] + " ")
                )
                if code.isdigit():
                    self.assertIn(f"· p{int(code) + 3} ", row)
                envelope = C.QRectF()
                actual = ""
                for n, c in pairs:
                    envelope = envelope.united(bounds(n))
                    actual += "I" if c.inside else "P" if abs(c.segments[-1][0] - c.start) > 1e-6 else "O"
                self.assertEqual(expected, actual)
                w, h = map(float, size.split("x"))
                self.assertAlmostEqual(envelope.width(), w, delta=0.001)
                self.assertAlmostEqual(envelope.height(), h, delta=0.001)
                self.assertEqual(
                    [c.inside for _, c in pairs], sorted([c.inside for _, c in pairs], reverse=True)
                )
                for n, c in pairs:
                    self.assertFalse(bounds(n).isNull())
                    if abs(c.segments[-1][0] - c.start) < 1e-6:
                        self.assertEqual(area(c.points()) > 0, c.inside)
                if code in ("05", "07"):
                    self.assertIn("Preview only", data.errors[0])
                    with self.assertRaises(ValueError):
                        data.job("G54")
                else:
                    self.assertTrue(data.valid, data.errors)
                    self.native(data)
                key = next(k for k in spec if type(spec[k]) is float)
                spec[key] += 1
                saved = json.loads(json.dumps(state))
                validate_document(saved)
                self.assertEqual(saved, state)
                spec[key] = -1.0
                with self.assertRaises(ValueError):
                    layout(state)
                spec[key] = math.inf
                with self.assertRaises(ValueError):
                    layout(state)
                with self.assertRaises(ValueError):
                    validate_document(state)

    def test_drawing_axes_optional_features_and_tangencies(self):
        for code in ("11", "13", "14", "22", "23", "24", "25"):
            self.assertEqual(len(geom(code, d=0)), 1)
        self.assertEqual(len(geom("08", n=0, bore=0)), 1)
        self.assertEqual(len(geom("46", ld=0)), 1)
        self.assertEqual(len(geom("46", rd=0)), 2)
        self.assertEqual(len(geom("43", nx=0)), 1)
        self.assertEqual(len(geom("44", n=0)), 1)
        self.assertEqual(len(geom("44", sy=20)), 5)
        self.assertEqual(bounds(geom("33")[0]).size(), C.QSizeF(28, 85))
        for code in ("32", "33", "34", "35"):
            self.assertTrue(geom(code)[0].inside)
        for code in ("23", "24", "27", "28"):
            self.assertTrue(all(c is None for _, c, _ in geom(code, r=0)[-1].segments))
        for code in ("13", "14", "46", "49", "50"):
            c = next(c for c in geom(code) if not c.inside)
            moves = list(zip([c.start] + [e for e, _, _ in c.segments[:-1]], c.segments))
            for i, (a, (b, o, direction)) in enumerate(moves):
                if o is None:
                    continue
                _, (z, q, _) = moves[(i + 1) % len(moves)]
                if q is None:
                    self.assertAlmostEqual(((z - b) / (b - o)).real, 0, places=6)
        for code in ("49", "50"):
            self.assertEqual(len({geom(code, entry=k)[0].start for k in ("P0", "P1", "P2")}), 3)
        self.assertEqual(bounds(geom("13")[0]).center(), C.QPointF(10.5, -36))
        for code in ("17", "19", "21", "37", "38"):
            p = geom(code)[0].points()
            self.assertEqual(
                max(z.real for z in p if z.imag == max(x.imag for x in p)), max(z.real for z in p)
            )
        self.assertEqual(min(geom("39", offset=17)[0].points(), key=lambda z: z.imag).real, -73.5)
        self.assertEqual(bounds(geom("36")[0]).width(), 165)
        self.assertEqual(bounds(geom("40")[0]).height(), 135)
        with self.assertRaises(ValueError):
            geom("42", rise=24)
        with self.assertRaises(ValueError):
            geom("16", dep=55)
        with self.assertRaises(ValueError):
            geom("46", w=95)
        with self.assertRaises(ValueError):
            geom("S11", minweb=25)
        for code in ("04", "06"):
            data = example(code)
            curve = layout(data).items[0].pairs[0][1]
            self.assertNotEqual(curve.start, curve.segments[-1][0])
            self.assertEqual(layout(data).job("G54").program().count("M64 P0"), 1)
        for code in ("15", "47", "48"):
            data = example(code)
            data["parts"][0]["features"][0]["spec"]["route"] = "Chain diagram"
            self.assertFalse(layout(data).valid)

    def test_shipyard_variants_and_arc_leads(self):
        for code, values in [
            ("S01", dict(split=9)),
            ("S01", dict(split=10, form="Rounded plate")),
            ("S02", dict(clock=26, tabs=0)),
            ("S03", dict(slot=12)),
            ("S04", dict(kind="T", edge="Right")),
            ("S04", dict(kind="Flat bar", edge="Top")),
            ("S05", dict(bow=0, light=0)),
            ("S06", dict(ul=True, ur=True)),
            ("S07", dict(oval="Ellipse")),
            ("S08", dict(hand="Left")),
            ("S09", dict(finish="Chamfer", align="Horizontal")),
            ("S10", dict(r=21, tab=True, edge="Left")),
            ("S11", dict(slot=12)),
            ("S12", dict(form="Rounded plate")),
        ]:
            with self.subTest(code=code, values=values):
                state = example(code)
                state["parts"][0]["features"][0]["spec"].update(values)
                data = layout(state)
                self.assertTrue(data.valid, data.errors)
                self.native(data)
        state = example("08")
        state["settings"].update(lead_in=1.5, lead_out=1)
        state["parts"][0]["features"][0]["spec"].update(roundin=True, roundout=True)
        state["parts"][0]["mirror"] = True
        data = layout(state)
        self.assertTrue(data.items[0].pairs[0][1].in_center)
        self.native(data)

    def test_flange_nest(self):
        d = example("nest")
        data = pack(d["parts"], d["settings"])
        self.assertTrue(data.valid, data.errors)
        curves = [n for n, c in data.items[0].pairs]
        self.assertEqual(len(curves), 84)
        circles = [bounds(n).width() for n in curves]
        for size, count in [(18, 72), (200, 6), (400, 6)]:
            self.assertEqual(sum(abs(w - size) < 1e-6 for w in circles), count)
        raw = geom("08", od=400, bore=200, pcd=320, bolt=18, n=12, clock=15)
        centres = [n.segments[0][1] for n in raw[1:-1]]
        self.assertEqual(len(set(centres)), 12)
        for i, z in enumerate(centres):
            self.assertAlmostEqual(abs(z), 160)
            self.assertAlmostEqual(math.degrees(math.atan2(z.imag, z.real)) % 360, 15 + 30 * i)
        self.native(data)
        self.assertEqual(len(explode(d["parts"][0])), 6)

    def test_patterns(self):
        d = example("polar")
        p = d["parts"][0]
        slot = p["features"][1]
        pattern = slot["pattern"]
        poses = placements(pattern, slot)
        self.assertEqual([a for i, z, a in poses], [90, 135, 180, 225, 270])
        self.assertAlmostEqual(poses[-1][1].real, -150)
        self.native(layout(d))
        pattern.update(clockwise=True, orient="Fixed")
        self.assertTrue(all(a == 0 for i, z, a in placements(pattern, slot)))
        self.assertAlmostEqual(placements(pattern, slot)[2][1].imag, -150)
        pattern.update(count=1)
        self.assertEqual(len(placements(pattern, slot)), 1)
        for args in [
            dict(count=5, sweep=360),
            dict(count=2, radius=0),
            dict(count=5, arc="Angle step", step=90),
        ]:
            with self.assertRaises(ValueError):
                placements(dict(pattern, **args), slot)
        for args in [dict(nx=101, ny=100), dict(ny=2, angle2=180), dict(dx=0)]:
            with self.assertRaises(ValueError):
                placements(dict(new("Linear"), **args))
        poses = placements(dict(new("Linear"), nx=3, ny=2, mode="Span", dx=50, centred=True, stagger=4))
        for (_, z, _), expected in zip(poses, [-27, -2, 23, -23, 2, 27]):
            self.assertAlmostEqual(z.real, expected)
        d = example("linear")
        host = d["parts"][0]
        f = host["features"][1]
        curves = layout(d).items[0].pairs
        self.assertEqual(len(curves), 16)
        self.assertEqual(curves[14][0].segments[0][1] - 40 - 40j, 450 + 160j)
        self.native(layout(d))
        host["mirror"] = True
        host["places"][0] = [240, 540, 90, False]
        d["settings"].update(sw=650, sh=620)
        self.assertTrue(layout(d).valid)
        f["diameter"] = 90
        with self.assertRaisesRegex(ValueError, "Row"):
            layout(d)
        f["diameter"] = 16
        host["places"][0][1] = 200
        self.assertFalse(layout(d).valid)

    def test_widgets_history_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = NS(
                simulation=True,
                profiles=[],
                active_profile_id=None,
                w=NS(coordValue=W.QLabel("G54")),
                feed_settings=C.QSettings(tmp + "/gui.prefs", C.QSettings.IniFormat),
                _load_job=Mock(),
            )
            e = Conversation(h)
            e.backup = Path(tmp) / "draft.json"
            self.addCleanup(e.close)
            self.addCleanup(e.canvas.close)
            self.addCleanup(e.shutdown)
            e.state = example("linear")
            e.k = 1
            e.updated()
            e.preview()
            panel = e.pattern_panel

            def wait():
                for _ in range(350):
                    QTest.qWait(10)
                    if not (e.worker or panel.worker or panel.timer.isActive() or e.timer.isActive()):
                        return
                self.fail("preview timeout")

            wait()
            e.gallery.open()
            self.assertEqual(e.gallery.cards.count(), 62)
            e.gallery.query.setText("pcd")
            self.assertGreaterEqual(e.gallery.cards.count(), 2)
            e.gallery.query.setText("49")
            self.assertEqual(e.gallery.cards.count(), 1)
            e.gallery.favorite()
            self.assertEqual(e.gallery.read("favorites"), [CODES["49"]])
            e.gallery.close_page()
            state = copy.deepcopy(e.state)
            sel = (e.i, e.j, e.k)
            original = e.job().program()
            panel.open("Linear")
            panel.change("nx", 4)
            panel.cancel()
            wait()
            self.assertEqual(e.state, state)
            self.assertEqual((e.i, e.j, e.k), sel)
            self.assertEqual(e.job().program(), original)
            self.assertFalse(e.past)
            panel.open("Linear")
            wait()
            panel.clicked(290 + 140j)
            wait()
            self.assertEqual(panel.p["skip"], [1002])
            panel.apply()
            wait()
            self.assertEqual(len(e.job().contours), 15)
            e.change("diameter", 18)
            wait()
            e.undo(False)
            wait()
            self.assertEqual(e.v["diameter"], 16)
            e.undo(True)
            wait()
            self.assertEqual(e.v["diameter"], 18)
            path = Path(tmp) / "pattern.ngc"
            with patch.object(W.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                e.save()
            doc = json.loads(path.with_suffix(".json").read_text())
            validate_document(doc)
            self.assertEqual(layout(doc).job("G54").program(), path.read_text())
            with patch.object(
                W.QFileDialog, "getOpenFileName", return_value=(str(path.with_suffix(".json")), "")
            ):
                e.restore()
            wait()
            self.assertEqual(e.state, doc)
            self.assertEqual(e.job().program(), path.read_text())
            e.state = dict(parts=[part(x=100, y=125), part(x=100, y=225)], settings=dict(SETTINGS))
            e.updated()
            wait()
            e.parts.item(1).setSelected(True)
            panel.open("Linear")
            wait()
            self.assertEqual(panel.selected, [0, 1])
            self.assertTrue(panel.apply_btn.isEnabled(), panel.info.text())
            panel.apply()
            wait()
            self.assertEqual(len(e.state["parts"]), 1)
            self.assertEqual(len(e.job().contours), 4)
            e.undo(False)
            wait()
            self.assertEqual(len(e.state["parts"]), 2)
            e.state = example("02")
            e.updated()
            wait()
            panel.open("Linear")
            panel.legacy(5)
            wait()
            self.assertEqual(len(panel.poses), 4)
            self.assertAlmostEqual(
                math.degrees(math.atan2(panel.poses[1][1].imag, panel.poses[1][1].real)), 120, places=3
            )
            panel.cancel()
            panel.open("Polar")
            panel.pick.setChecked(True)
            panel.clicked(250 + 250j)
            self.assertAlmostEqual(abs(panel.poses[0][1]), 0, places=3)
            panel.cancel()
            e.dirty = False
            h._load_job.assert_not_called()

    def test_baseline_legacy_array_and_pattern_ownership(self):
        program = validate([part("Flange")], dict(SETTINGS, kerf=1.5, lead_in=1)).job("G54").program()
        self.assertEqual(
            hashlib.sha256(program.encode()).hexdigest(),
            "04e1349672ebb449448c4a408394d28ce22a4cc74aeb19ed53248211626df6cf",
        )
        old = part()
        old.update(qty=2, places=[[200, 200, 15, True], [423.75, 210, 90, False]])
        state = dict(parts=[old], settings=dict(SETTINGS))
        saved = json.loads(json.dumps(state))
        validate_document(saved)
        self.assertEqual(state, saved)
        self.assertEqual(layout(saved).job("G54").program(), layout(state).job("G54").program())
        data = example("linear")
        data["settings"].update(sw=1750)
        plate = data["parts"][0]
        plate["pattern"] = dict(new("Linear"), nx=3, dx=550)
        f = plate["features"][1]
        self.assertEqual(len(layout(data).job("G54").contours), 48)
        f["pattern"].update(nx=1, ny=1)
        f["ux"] = 600
        with self.assertRaisesRegex(ValueError, "Row 1, col 1.*outside parent"):
            layout(data)
        with self.assertRaisesRegex(ValueError, "embedded seed"):
            placements(dict(new("Polar"), parent=1))

    def test_plate_approach_and_edge_cases(self):
        for code in ("04", "05", "06", "07"):
            left = geom(code)[0]
            right = geom(code, plate="Right")[0]
            if code in ("04", "06"):
                self.assertEqual(left.start, right.start)
                self.assertEqual(left.segments, right.segments)
                self.assertGreater(left.plate_guide.real, left.start.real)
                self.assertLess(right.plate_guide.real, right.start.real)
            else:
                self.assertNotEqual(left.segments, right.segments)
            with self.assertRaises(ValueError):
                geom(code, repeats=0)
        for i, z in zip([1, 3, 7, 9], [-70 + 45j, 70 + 45j, -70 - 45j, 70 - 45j]):
            self.assertEqual(geom("01", first=i)[0].start, z)
        for i, z in zip([2, 4, 6, 8], [50j, -50, 50, -50j]):
            self.assertAlmostEqual(abs(geom("02", first=i)[0].start - z), 0)
        for code in ("49", "50"):
            for key in ("P0", "P1", "P2"):
                data = example(code)
                data["parts"][0]["features"][0]["spec"].update(entry=key)
                self.native(layout(data))

    def test_ring_leads_and_auto_repeat(self):
        state = example("03")
        state["settings"].update(lead_in=2, lead_out=2)
        host = state["parts"][0]
        for kind in ("Same", "Different"):
            host["features"][0]["spec"].update(leadtype=kind, direction="CCW")
            result = layout(state)
            self.native(result)
            for _, c in result.items[0].pairs:
                self.assertEqual(c.entry == c.exit, kind == "Same")
                self.assertEqual(c.inside, not c.segments[0][2])

    def test_gap_and_polar_explode(self):
        data = example("linear")
        hole = data["parts"][0]["features"][1]
        hole["pattern"].update(mode="Gap", dx=84, mode2="Gap", dy=44, skip=[1002])
        self.assertEqual(len(layout(data).job("G54").contours), 15)
        hole["pattern"].update(nx=2)
        self.assertEqual(len(layout(data).job("G54").contours), 7)
        hole["pattern"].update(nx=5)
        self.assertEqual(len(layout(data).job("G54").contours), 15)
        data = example("polar")
        host = data["parts"][0]
        slot = host["features"][1]
        slot["pattern"].update(measure="PCD", radius=300, orient="Rotate", ax=3, ay=-4, skip=[1])
        before = layout(data).job("G54").program()
        host["features"][1:] = explode(host, 1)
        self.assertEqual(len(host["features"]), 5)
        self.assertEqual(before, layout(data).job("G54").program())

    def test_dense_grid(self):
        d = example("linear")
        d["settings"].update(sw=2200, sh=2200, kerf=0)
        plate, hole = d["parts"][0]["features"]
        plate.update(width=2020, height=2020)
        hole.update(diameter=10, ux=20, uy=20)
        hole["pattern"].update(nx=100, ny=100, dx=20, dy=20)
        start = time.monotonic()
        data = layout(d)
        validated = time.monotonic()
        self.assertEqual(len(data.job("G54").contours), 10001)
        plot = Plot()
        plot.resize(650, 420)
        plot.set_layout(data)
        cached = time.monotonic()
        for _ in range(4):
            plot.pan += 2j
            plot.grab()
        print(
            "10k holes, seconds validation/cache incl job/mean grab",
            validated - start,
            cached - validated,
            (time.monotonic() - cached) / 4,
        )
        plot.close()
