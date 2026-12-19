"""Exercise the screen with Qt's virtual touchscreen and isolated mock actions."""

import ctypes
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
SCREEN = ROOT / "qtvcp/screens/mesav2"
sys.path.insert(0, str(SCREEN))
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W, uic, sip
from PyQt5.QtTest import QTest
from touch_mode import TouchMode
from workspace import Conversation
from mdi_entry import Entry
from mesa_reference import Reference
from fabrication_examples import example
from nesting import pack

with patch.dict(sys.modules, {"qtvcp.core": Mock()}):
    from mesav2_handler import MaterialDialog
Qt = C.Qt


def virtual_device():
    # PyQt exposes QTest.touchEvent but omits the Qt 5 device factory. Qt owns the device.
    factory = getattr(
        ctypes.CDLL("libQt5Gui.so.5"), "_ZN5QTest17createTouchDeviceEN12QTouchDevice10DeviceTypeE"
    )
    factory.argtypes = [ctypes.c_int]
    factory.restype = ctypes.c_void_p
    return sip.wrapinstance(factory(int(G.QTouchDevice.TouchScreen)), G.QTouchDevice)


def window():
    ui = ET.parse(SCREEN / "mesav2.ui").getroot()
    ui.remove(ui.find("customwidgets"))
    for widget in ui.iter("widget"):
        if widget.get("class") in ("StatusLabel", "GCodeGraphics", "GcodeDisplay", "DROLabel"):
            widget.set("class", "QLabel")
            for prop in widget.findall("property"):
                if prop.get("stdset") == "0":
                    widget.remove(prop)
    return uic.loadUi(io.BytesIO(ET.tostring(ui)))


class Touch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])
        cls.device = virtual_device()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.actions = Mock()
        self.w = w = window()
        w.resize(1280, 720)
        w.setStyleSheet(
            (SCREEN / "mesav2.qss").read_text().replace("qproperty-background_color: #000000;", "")
        )
        self.addCleanup(w.close)
        h = self.handler = NS(
            w=w,
            feed_settings=C.QSettings(str(self.folder / "prefs"), C.QSettings.IniFormat),
            simulation=True,
            active_profile_id=None,
            profiles=[],
            _load_job=self.actions.load,
            _stop_all_jogs=self.actions.stop,
        )
        for t in ("MAIN", "MATERIALS", "DIAGNOSTICS", "SIMULATION"):
            w.mainTabs.addTab(t)
        self.e = e = h.conversation = Conversation(h)
        e.backup = self.folder / "sheet.json"
        self.addCleanup(e.shutdown)
        w.leftPages.addWidget(e.canvas)
        w.rightPages.addWidget(e)
        w.mainTabs.addTab("CONVERSATIONAL")
        h.reference = Reference(w, ROOT)
        w.mainTabs.currentChanged.connect(w.leftPages.setCurrentIndex)
        w.mainTabs.currentChanged.connect(w.rightPages.setCurrentIndex)
        h.mdi = Entry(w, self.folder / "history", self.actions.send, lambda msg: None, lambda: None)
        w.coordValue.setText("G54")
        for b in (w.btn_abort, w.btn_estop, w.btn_run):
            b.clicked.connect(self.actions.click)
        for jog in (w.jogXMinus, w.jogXPlus, w.jogYMinus, w.jogYPlus):
            jog.pressed.connect(self.actions.start)
            jog.released.connect(self.actions.stop)
        for field in (
            w.feedOverride,
            w.jogRate,
            w.rapidOverride,
            w.nominalProgramFeed,
            w.simStartupDelay,
        ):
            field.valueChanged.connect(self.actions.setting)
        self.m = m = TouchMode(h)
        self.addCleanup(m.close)
        self.pad = m.pad
        w.show()
        w.activateWindow()
        QTest.qWait(20)

    def sequence(self, w):
        return QTest.touchEvent(w.window(), self.device)

    def tap(self, w, point=None):
        self.assertTrue(w.isVisible(), w.objectName())
        p = point or w.rect().center()
        self.sequence(w).press(0, p, w).commit()
        self.sequence(w).release(0, p, w).commit()
        QTest.qWait(3)

    def key(self, *names):
        for k in names:
            self.assertTrue(self.pad.isVisible(), k)
            self.tap(self.pad.keys[k])

    def mode(self):
        self.tap(self.m.toggle)
        self.assertTrue(self.m.enabled)

    def test_mdi(self):
        self.assertFalse(self.m.enabled)
        self.mode()
        w = self.w
        self.tap(w.mdiLine)
        self.assertIs(self.pad.target, w.mdiLine)
        self.key(
            "ABC",
            "G",
            "1",
            "Space",
            "X",
            "1",
            "2",
            "5",
            ".",
            "5",
            "Space",
            "Y",
            "-",
            "2",
            "0",
            "Space",
            "F",
            "2",
            "0",
            "0",
            "0",
            "Done",
        )
        wanted = "G1 X125.5 Y-20 F2000"
        self.assertEqual(w.mdiLine.text(), wanted)
        self.assertFalse(self.actions.mock_calls)
        self.tap(self.handler.mdi.execute)
        self.actions.send.assert_called_once_with(wanted)
        self.assertEqual(w.mdiLine.text(), "")

    def tab(self, i):
        self.tap(self.w.mainTabs, self.w.mainTabs.tabRect(i).center())
        self.assertEqual(self.w.mainTabs.currentIndex(), i)

    def wait(self):
        e = self.e
        for _ in range(350):
            QTest.qWait(10)
            if not (
                e.worker
                or e.timer.isActive()
                or e.pattern_panel.worker
                or e.pattern_panel.timer.isActive()
            ):
                return
        self.fail("timeout")

    def test_prefs_keyboard_and_modal(self):
        m, w = self.m, self.w
        self.mode()
        self.assertEqual(m.settings.value("input_mode"), "Touch")
        self.tap(w.mdiLine)
        self.key("#+=", "#", "5", "3", "9", "9", "[", "1", "]")
        self.tap(self.pad.hide_button)
        self.assertFalse(self.pad.isVisible())
        self.tap(w.mdiLine)
        self.assertEqual(self.pad.page, "123")
        self.key("All", "0", "Cancel")
        self.assertEqual(w.mdiLine.text(), "#5399[1]")
        self.tap(w.mdiLine)
        self.key("All", "1", "2", "←", "4")
        self.tap(m.toggle)
        self.assertEqual(w.mdiLine.text(), "142")
        self.assertFalse(self.pad.isVisible())
        self.assertTrue(w.mdiLine.hasFocus())
        for _ in range(3):
            self.mode()
            self.tap(m.toggle)
        self.mode()
        d = MaterialDialog(parent=w)
        d.setModal(True)
        d.show()
        QTest.qWait(35)
        self.assertFalse(self.pad.isVisible())
        self.tap(d.controls["name"])
        self.key("ABC", "⇧", "A", "b", "Space", "1", "2", "3", "123", "Next")
        self.assertEqual(d.controls["name"].text(), "Ab 123")
        self.assertIs(self.pad.target, d.controls["material"])
        self.key("Next", "3", ".", "5", "Done")
        self.assertEqual(d.controls["thickness_mm"].value(), 3.5)
        notes = d.controls["notes"]
        d.findChild(W.QScrollArea).ensureWidgetVisible(notes)
        self.tap(notes.viewport())
        self.key("1", "↵", "2")
        self.assertEqual(notes.toPlainText(), "1\n2")
        d.reject()
        self.assertFalse(self.pad.isVisible())
        self.assertFalse(self.actions.mock_calls)

    def test_staging_and_forms(self):
        self.mode()
        w = self.w
        self.tap(w.feedOverrideValue)
        self.key("5", "0", "Done")
        self.assertFalse(self.actions.mock_calls)
        self.tap(w.feedOverrideValue)
        self.assertEqual(self.pad.buffer, "50")
        self.key("Apply")
        self.actions.setting.assert_called_once_with(50)
        self.actions.reset_mock()
        self.tab(1)
        old = w.nominalProgramFeed.value()
        self.tap(w.nominalProgramFeed)
        self.key("1", "2", "3", "Done")
        self.assertEqual(w.nominalProgramFeed.value(), old)
        self.tap(w.nominalProgramFeed)
        self.key("Cancel")
        self.tab(3)
        self.tap(w.simStartupDelay)
        self.key("1", "Cancel")
        self.tab(4)
        self.wait()
        e = self.e
        old = e.job().program()
        self.tap(e.inputs["width"])
        self.key("8", "8", ".", "5")
        self.wait()
        self.assertEqual(e.v["width"], 88.5)
        self.key("Cancel")
        self.wait()
        self.assertEqual(e.job().program(), old)
        self.tap(e.inputs["x"])
        self.key("Clear", "±")
        self.assertFalse(self.pad.keys["Done"].isEnabled())
        self.key("1", "2", ".", "5")
        self.assertEqual(e.value("x"), -12.5)
        self.key("0", "0", "1")
        self.assertFalse(self.pad.keys["Done"].isEnabled())
        self.key("⌫", "Cancel")
        self.assertFalse(self.actions.mock_calls)

    def test_contacts(self):
        self.mode()
        w = self.w
        b = w.jogXPlus
        p = b.rect().center()

        def down():
            self.actions.reset_mock()
            self.sequence(b).press(0, p, b).commit()
            self.actions.start.assert_called_once()

        def up():
            self.sequence(b).release(0, p, b).commit()
            self.actions.stop.assert_called_once()
            self.actions.start.assert_called_once()

        down()
        up()
        down()
        self.sequence(b).move(0, C.QPoint(-22, 0), b).commit()
        self.sequence(b).move(0, p, b).commit()
        up()
        down()
        self.sequence(b).stationary(0).press(1, p, w.jogYPlus).commit()
        self.sequence(b).stationary(0).release(1, p, w.jogYPlus).commit()
        up()
        for t in (C.QEvent.UngrabMouse, C.QEvent.WindowDeactivate, C.QEvent.TouchCancel):
            down()
            if t == C.QEvent.TouchCancel:
                self.app.sendEvent(w, G.QTouchEvent(t, self.device))
            else:
                self.app.sendEvent(b if t == C.QEvent.UngrabMouse else w, C.QEvent(t))
            up()
        down()
        self.m.toggle.click()
        up()
        self.mode()
        down()
        b.hide()
        up()
        b.show()
        down()
        d = W.QDialog(w)
        d.open()
        d.reject()
        up()
        self.actions.reset_mock()
        b = w.btn_run
        self.sequence(b).press(0, p, b).commit()
        self.sequence(b).move(0, p + C.QPoint(0, 18), b).commit()
        self.sequence(b).release(0, p, b).commit()
        self.assertFalse(self.actions.mock_calls)
        for b in (w.btn_run, w.btn_abort, w.btn_estop):
            self.actions.reset_mock()
            self.tap(b)
            for t in (C.QEvent.MouseButtonPress, C.QEvent.MouseButtonRelease):
                pos = b.rect().center()
                event = G.QMouseEvent(
                    t,
                    C.QPointF(pos),
                    C.QPointF(b.mapTo(w, pos)),
                    C.QPointF(b.mapToGlobal(pos)),
                    Qt.LeftButton,
                    Qt.NoButton,
                    Qt.NoModifier,
                    Qt.MouseEventSynthesizedBySystem,
                )
                self.app.sendEvent(b, event)
            self.actions.click.assert_called_once()

    def test_mouse_and_table(self):
        self.mode()
        w = self.w
        QTest.mouseClick(w.mdiLine, Qt.LeftButton)
        self.assertTrue(self.pad.isVisible())
        QTest.mouseClick(self.pad.keys["5"], Qt.LeftButton)
        self.assertEqual(w.mdiLine.text(), "5")
        QTest.mouseClick(self.pad.keys["Done"], Qt.LeftButton)
        QTest.mousePress(w.jogXPlus, Qt.LeftButton)
        self.actions.start.assert_called_once()
        QTest.mouseRelease(w.jogXPlus, Qt.LeftButton)
        self.actions.stop.assert_called_once()
        self.tab(1)
        t = w.materialsTable
        t.setRowCount(35)
        t.setItem(0, 0, W.QTableWidgetItem("text"))
        self.tap(t.viewport(), t.visualItemRect(t.item(0, 0)).center())
        self.assertTrue(self.pad.isVisible())
        self.key("All", "7", "Done")
        self.tab(2)
        self.tap(w.errorLog.viewport())
        self.assertFalse(self.pad.isVisible())

    def button(self, name):
        return next(b for b in self.w.findChildren(W.QPushButton) if b.isVisible() and b.text() == name)

    def chooser(self, action, base, suffix):
        errors = []

        def enter():
            dlg = W.QApplication.activeModalWidget()
            try:
                self.assertIsInstance(dlg, W.QFileDialog)
                field = dlg.findChild(W.QLineEdit, "fileNameEdit")
                self.tap(field)
                self.key("All", "ABC", *base, "Space", "2", ".", *suffix, "Done")
                self.assertEqual(field.text(), base + " 2." + suffix)
                self.assertTrue(dlg.isVisible())
                buttons = dlg.findChild(W.QDialogButtonBox)
                self.tap(buttons.button(buttons.Save if action == "SAVE" else buttons.Open))
                self.assertFalse(dlg.isVisible())
            except Exception as exc:
                errors.append(exc)
                if dlg:
                    dlg.reject()

        C.QTimer.singleShot(120, enter)
        self.tap(self.button(action))
        if errors:
            raise errors[0]
        self.wait()

    def test_finger_job(self):
        self.mode()
        self.tab(4)
        self.wait()
        original = example("08")
        (self.folder / "part 2.json").write_text(json.dumps(original))
        e = self.e
        self.chooser("RESTORE", "part", "json")
        self.tap(e.inputs["@od"])
        self.key("1", "9", "0", ".", "5", "Done")
        self.wait()
        self.tap(self.button("Linear"))
        panel = e.pattern_panel
        self.tap(panel.controls["dx"])
        self.key("2", "1", "5", "Done")
        self.wait()
        self.tap(panel.apply_btn)
        self.wait()
        self.tap(self.button("NEST"))
        self.wait()
        self.assertTrue(e.result.valid, e.report.toPlainText())
        from patterns import new

        p = original["parts"][0]
        p["features"][0]["spec"]["od"] = 190.5
        p["pattern"] = dict(new("Linear"), dx=215.0)
        expected = pack(original["parts"], original["settings"]).job("G54").program()
        self.assertEqual(e.job().program(), expected)
        preview = [(t.nominal, t.cut) for t in e.plot.traces]
        self.assertTrue(preview)
        old = Path.cwd()
        try:
            os.chdir(self.folder)
            self.chooser("SAVE", "test", "ngc")
        finally:
            os.chdir(old)
        self.assertEqual((self.folder / "test 2.ngc").read_text(), expected)
        self.chooser("RESTORE", "test", "json")
        self.assertEqual(e.job().program(), expected)
        ref = self.handler.reference
        self.tab(ref.tab)
        self.tap(ref.search)
        self.key("ABC", "m", "o", "t", "i", "o", "n", "Done")
        self.assertGreater(ref.results.count(), 0)
        # Repeat through the original Desktop widgets and compare the plotted paths too.
        self.tap(self.m.toggle)
        self.w.mainTabs.setCurrentIndex(4)
        e.state = example("08")
        e.updated()
        self.wait()
        e.inputs["@od"].setValue(190.5)
        self.wait()
        QTest.mouseClick(self.button("Linear"), Qt.LeftButton)
        panel.controls["dx"].setValue(215)
        self.wait()
        QTest.mouseClick(panel.apply_btn, Qt.LeftButton)
        self.wait()
        QTest.mouseClick(self.button("NEST"), Qt.LeftButton)
        self.wait()
        self.assertEqual(preview, [(t.nominal, t.cut) for t in e.plot.traces])
        self.assertEqual(e.job().program(), expected)
        self.assertFalse(self.actions.mock_calls)

    def test_popup_scroll_and_pinch(self):
        self.mode()
        w = self.w
        self.tap(w.jogIncrement)
        view = w.jogIncrement.view()
        self.assertTrue(view.isVisible())
        self.tap(view.viewport(), view.visualRect(view.model().index(2, 0)).center())
        self.assertEqual(w.jogIncrement.currentIndex(), 2)
        self.assertFalse(self.pad.isVisible())
        self.tab(1)
        view = w.materialsTable
        view.setRowCount(80)
        port = view.viewport()
        p = port.rect().center()
        q = p - C.QPoint(0, 80)
        self.sequence(port).press(0, p, port).commit()
        self.sequence(port).move(0, q, port).commit()
        self.sequence(port).release(0, q, port).commit()
        self.assertGreater(view.verticalScrollBar().value(), 0)
        self.assertFalse(self.pad.isVisible())
        self.tab(4)
        self.wait()
        plot = self.e.plot
        state = json.dumps(self.e.state)
        p = plot.rect().center()
        q = p + C.QPoint(50, 5)
        self.sequence(plot).press(0, p, plot).commit()
        self.sequence(plot).move(0, q, plot).commit()
        self.sequence(plot).release(0, q, plot).commit()
        self.assertAlmostEqual(plot.pan, 50 + 5j)
        self.sequence(plot).press(0, p, plot).commit()
        self.sequence(plot).move(0, p, plot).press(1, q, plot).commit()
        self.sequence(plot).move(0, p, plot).move(1, q + C.QPoint(52, 5), plot).commit()
        self.sequence(plot).release(0, p, plot).release(1, q + C.QPoint(52, 5), plot).commit()
        self.assertGreater(plot.mag, 1)
        self.assertEqual(json.dumps(self.e.state), state)
        self.assertFalse(self.actions.mock_calls)

    def test_history_rejection_stop_and_interrupt(self):
        self.mode()
        w = self.w
        mdi = self.handler.mdi
        w.mdiLine.setText("#5399")
        self.tap(w.mdiLine)
        QTest.keyClick(w.mdiLine, Qt.Key_Return)
        self.assertFalse(self.actions.mock_calls)
        self.actions.send.return_value = False
        self.tap(mdi.execute)
        self.assertEqual(w.mdiLine.text(), "#5399")
        self.assertFalse(mdi.entries)
        self.actions.send.return_value = True
        self.tap(mdi.execute)
        self.assertEqual(mdi.entries, ["#5399"])
        self.actions.reset_mock()
        self.tap(self.button("HISTORY"))
        self.tap(mdi.list.viewport(), mdi.list.visualItemRect(mdi.list.item(0)).center())
        self.assertEqual(w.mdiLine.text(), "#5399")
        self.tap(w.mdiLine)
        self.m.interrupt()
        self.assertFalse(self.pad.isVisible())
        self.tap(w.mdiLine)
        self.tab(2)
        self.assertFalse(self.pad.isVisible())
        self.assertFalse(self.actions.mock_calls)
        self.tab(0)
        self.tap(w.mdiLine)
        self.tap(w.btn_abort)
        self.actions.click.assert_called_once()
        self.assertFalse(self.pad.isVisible())
        self.assertEqual(w.mdiLine.text(), "#5399")

    def test_partial_number_and_locale(self):
        self.mode()
        self.tab(4)
        self.wait()
        spin = self.e.inputs["width"]
        spin.setLocale(C.QLocale("de_DE"))
        self.tap(spin)
        self.key("4", ",", "3", "Done")
        self.assertEqual(spin.value(), 4.3)
        self.tap(spin)
        self.key("7", ",", "0", "0", "1", "9")
        self.tap(self.pad.hide_button)
        self.assertEqual(spin.value(), 4.3)
        self.tap(spin)
        self.assertEqual(self.pad.buffer, "7,0019")
        self.key("⌫", "Done")
        self.assertEqual(spin.value(), 7.001)
        self.tap(spin)
        self.key("Step +", "Cancel")
        self.assertEqual(spin.value(), 7.001)
        self.tab(0)
        self.tap(self.w.mdiLine)
        self.key("#+=", "More", "æ", "ø", "å", "Done")
        self.assertEqual(self.w.mdiLine.text(), "æøå")

    def test_preference_restore_and_desktop(self):
        self.w.resize(1024, 768)
        self.assertEqual(self.w.width(), 1280)
        self.mode()
        self.tap(self.w.mdiLine)
        self.key("1", "2")
        self.tap(self.m.toggle)
        self.assertEqual(self.w.mdiLine.text(), "12")
        QTest.keyClick(self.w.mdiLine, Qt.Key_Return)
        self.actions.send.assert_called_once_with("12")
        self.actions.reset_mock()
        for choice, enabled in (("Touch", True), ("bad preference", False)):
            with tempfile.TemporaryDirectory() as tmp:
                other = window()
                prefs = C.QSettings(tmp + "/gui", C.QSettings.IniFormat)
                prefs.setValue("input_mode", choice)
                h = NS(w=other, feed_settings=prefs, active_profile_id=None, profiles=[], simulation=True)
                h.conversation = Conversation(h)
                h.conversation.backup = Path(tmp) / "draft"
                mode = TouchMode(h)
                other.show()
                QTest.qWait(30)
                self.assertEqual(mode.enabled, enabled)
                self.assertFalse(mode.pad.isVisible())
                mode.close()
                h.conversation.shutdown()
                other.close()
                other.deleteLater()
        self.assertFalse(self.actions.mock_calls)

    def test_jog_loss_and_disable(self):
        self.mode()
        w = self.w
        b = w.jogXMinus
        for cancel in (
            lambda: self.m.app_state(Qt.ApplicationInactive),
            lambda: self.app.sendEvent(b, C.QEvent(C.QEvent.Leave)),
            lambda: b.setEnabled(False),
        ):
            self.actions.reset_mock()
            QTest.mousePress(b, Qt.LeftButton)
            cancel()
            self.m.app_state(Qt.ApplicationActive)
            b.setEnabled(True)
            self.actions.start.assert_called_once()
            self.actions.stop.assert_called_once()
            QTest.mouseRelease(b, Qt.LeftButton)
            self.actions.stop.assert_called_once()
        self.actions.reset_mock()
        b.setEnabled(False)
        self.tap(b)
        self.handler.mdi.execute.setEnabled(False)
        self.tap(self.handler.mdi.execute)
        self.assertFalse(self.actions.mock_calls)
        b.setEnabled(True)
        QTest.mousePress(b, Qt.LeftButton)
        b.deleteLater()
        QTest.qWait(20)
        self.actions.stop.assert_called_once()

    def test_quantity_and_focus(self):
        self.mode()
        self.tab(4)
        e = self.e
        e.current.update(qty=2, places=[[100, 100, 0, False], [300, 100, 0, True]])
        e.updated()
        self.wait()
        original = json.dumps(e.state)
        self.tap(e.tabs, e.tabs.tabRect(2).center())
        qty = e.inputs["qty"]
        e.scroll.ensureWidgetVisible(qty)
        self.tap(qty)
        self.key("1", "Cancel")
        self.assertEqual(original, json.dumps(e.state))
        e.inputs["x"].setFocus()
        self.assertFalse(self.pad.isVisible())
        self.tap(e.inputs["x"])
        self.key("All", "5")
        e.inputs["y"].setFocus()
        self.assertFalse(self.pad.isVisible())
        self.assertFalse(self.actions.mock_calls)

    def test_secondary_dialogs(self):
        from cut_forms import single_dialog

        self.mode()
        errors = []

        def check():
            d = self.app.activeModalWidget()
            try:
                self.assertIsInstance(d, W.QDialog)
                self.assertTrue(self.m.rail.isVisible())
                field = d.findChild(W.QAbstractSpinBox)
                if field:
                    self.tap(field)
                    self.key("4", "2", "Done")
                    self.assertEqual(field.value(), 42)
                    self.assertTrue(d.isVisible())
                    self.assertFalse(self.pad.isVisible())
                    cancel = W.QDialogButtonBox.Cancel
                else:
                    cancel = W.QDialogButtonBox.No
                self.tap(d.findChild(W.QDialogButtonBox).button(cancel))
                self.assertFalse(d.isVisible())
            except Exception as exc:
                errors.append(exc)
                if d:
                    d.reject()

        C.QTimer.singleShot(100, check)
        self.assertIsNone(single_dialog(self.handler, (0, 0)))
        C.QTimer.singleShot(100, check)
        self.assertFalse(W.QInputDialog.getInt(self.w, "FRAME", "Feed", 100, 1, 6000)[1])
        C.QTimer.singleShot(100, check)
        self.assertEqual(W.QMessageBox.question(self.w, "New", "Clear sheet?"), W.QMessageBox.No)
        if errors:
            raise errors[0]
        self.assertFalse(self.actions.mock_calls)

    def test_gallery_and_polar(self):
        self.mode()
        self.tab(4)
        self.wait()
        e = self.e
        self.tap(self.button("Gallery"))
        self.tap(e.gallery.query)
        self.key("0", "8", "Done")
        cards = e.gallery.cards
        self.tap(cards.viewport(), cards.visualItemRect(cards.item(0)).center())
        self.tap(self.button("Replace feature"))
        self.wait()
        self.assertIn("@od", e.inputs)
        self.tap(self.button("Polar"))
        self.wait()
        panel = e.pattern_panel
        self.assertTrue(panel.active)
        self.tap(panel.controls["radius"])
        self.key("2", "2", "0", "Done")
        self.wait()
        self.assertEqual(panel.p["radius"], 220)
        self.tap(e.fit_job)
        self.assertTrue(panel.poses)
        key, z, _ = panel.poses[-1]
        pos = e.plot.camera().screen(panel.world(z))
        point = C.QPoint(round(pos.real), round(pos.imag))
        self.assertTrue(e.plot.rect().contains(point))
        self.tap(e.plot, point)
        self.wait()
        self.assertIn(key, panel.skipped)
        self.tap(self.button("CANCEL"))
        self.wait()
        self.tap(e.fit_sheet)
        self.tap(self.button(" + "))
        before = (e.plot.mode, e.plot.mag, e.plot.pan, json.dumps(e.state))
        self.tap(self.m.toggle)
        self.mode()
        self.assertEqual(before, (e.plot.mode, e.plot.mag, e.plot.pan, json.dumps(e.state)))
        self.assertFalse(self.actions.mock_calls)

    def test_dynamic_editors(self):
        self.mode()
        self.w.fileNameLabel.setToolTip("Job with <test> and & in its name.ngc")
        self.tap(self.w.fileNameLabel)
        popup = self.app.activeModalWidget()
        self.assertEqual(popup.text(), self.w.fileNameLabel.toolTip())
        self.tap(popup.button(W.QMessageBox.Close))
        d = W.QDialog(self.w)
        row = W.QFormLayout(d)
        field = W.QLineEdit()
        field.setInputMask("999")
        field.setMaxLength(3)
        row.addRow("Number", field)
        for state in ("disabled", "readOnly", "hidden"):
            box = W.QLineEdit()
            box.setDisabled(state == "disabled")
            box.setReadOnly(state == "readOnly")
            row.addRow(state, box)
            if state == "hidden":
                box.hide()
        text = W.QTextEdit()
        row.addRow("Notes", text)
        d.open()
        QTest.qWait(50)
        self.tap(field)
        self.key("All", "1")
        self.assertFalse(self.pad.keys["Done"].isEnabled())
        self.key("2", "3", "4")
        self.assertEqual(field.text(), "123")
        self.key("Next")
        self.assertIs(self.pad.target, text)
        self.key("1", "↵", "2", "Prev")
        self.assertIs(self.pad.target, field)
        self.assertEqual(text.toPlainText(), "1\n2")
        self.tap(self.m.rail.layout().itemAt(0).widget())
        self.actions.click.assert_called_once()
        d.reject()

    def test_selectors_and_tree(self):
        self.mode()
        self.tab(3)
        switch = self.w.simError
        self.assertFalse(switch.isChecked())
        self.tap(switch)
        self.assertTrue(switch.isChecked())
        self.tap(switch)
        self.tab(4)
        self.wait()
        self.tap(self.button("COPY"))
        self.wait()
        self.tap(self.m.multi)
        parts = self.e.parts
        for i in range(2):
            if not parts.item(i).isSelected():
                self.tap(parts.viewport(), parts.visualItemRect(parts.item(i)).center())
        self.assertEqual(len(parts.selectedItems()), 2)
        self.tap(self.m.toggle)
        self.assertEqual(len(parts.selectedItems()), 2)
        self.mode()
        d = W.QDialog(self.w)
        layout = W.QVBoxLayout(d)
        tree = W.QTreeWidget()
        tree.header().hide()
        folder = W.QTreeWidgetItem(tree, ["Folder"])
        W.QTreeWidgetItem(folder, ["File"])
        layout.addWidget(tree)
        radio = W.QRadioButton("Option")
        layout.addWidget(radio)
        d.open()
        QTest.qWait(40)
        row = tree.visualItemRect(folder)
        self.tap(tree.viewport(), C.QPoint(row.x() - tree.indentation() // 2, row.center().y()))
        self.assertTrue(folder.isExpanded())
        self.tap(radio, C.QPoint(12, radio.height() // 2))
        self.assertTrue(radio.isChecked())
        self.assertFalse(self.pad.isVisible())
        d.reject()
        self.assertFalse(self.actions.mock_calls)
