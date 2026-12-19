"""Mock command boundary, real Qt controls and LinuxCNC's offline preview."""

import copy
from dataclasses import replace
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qtvcp/screens/mesav2"))
sys.path.insert(0, str(ROOT / "tools"))
from PyQt5 import QtWidgets as W, QtCore as C, QtGui as G
from PyQt5.QtTest import QTest
from check_machine_guide import audit
from machine_guide import routes
from mesa_reference import Reference
from mdi_entry import Entry
from profiles_xy import NAMES, MODES, TRIANGLES, POLYGONS
from nesting import SETTINGS, SEGMENT, part, validate, pack
from workspace import Conversation, validate_document
from test_commissioning import preview
from preflight import supported
from cut_jobs import shape_job

with patch.dict(sys.modules, {"qtvcp.core": Mock()}):
    import mesav2_handler as screen

Qt = C.Qt


class QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class Mdi(QtCase):
    def entry(self, path):
        w = NS(
            mdiLine=W.QLineEdit(),
            gcodeEditor=W.QWidget(),
            gcodeFrame=W.QFrame(),
            mdiLayout=W.QHBoxLayout(),
            mdiCaption=W.QLabel(),
            mainTabs=W.QTabBar(),
        )
        w.mainTabs.addTab("MAIN")
        w.mainTabs.addTab("HELP")
        w.gcodeFrame.show()
        w.mdiLine.show()
        self.w = w
        self.dispatch, self.error = Mock(return_value=True), Mock()
        self.m = Entry(w, path, self.dispatch, self.error, Mock())
        self.addCleanup(w.gcodeFrame.close)
        self.addCleanup(w.mdiLine.close)
        return w.mdiLine

    def test_once_exact_persistent_recall_and_draft(self):
        path = self.tmp / "session"
        line = self.entry(path)
        for text in ("  G0 X10  ", "G21", "G21"):
            line.setText(text)
            QTest.keyClick(line, Qt.Key_Return)
            self.assertEqual(line.text(), "")
        self.assertEqual(path.read_text().splitlines(), ["  G0 X10  ", "G21", "G21"])
        self.assertEqual(self.dispatch.call_count, 3)
        line = self.entry(path)
        QTest.keyClicks(line, "draft")
        for key in (Qt.Key_Up, Qt.Key_Down):
            QTest.keyClick(line, key)
        self.assertEqual(line.text(), "draft")
        self.m.toggle()
        self.m.list.setCurrentRow(0)
        QTest.keyClick(self.m.list, Qt.Key_Escape)
        self.assertEqual(line.text(), "draft")
        self.m.toggle()
        self.m.list.setCurrentRow(0)
        QTest.keyClick(self.m.list, Qt.Key_Return)
        self.assertEqual(line.text(), "  G0 X10  ")
        self.m.toggle()
        self.m.list.itemClicked.emit(self.m.list.item(1))
        self.m.list.itemDoubleClicked.emit(self.m.list.item(1))
        self.assertEqual(line.text(), "G21")
        self.m.toggle()
        self.w.mainTabs.setCurrentIndex(1)
        self.assertFalse(self.m.list.isVisible())
        self.dispatch.assert_not_called()
        self.m.execute.click()
        self.dispatch.assert_called_once_with("G21")

    def test_rejection_blank_repeat_reentrancy_late_error(self):
        line = self.entry(self.tmp / "mdi")
        for text in ("", "  ", "G0\nG1"):
            line.setText(text)
            self.m.submit()
        line.setText("G0")
        repeat = G.QKeyEvent(C.QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier, "", True, 4)
        self.app.sendEvent(line, repeat)
        self.dispatch.assert_not_called()
        self.dispatch.return_value = False
        QTest.keyClick(line, Qt.Key_Enter)
        self.assertEqual(self.m.entries, [])
        self.assertEqual(line.text(), "G0")

        def delayed(text):
            self.m.submit()
            line.setText("new draft")
            return True

        self.dispatch.side_effect = delayed
        self.m.submit()
        C.QTimer.singleShot(0, lambda: self.error("late controller error"))
        self.app.processEvents()
        self.assertEqual(line.text(), "new draft")
        self.assertEqual(self.m.entries, ["G0"])
        self.assertEqual(self.dispatch.call_count, 2)

    def test_broken_history_never_retries(self):
        for path in (self.tmp / "missing" / "mdi", self.tmp):
            line = self.entry(path)
            line.setText("G90")
            self.m.submit()
            self.assertEqual(self.m.entries, ["G90"])
            self.assertTrue(self.error.called)
            self.dispatch.assert_called_once()
        bad = self.tmp / "bad"
        bad.write_bytes(b"\xff")
        self.entry(bad).setText("G94")
        self.m.submit()
        self.assertEqual(bad.read_bytes(), b"\xff")
        self.dispatch.assert_called_once()
        self.assertEqual(self.m.entries, ["G94"])

    def test_handler_rechecks_status(self):
        lc = screen.linuxcnc
        h = screen.HandlerClass.__new__(screen.HandlerClass)
        h.touch = h.frame_mode = None
        h.jogging = set()
        h._message = Mock()
        h._pin = lambda k: False
        s = Mock(
            task_state=lc.STATE_ON,
            interp_state=lc.INTERP_IDLE,
            paused=False,
            queue=0,
            inpos=True,
            current_vel=0,
            joint=[dict(velocity=0, homing=False)] * 2,
            joints=2,
            homed=(1, 1),
        )
        with patch.object(screen, "ACTION") as action, patch.object(screen, "STATUS", NS(stat=s)):
            for k, val in [
                ("paused", True),
                ("task_state", lc.STATE_ESTOP),
                ("homed", (1, 0)),
                ("queue", 1),
                ("interp_state", lc.INTERP_READING),
            ]:
                with patch.object(s, k, val):
                    self.assertFalse(h._dispatch_mdi("G21"))
            with patch.object(h, "_pin", lambda k: k == "status-recovery-required"):
                self.assertFalse(h._dispatch_mdi("G21"))
            action.CALL_MDI.assert_not_called()
            action.CALL_MDI.return_value = -1
            self.assertFalse(h._dispatch_mdi("G21"))
            action.CALL_MDI.return_value = None
            self.assertTrue(h._dispatch_mdi("G21"))
            self.assertEqual(action.CALL_MDI.call_count, 2)


class Guide(QtCase):
    def test_local_lookup_and_staleness(self):
        w = NS(leftPages=W.QStackedWidget(), rightPages=W.QStackedWidget(), mainTabs=W.QTabBar())
        ref = Reference(w, ROOT)
        for text, result in [
            ("m 65 p0", "OUT0"),
            ("M65P 1", "OUT1"),
            ("phc-manual-corner-request", "TB5"),
            ("TB5 terminal 13", "M65 P0"),
            ("TB5-16", "M65 P1"),
            ("tb5 pin 1", "Ready"),
            ("TB4 2", "positive limit"),
            ("hm2_7i97.0.inmux.00.input-09", "Error"),
        ]:
            ref.lookup(text)
            self.assertIn(result, ref.reader.toPlainText())
            self.assertIn("machine.ini", ref.reader.toPlainText())
        self.assertFalse(audit())
        rows = list(routes())
        rows[0] = replace(rows[0], endpoint="ssr.00.out-03")
        self.assertTrue(audit(entries=rows))


class Sheet(QtCase):
    def controller(self):
        h = NS(
            simulation=True,
            w=NS(coordValue=W.QLabel("G54"), mainTabs=W.QTabBar()),
            profiles=[],
            active_profile_id=None,
            _load_job=Mock(),
        )
        e = Conversation(h)
        e.backup = self.tmp / "draft.json"
        e.resize(519, 653)
        e.setStyleSheet((ROOT / "qtvcp/screens/mesav2/mesav2.qss").read_text())
        e.show()
        self.addCleanup(e.close)
        self.addCleanup(e.shutdown)
        return e

    def settle(self, e):
        for _ in range(300):
            QTest.qWait(10)
            if not e.worker and not e.timer.isActive():
                return
        self.fail("preview timeout")

    def test_all_shapes_render_and_preview_is_offline(self):
        e = self.controller()
        for i, name in enumerate(NAMES):
            e.choose(i)
            e.preview()
            self.settle(e)
            self.assertTrue(e.result and e.result.valid, (name, e.note.text()))
            self.assertFalse(e.sketch.grab().isNull())
            self.assertFalse(e.plot.grab().isNull())
            self.native(e.result)
            e.h._load_job.assert_not_called()
        e.choose(2)
        e.change("diameter", 0)
        e.preview()
        self.settle(e)
        self.assertTrue(e.plot.stale)
        self.assertFalse(e.save_button.isEnabled())
        e.accept()
        e.h._load_job.assert_not_called()
        e.change("diameter", 45)
        e.preview()
        e.change("diameter", 55)
        self.settle(e)
        self.assertAlmostEqual(abs(e.result.items[0].pairs[0][0].start - 200 - 200j), 27.5)
        e.update_access(True)
        e.load.click()
        e.h._load_job.assert_called_once()

    def native(self, layout):
        program = layout.job("G54").program()
        self.assertTrue(supported(program, 1))
        path = self.tmp / "check.ngc"
        path.write_text(program)
        canon = preview(path)
        points = []
        length = 0
        for obj in layout.items:
            for _, curve in obj.pairs:
                line = curve.points()
                if curve.entry is not None:
                    line.insert(0, curve.entry)
                if curve.exit is not None:
                    line.append(curve.exit)
                points.extend(line)
                length += sum(abs(a - b) for a, b in zip(line, line[1:]))
        actual = sum(math.dist(a, b) * 25.4 for _, a, b, *_ in canon.feed + canon.arcfeed)
        self.assertAlmostEqual(length, actual, delta=0.002 * length + 0.005)
        for axis, k in enumerate(("real", "imag")):
            self.assertAlmostEqual(
                max(getattr(z, k) for z in points), canon.max_extents[axis] * 25.4, delta=0.025
            )
            self.assertAlmostEqual(
                min(getattr(z, k) for z in points), canon.min_extents[axis] * 25.4, delta=0.025
            )
        self.assertEqual(program.count("M2\n"), 1)
        self.assertEqual(program.count("M64 P0"), program.count("M66 P2 L3 Q10"))

    def test_group_history_array_and_restore(self):
        e = self.controller()
        e.append()
        e.choose(2)
        for k, v in dict(x=200, diameter=12, side="Internal").items():
            e.change(k, v)
        e.group()
        self.assertEqual(len(e.current["features"]), 2)
        e.change("diameter", 16)
        e.undo(False)
        self.assertEqual(e.v["diameter"], 12)
        e.undo(True)
        e.apply_array()
        e.preview()
        self.settle(e)
        self.assertTrue(e.result.valid)
        self.assertTrue(e.result.items[0].pairs[0][1].inside)
        self.assertEqual(len(e.job().contours), 4)
        self.assertTrue(e.back_up())
        data = copy.deepcopy(e.state)
        e.duplicate()
        with patch.object(W.QFileDialog, "getOpenFileName", return_value=(str(e.backup), "")):
            e.restore()
        self.assertEqual(data, e.state)
        validate_document(e.state)
        e.split()
        self.assertEqual(len(e.state["parts"]), 2)

    def test_variants_and_transforms(self):
        s = dict(SETTINGS, kerf=2, lead_in=1, lead_out=1)
        for name, field, values in [
            ("Polygon", "polygon", POLYGONS),
            ("Triangle", "triangle", TRIANGLES),
            ("Rectangle", "corner1", ("Scoop", "Round", "Chamfer", "Sharp")),
        ]:
            for val in values:
                p = part(name)
                p["features"][0][field] = val
                p["places"][0][2] = 33
                self.native(validate([p], s))
        for mode in MODES:
            p = part("Line / arc")
            p["features"][0]["segments"] = [
                dict(SEGMENT, mode=mode),
                dict(SEGMENT, mode="Polar line", length=15),
            ]
            self.native(validate([p], SETTINGS))
        p = part("Circle")
        p.update(scale=2, mirror=True)
        c = validate([p], s).items[0].pairs[0][1]
        self.assertAlmostEqual(abs(c.start - 200 - 200j), 81)
        self.assertAlmostEqual(abs(c.start - c.entry), 1)
        self.assertFalse(c.segments[0][2])
        self.native(validate([p], s))
        v = part("Flange")["features"][0]
        old = shape_job("Flange", dict(v, **s, x=200, y=200, angle=0), "G54")
        self.assertEqual(old.contours, validate([part("Flange")], s).job("G54").contours)

    def test_nest_mixed_internal_first_locked_repeatable(self):
        s = dict(SETTINGS, sw=750, sh=355, kerf=1.5, lead_in=1, percent=60)
        pieces = [dict(part("Flange"), qty=2), part("Gusset")]
        duplicate = copy.deepcopy(pieces)
        data = pack(pieces, s)
        self.assertTrue(data.valid, data.errors)
        self.assertEqual(pack(duplicate, s).job("G54"), data.job("G54"))
        self.assertEqual(len(data.job("G54").contours), 21)
        self.assertTrue(data.items[0].box.intersects(data.items[2].box))
        for obj in data.items[:2]:
            self.assertEqual([c.inside for _, c in obj.pairs], [True] * 9 + [False])
            center = complex(*obj.pose[:2])
            for _, c in obj.pairs[1:-1]:
                self.assertAlmostEqual(abs(c.segments[0][1] - center), 120)
        self.native(data)
        pieces[0]["places"][0][3] = True
        fixed = pieces[0]["places"][0].copy()
        pack(pieces, dict(s, turns="90"))
        self.assertEqual(pieces[0]["places"][0], fixed)
        self.assertEqual(pieces[0]["places"][1][2], 90)
        with self.assertRaisesRegex(ValueError, "Cancelled"):
            pack(pieces, s, lambda: True)

    def test_invalid_never_exports(self):
        s = dict(SETTINGS, sw=350)
        for data in [
            validate([part(), part()], s),
            validate([part(), part(x=301)], SETTINGS),
            validate([part(y=31)], dict(s, lead_in=6)),
            pack([dict(part("Flange"), qty=2)], s),
            validate([part("Ring"), part("Circle")], s),
        ]:
            self.assertFalse(data.valid)
            with self.assertRaises(ValueError):
                data.job("G54")

    def test_cancellation_pending_and_intermediate_text(self):
        e = self.controller()
        e.choose(4)
        e.change("qty", 90)
        e.preview(True)
        e.cancel()
        self.settle(e)
        self.assertFalse(e.result)
        self.assertFalse(e.save_button.isEnabled())
        e.h._load_job.assert_not_called()
        e.change("qty", 1)
        e.preview()
        self.settle(e)
        e.inputs["outer"].lineEdit().clear()
        self.assertFalse(e.save_button.isEnabled())
        self.assertTrue(e.plot.stale)

    def test_mirror_arc_and_single_kerf(self):
        p = part("Line / arc")
        p["features"][0]["segments"] = [dict(SEGMENT, mode="End + radius", arc_r=-65)]
        p["mirror"] = True
        c = validate([p], SETTINGS).items[0].pairs[0][1]
        self.assertIn("G2 ", c.moves(1500, 100)[1])
        self.assertEqual(c.segments[0][0], 120 + 240j)
        self.native(validate([p], SETTINGS))
        p = part("Flange")
        p["flip"] = True
        layout = validate([p], dict(SETTINGS, kerf=2, lead_in=1, lead_out=2))
        for _, c in layout.items[0].pairs:
            self.assertEqual(c.segments[0][2], c.inside)
            self.assertAlmostEqual(abs(c.start - c.entry), 1)
            self.assertAlmostEqual(abs(c.start - c.exit), 2)
        self.native(layout)

    def test_invalid_geometry_and_internal_containment(self):
        for name, key, value in [
            ("Flange", "hole", 0),
            ("Rectangle", "height", 0),
            ("Slot", "width", 2),
            ("Sector", "sweep", 360),
            ("Triangle", "width", 0),
            ("Star", "points", 1),
        ]:
            p = part(name)
            p["features"][0][key] = value
            with self.assertRaises(ValueError):
                validate([p], SETTINGS)
        p = part()
        p["features"].append(dict(part("Circle")["features"][0], side="Internal", ux=130, diameter=15))
        with self.assertRaisesRegex(ValueError, "outside parent"):
            validate([p], SETTINGS)
