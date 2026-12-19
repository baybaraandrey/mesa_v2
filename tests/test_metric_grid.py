"""Offline checks for the Conversational preview. No controller or live preferences."""

import copy
import math
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SCREEN = Path(__file__).resolve().parents[1] / "qtvcp/screens/mesav2"
sys.path.insert(0, str(SCREEN))
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from PyQt5.QtTest import QTest
from drawings import Plot, edge_distances
from metric_grid import spacing, number, indices
from nesting import SETTINGS, part, new_feature, validate
from profiles_xy import Curve, qpoint
from workspace import Conversation


class Scale(unittest.TestCase):
    def test_targets_and_labels(self):
        for span, major, minor, unit in [
            (12000, 1000, 200, "m"),
            (6000, 500, 100, "m"),
            (600, 50, 10, "mm"),
            (60, 5, 1, "mm"),
            (12, 1, 0.2, "mm"),
            (2.4, 0.2, 0.05, "mm"),
            (0.12, 0.01, 0.002, "mm"),
        ]:
            s = spacing(1200 / span, 1200)
            self.assertEqual((s.major, s.minor, s.unit), (major, minor, unit))
            self.assertEqual(float(s.label(minor, minor)), minor / (1000 if unit == "m" else 1))
            self.assertEqual(s.label(1000), "1" if unit == "m" else "1000")
            self.assertEqual(s.label(-0.0), "0")
            self.assertEqual(len(set(s.label(i * major) for i in range(-5, 6))), 11)
        self.assertEqual(number(-0.000001), "0")
        self.assertEqual(list(indices(-49, 41, 10)), list(range(-4, 5)))
        self.assertEqual(list(indices(-0.3, 0.3, 0.1)), list(range(-3, 4)))
        for bad in (0, -1, math.nan, math.inf):
            self.assertIsNone(spacing(bad, 500))
            self.assertIsNone(spacing(1, bad))
            self.assertFalse(indices(-10, 10, bad))

    def test_hysteresis(self):
        s = spacing(1, 800)
        for desired in [141, 143, 140, 144]:
            s = spacing(100 / desired, 800, s)
            self.assertEqual(s.major, 100)
        self.assertEqual(spacing(100 / 155, 800, s).major, 200)
        s = spacing(0.5, 1000)
        self.assertEqual(s.unit, "m")
        self.assertEqual(spacing(0.5, 980, s).unit, "m")
        s = spacing(0.5, 940, s)
        self.assertEqual(s.unit, "mm")
        self.assertEqual(spacing(0.5, 1020, s).unit, "mm")
        self.assertEqual(spacing(0.5, 1060, s).unit, "m")


class RecordingPainter(G.QPainter):
    """Collect the actual Qt text rectangles used by the renderer."""

    def __init__(self, image):
        super().__init__(image)
        self.labels = []
        self.bars = []

    def drawText(self, *args):
        if isinstance(args[0], C.QRectF):
            rect, _, text = args
        else:
            x, y, text = args
            fm = self.fontMetrics()
            rect = C.QRectF(x, y - fm.ascent(), fm.horizontalAdvance(text), fm.height())
        self.labels.append((rect, text))
        super().drawText(*args)

    def drawLine(self, *args):
        if len(args) == 1 and isinstance(args[0], C.QLineF):
            self.bars.append(args[0])
        super().drawLine(*args)


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.plot = Plot()
        self.addCleanup(self.plot.close)
        self.plot.resize(596, 373)
        self.plot.show()
        self.app.processEvents()

    def render(self, dpr=1):
        p = self.plot
        image = G.QImage(p.width() * dpr, p.height() * dpr, G.QImage.Format_RGB32)
        image.setDevicePixelRatio(dpr)
        painter = RecordingPainter(image)
        font = G.QFont("DejaVu Sans Mono")
        font.setPixelSize(12)
        painter.setFont(font)
        try:
            p.draw_view(painter, p.camera())
        finally:
            painter.end()
        return painter

    def test_nominal_edges_and_outside(self):
        p = self.plot
        plate = part(x=1250, y=400)
        plate["features"][0].update(width=300, height=200, origin="Lower left")
        s = dict(SETTINGS, sw=6000, sh=2000, kerf=2, lead_in=20, lead_out=15)
        p.set_layout(validate([plate], s))
        p.selected = (0, 0)
        self.assertEqual(p.nest.getRect(), (1250, 400, 300, 200))
        self.assertEqual(edge_distances(p.stock, p.nest), (1250, 4450, 400, 1400))
        self.assertGreater(p.job.height(), p.nest.height())
        p.fit("job")
        cam = p.camera()
        for t in p.traces:
            for z in (t.entry, t.exit, *t.points):
                self.assertTrue(cam.view.adjusted(27, 27, -27, -27).contains(qpoint(cam.screen(z))))
        plate["places"][0][0] = -25
        p.set_layout(validate([plate], s))
        self.assertFalse(p.layout_data.valid)
        self.assertEqual(edge_distances(p.stock, p.nest)[0], -25)
        self.assertTrue(any("L -25" in label for _, label in self.render().labels))
        p.fit("sheet")
        self.assertAlmostEqual(p.camera().transform.mapRect(p.stock).left(), p.LEFT + 28)

    def test_mirrored_rotated_group_and_copies(self):
        a = part("Circle")
        hole = new_feature("Circle")
        hole.update(diameter=14, side="Internal", ux=5)
        a["features"] += [hole, dict(new_feature("Circle"), ux=120, diameter=40)]
        a.update(qty=2, mirror=True, places=[[240, 220, 30, False], [430, 300, 90, False]])
        data = validate([a], dict(SETTINGS, sx=-45, sy=-30, kerf=1.5))
        self.assertTrue(data.valid, data.errors)
        p = self.plot
        p.set_layout(data)
        box = p.bounds[(0, 0)]
        self.assertAlmostEqual(box.left(), 240 - 120 * math.cos(math.pi / 6) - 20)
        self.assertAlmostEqual(box.top(), 140)
        self.assertAlmostEqual(box.right(), 280)
        self.assertAlmostEqual(box.bottom(), 260)
        self.assertEqual(p.nest, box.united(p.bounds[(0, 1)]))
        self.assertAlmostEqual(edge_distances(p.stock, box)[2], 170)
        self.assertTrue(any("Nest " in label for _, label in self.render().labels))

    def test_empty_invalid_and_ruler_alignment(self):
        p = self.plot
        self.assertFalse(p.stock.isValid())
        self.assertFalse(any("edges" in text for _, text in self.render().labels))
        p.resize(0, 0)
        self.assertIsNone(p.camera())
        p.resize(640, 420)
        p.mag = math.nan
        self.assertIsNone(p.camera())
        p.fit()
        p.set_layout(validate([part()], dict(SETTINGS, sx=-300, sy=-75, sw=6000, sh=2000)))
        p.pan = 180 - 55j
        self.render()
        self.assertTrue(any(value < 0 for _, value, _, _ in p.axes(p.camera())))
        original = p.interval
        p.pan += -310 + 100j
        self.render()
        self.assertEqual(p.interval, original)
        for w, h in [(596, 373), (640, 421), (903, 733)]:
            p.resize(w, h)
            for zoom in (1, 10, 100, 1000):
                p.fit()
                p.zoom(zoom)
                for dpr in (1, 2):
                    painter = self.render(dpr)
                    cam = p.camera()
                    ticks = p.axes(cam)
                    self.assertLess(len(ticks), (w + h) / 10 + 4)
                    for line, mm, major, x in ticks:
                        pos = cam.transform.map(qpoint(mm if x else 1j * mm))
                        self.assertLess(abs(line.x1() - pos.x() if x else line.y1() - pos.y()), 1)
                        self.assertTrue(
                            any(
                                (tick.x1() == line.x1() and tick.y1() == cam.view.bottom())
                                if x
                                else (tick.y1() == line.y1() and tick.x2() == cam.view.left())
                                for tick in painter.bars
                            )
                        )
                    for i, (r, text) in enumerate(painter.labels):
                        self.assertTrue(C.QRectF(p.rect()).contains(r), (text, r))
                        self.assertFalse(
                            any(r.intersects(prev) for prev, _ in painter.labels[:i]), painter.labels
                        )
                    bars = [
                        line for line in painter.bars if line.y1() > h - p.STATUS and line.length() > 10
                    ]
                    if bars:
                        self.assertAlmostEqual(bars[0].length(), p.interval.major * cam.scale)

    def test_same_job_coordinate_on_both_ruler_scales(self):
        p = self.plot
        p.set_layout(validate([part()], dict(SETTINGS, sw=6000, sh=2000)))
        p.fit("sheet")
        for unit, text in (("m", "1"), ("mm", "1000")):
            cam = p.camera()
            labels = self.render().labels
            x = cam.screen(1000).real
            self.assertEqual(p.interval.unit, unit)
            self.assertTrue(
                any(
                    t == text and r.top() > cam.view.bottom() and abs(r.center().x() - x) < 1
                    for r, t in labels
                )
            )
            p.grid = False
            self.assertEqual(
                [pair for pair in labels if "Major" not in pair[1]],
                [pair for pair in self.render().labels if "Major" not in pair[1]],
            )
            p.grid = True
            if unit == "mm":
                self.assertFalse(cam.view.contains(qpoint(cam.zero)))
                self.assertFalse(any(t == "0" for r, t in labels))
            p.zoom(100, cam.screen(1000 + 1000j))

    def test_mouse_and_wheel_keep_geometry_aligned(self):
        p = self.plot
        p.set_layout(validate([part()], SETTINGS.copy()))
        p.grab()
        anchor = C.QPointF(199, 139)
        z = p.camera().world(199 + 139j)
        event = G.QWheelEvent(
            anchor,
            anchor,
            C.QPoint(),
            C.QPoint(0, 120),
            C.Qt.NoButton,
            C.Qt.NoModifier,
            C.Qt.NoScrollPhase,
            False,
        )
        W.QApplication.sendEvent(p, event)
        self.assertAlmostEqual(p.mag, 1.25)
        self.assertLess(abs(p.camera().screen(z) - (199 + 139j)), 1)
        start = p.camera().screen(0)
        QTest.mousePress(p, C.Qt.LeftButton, pos=anchor.toPoint())
        W.QApplication.sendEvent(
            p,
            G.QMouseEvent(
                C.QEvent.MouseMove,
                anchor + C.QPointF(110, -50),
                C.Qt.NoButton,
                C.Qt.LeftButton,
                C.Qt.NoModifier,
            ),
        )
        QTest.mouseRelease(p, C.Qt.LeftButton, pos=C.QPoint(309, 89))
        self.assertLess(abs(p.camera().screen(0) - start - (110 - 50j)), 1)
        p.repaint()
        self.app.processEvents()
        with patch.object(p, "draw_traces", wraps=p.draw_traces) as draw:
            for pos in (anchor, C.QPointF(5, 5)):
                W.QApplication.sendEvent(
                    p,
                    G.QMouseEvent(C.QEvent.MouseMove, pos, C.Qt.NoButton, C.Qt.NoButton, C.Qt.NoModifier),
                )
                self.app.processEvents()
            draw.assert_not_called()

    def test_prefs_selection_fit_and_program(self):
        with tempfile.TemporaryDirectory() as root:
            pref = C.QSettings(root + "/test.prefs", C.QSettings.IniFormat)
            handler = SimpleNamespace(
                simulation=True,
                feed_settings=pref,
                profiles=[],
                active_profile_id=None,
                w=SimpleNamespace(coordValue=W.QLabel("G54")),
                _load_job=Mock(),
            )
            editor = Conversation(handler)
            editor.backup = Path(root) / "draft.json"
            editor.canvas.resize(600, 653)
            editor.canvas.show()
            self.addCleanup(editor.canvas.close)
            self.addCleanup(editor.shutdown)
            self.assertFalse(editor.fit_job.isEnabled())
            a = part("Circle")
            a.update(qty=2, places=[[200, 200, 30, False], [380, 250, 20, False]])
            editor.state["parts"] = [a, part("Slot", 130, 100)]
            editor.updated()
            editor.preview()
            for _ in range(200):
                if not editor.worker:
                    break
                QTest.qWait(10)
            p = editor.plot
            self.assertTrue(editor.result.valid)
            before = editor.result.job("G54").program().encode()
            state = copy.deepcopy(editor.state)
            version = editor.version
            editor.parts.setCurrentRow(1)
            self.assertEqual(p.selected, (1, 0))
            editor.parts.clearSelection()
            self.assertIsNone(p.selected)
            editor.parts.setCurrentRow(0)
            editor.instance(1)
            self.assertEqual(p.selected, (0, 1))
            editor.fit_job.click()
            self.assertEqual(p.mode, "job")
            p.zoom(1.25)
            p.pan += 25 - 25j
            view = p.camera()
            self.assertTrue(p.grid)
            editor.grid.click()
            self.assertFalse(p.grid)
            self.assertEqual(p.camera().transform, view.transform)
            self.assertEqual(p.selected, (0, 1))
            self.assertFalse(Conversation(handler).plot.grid)
            editor.nest_bounds.click()
            self.assertIsNone(p.selected)
            editor.fit_sheet.click()
            self.assertEqual(p.mode, "sheet")
            self.assertEqual(editor.version, version)
            self.assertEqual(editor.state, state)
            self.assertEqual(before, editor.result.job("G54").program().encode())
            handler._load_job.assert_not_called()
            editor.change("sw", 0)
            self.assertFalse(p.stock.isValid())
            self.assertFalse(editor.fit_sheet.isEnabled())
            self.assertFalse(editor.fit_job.isEnabled())
            editor.shutdown()
            editor.dirty = False

    def test_dense_pan_and_zoom_reuse_curves(self):
        a = part("Flange")
        a.update(
            qty=120, places=[[150 + i % 20 * 300, 170 + i // 20 * 340, 13, False] for i in range(120)]
        )
        a["features"][0].update(outer=260, pitch=210)
        data = validate([a], dict(SETTINGS, sw=6000, sh=2050, margin=3, gap=0))
        self.assertTrue(data.valid, data.errors[:1])
        p = self.plot
        p.set_layout(data)
        self.assertEqual(len(p.traces), 1200)
        with patch.object(Curve, "points", side_effect=AssertionError("Retessellation")):
            start = perf_counter()
            for _ in range(12):
                p.pan += 2 - 1j
                p.zoom(1.05)
                p.grab()
            print(f"1200 contours, mean pan/zoom render {(perf_counter() - start) * 1000 / 12:.1f} ms")
