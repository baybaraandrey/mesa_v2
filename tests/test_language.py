"""Offline checks on the actual screen layout with mocked controller interfaces."""
import json
import os
import sys
from contextlib import chdir
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

import test_touch as touch
from test_touch import C, W, QTest, Qt, ROOT, SCREEN
import linuxcnc
with patch.dict(sys.modules, {"qtvcp.core": Mock()}):
    import mesav2_handler as gui
import event_history
import language
import catalog


class Screen(unittest.TestCase):
    sequence = touch.Touch.sequence
    tap = touch.Touch.tap
    wait = touch.Touch.wait

    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])
        cls.device = touch.virtual_device()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.prefs = C.QSettings(str(self.folder / "prefs"), C.QSettings.IniFormat)
        self.actions = Mock()
        self.stat = NS(g5x_index=1, g5x_offset=(0, 0), g92_offset=(0, 0),
                       rotation_xy=0, tool_offset=(0, 0), gcodes=(400,), paused=False)
        info = NS(INI=linuxcnc.ini(str(ROOT / "simulation.ini")),
                  MDI_HISTORY_PATH=str(self.folder / "history"))
        p = patch.multiple(gui, STATUS=NS(stat=self.stat), ACTION=self.actions, INFO=info,
                           History=lambda h, _, s: event_history.History(h, self.folder, s))
        p.start()
        self.addCleanup(p.stop)

    def start(self, simulation=True):
        h = self.h = gui.HandlerClass.__new__(gui.HandlerClass)
        w = self.w = h.w = touch.window()
        self.addCleanup(w.close)
        w.resize(1280, 720)
        w.setStyleSheet((SCREEN / "mesav2.qss").read_text().replace("qproperty-background_color: #000000;", ""))
        w.graphics.load_preview = Mock()
        w.graphics.set_alpha_mode = Mock()
        h.simulation = simulation
        h.loaded_program = "Rectangle.ngc"
        h.profiles = []
        h.active_profile_id = h.touch = None
        h.events = gui._ScreenEvents(h)
        h.pins = {"sim-startup-delay": Mock(), "sim-retract-delay": Mock()}
        h._pin = lambda k: False
        h.paths = NS(IMAGEDIR="/usr/share/qtvcp/images")
        h.feed_settings = C.QSettings(self.prefs.fileName(), C.QSettings.IniFormat)
        h._configure_screen()
        self.e = h.conversation
        self.e.backup = self.folder / "draft"
        self.addCleanup(self.e.shutdown)
        self.addCleanup(h.history.close)
        self.actions.reset_mock()
        h.touch_ui = self.m = gui.TouchMode(h)
        self.addCleanup(self.m.close)
        self.lang = self.m.language
        self.combo = self.lang.combo
        self.assertEqual(self.actions.mock_calls, [])
        self.actions.reset_mock()
        self.assertFalse(self.combo.isEditable())
        self.assertEqual([self.combo.itemText(i) for i in range(2)], ["English", "Norsk (bokmål)"])
        return w.mainTabs.tabText(0)

    def show(self):
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(40)
        self.wait()


class Languages(Screen):
    def test_restore_and_fallback(self):
        self.addCleanup(C.QLocale.setDefault, C.QLocale())
        C.QLocale.setDefault(C.QLocale("nb_NO"))
        with chdir(self.folder):
            self.assertEqual(self.start(), "MAIN")
        self.prefs.setValue("nominal_feed_mm_min", 3100)
        self.combo.setCurrentIndex(1)
        self.assertEqual(self.prefs.value("language"), "nb_NO")
        self.assertEqual(self.start(), "HOVED")
        self.combo.setCurrentIndex(0)
        self.assertEqual(self.start(), "MAIN")
        self.assertEqual(self.prefs.value("language"), "en")
        self.prefs.setValue("language", "unknown")
        self.assertEqual(self.start(), "MAIN")
        with patch.object(self.lang.settings, "isWritable", return_value=False):
            self.combo.setCurrentIndex(1)
        self.assertEqual(self.prefs.value("language"), "unknown")
        self.assertEqual(self.prefs.value("nominal_feed_mm_min"), 3100)
        self.assertEqual(self.lang.translate("Untranslated"), "Untranslated")
        self.prefs.setValue("language", "nb_NO")
        with patch.object(language, "ROOT", self.folder):
            self.assertEqual(self.start(), "MAIN")
            self.assertFalse(self.combo.isEnabled())

    def test_in_place(self):
        self.start()
        w, e = self.w, self.e
        w.mainTabs.setCurrentIndex(self.h.conversation_index)
        self.show()
        e.inputs["width"].setValue(93.125)
        w.mdiLine.setText("G1 X5.75 (Rectangle)")
        self.h._set_header(w.fileNameLabel, "Rectangle.ngc")
        self.wait()
        state = json.dumps(e.state)

        def snapshot():
            return (e.result.job("G54").program(), json.dumps(e.state), e.version, e.shape.currentIndex(),
                    e.plot.mode, e.plot.mag, e.plot.pan, e.parts.currentRow(), w.mainTabs.currentIndex(),
                    self.h.loaded_program, w.fileNameLabel.toolTip(), w.mdiLine.text(), w.jogRate.value())

        before = snapshot()
        self.assertIn("93.125", state)
        self.assertTrue(e.result.valid)
        self.actions.reset_mock()
        for mode in (False, True):
            if self.m.enabled != mode:
                self.m.toggle.click()
            self.wait()
            for i in (1, 0, 1, 0):
                self.combo.setCurrentIndex(i)
                QTest.qWait(30)
                self.assertEqual(self.m.enabled, mode)
                self.assertEqual(e.shape.currentText(), ("Rectangle", "Rektangel")[i])
                self.assertEqual(snapshot(), before)
                self.assertEqual(w.size(), C.QSize(1280, 720))
                for b in (self.m.toggle, w.btn_abort, w.btn_estop, w.faultMessage):
                    self.assertTrue(b.isVisible() and w.rect().contains(b.mapTo(w, b.rect().bottomRight())))
                shots = os.getenv("MESA_LANGUAGE_SHOTS")
                if shots and not mode:
                    Path(shots).mkdir(exist_ok=True, parents=True)
                    w.grab().save(str(Path(shots) / (self.combo.currentData() + ".png")))
        self.assertEqual(self.actions.mock_calls, [])

    def test_late_widgets(self):
        self.start()
        self.show()
        self.w.mainTabs.setCurrentIndex(self.m.settings_tab)
        self.combo.setFocus()
        QTest.keyClick(self.combo, Qt.Key_Down)
        self.assertTrue(self.lang.norwegian)
        self.assertEqual(self.lang.translate("1: Error • Left"), "1: Error • Left")
        self.assertEqual(self.lang.translate("Next contour 7"), "Neste kontur 7")
        self.assertEqual(self.lang.translate("A Width mm"), "A Bredde mm")
        self.assertEqual(self.lang.translate("01  Rectangle"), "01  Rektangel")
        self.assertEqual(self.lang.translate("Material selected Left"), "Valgt materiale Left")
        self.h._set_jog_increment(0)
        self.actions.SET_JOG_INCR.assert_called_once_with(0.0, "CONTINUOUS")
        dialog = gui.MaterialDialog({"name": "Left"}, self.w)
        dialog.show()
        QTest.qWait(10)
        self.assertEqual(dialog.windowTitle(), "Mesa V2 materialprofil")
        self.assertEqual(dialog.controls["name"].text(), "Left")
        dialog.close()
        self.m.toggle.click()
        self.w.mainTabs.setCurrentIndex(0)
        self.tap(self.w.mdiLine)
        self.assertEqual(self.m.pad.keys["Done"].text(), "Ferdig")
        self.tap(self.m.pad.hide_button)
        self.w.mainTabs.setCurrentIndex(self.m.settings_tab)
        self.tap(self.combo)
        view = self.combo.view()
        self.tap(view.viewport(), view.visualRect(view.model().index(0, 0)).center())
        self.assertEqual(self.combo.currentData(), "en")


    def test_control_positions(self):
        self.start()
        self.show()
        w = self.w
        for touch_mode in (False, True):
            if touch_mode:
                self.m.toggle.click()
            for tab in range(w.mainTabs.count()):
                w.mainTabs.setCurrentIndex(tab)
                QTest.qWait(30)
                controls = [b for b in w.findChildren((W.QAbstractButton, W.QAbstractSlider,
                                                       W.QDoubleSpinBox, W.QComboBox))
                            if b.isVisible() and b.objectName() and not b.objectName().startswith("qt_")]
                rects = {b: b.geometry() for b in controls}
                for index in (1, 0):
                    self.combo.setCurrentIndex(index)
                    QTest.qWait(30)
                    self.assertEqual(w.size(), C.QSize(1280, 720))
                    for b in controls:
                        self.assertEqual(rects[b], b.geometry(), b.objectName())
                        self.assertTrue(b.isVisible(), b.objectName())
                        if isinstance(b, W.QPushButton):
                            for line in b.text().splitlines():
                                self.assertLessEqual(b.fontMetrics().horizontalAdvance(line), b.width(), line)
                    self.assertTrue(w.mainTabs.rect().contains(w.mainTabs.tabRect(w.mainTabs.count() - 1)))
        self.assertEqual(self.actions.mock_calls, [])

    def test_gallery_help_and_messages(self):
        self.start()
        self.show()
        h, e, w = self.h, self.e, self.w
        h._message("No whole contours remaining.")
        raw = "2: Error • Material selected Left"
        h._message(raw)
        h.mdi.entries.append("G0 X2 (Left)")
        h.mdi.list.addItem(h.mdi.entries[-1])
        w.mainTabs.setCurrentIndex(h.conversation_index)
        self.combo.setCurrentIndex(1)
        self.assertEqual(w.errorLog.toPlainText(), "Ingen hele konturer igjen.\n" + raw)
        self.assertEqual(h.mdi.list.item(0).text(), "G0 X2 (Left)")
        self.assertEqual(self.lang.translate("Part 2 • Empty profile"), "Del 2 • Tom profil")
        self.assertEqual(self.lang.translate("Copy 4 • locked"), "Kopi 4 • låst")
        self.assertEqual(self.lang.translate("Preset 80% → 80%   |   A  Left"),
                         "Forvalg 80% → 80%   |   A  Left")
        e.gallery.open()
        e.gallery.query.setText("rektangel")
        self.assertGreater(e.gallery.cards.count(), 0)
        item = e.gallery.cards.currentItem()
        original = item.data(language.ROLE)
        self.assertIn(original, catalog.LIBRARY)
        self.combo.setCurrentIndex(0)
        self.assertEqual(e.gallery.query.text(), "rektangel")
        self.assertIs(item, e.gallery.cards.currentItem())
        self.assertEqual(item.text(), original)
        self.combo.setCurrentIndex(1)
        e.gallery.apply("edit")
        self.wait()
        self.assertEqual(e.v["shape"], original)
        self.assertEqual(e.shape.currentText(), self.lang.translate(original))
        for name, template in catalog.LIBRARY.items():
            self.assertTrue(self.lang.translate(name).startswith(template.code))
            self.assertIn(template.hint, self.lang.words)
        ref = h.reference
        self.assertEqual(set(ref.pages), set(self.lang.help))
        ref.open_page("hal-signals.md")
        self.assertIn("phc-cycle-start", ref.reader.toPlainText())
        ref.lookup("M65 P0")
        self.assertIn("Kun avlesning", ref.reader.toPlainText())
        ref.open_page("quick-start.md")
        self.assertIn("Hurtigstart", ref.reader.toPlainText())
        ref.search.setText("G54")
        self.combo.setCurrentIndex(0)
        self.assertIn("Quick Start", ref.reader.toPlainText())
        self.assertEqual(ref.search.text(), "G54")
        self.assertEqual(self.actions.mock_calls, [])


    def test_touch_draft_and_material(self):
        self.start()
        self.show()
        h, w = self.h, self.w
        h.profiles = [dict(id="A", name="Left", material="Circle", notes="Right • Error")]
        h._populate_profiles()
        w.materialsTable.selectRow(0)
        h._show_selected_profile()
        self.m.toggle.click()
        before = w.feedOverride.value()
        self.tap(w.feedOverrideValue)
        self.tap(self.m.pad.keys["7"])
        draft = self.m.pad.buffer
        self.assertIs(self.m.pad.target, w.feedOverride)
        self.w.mainTabs.setCurrentIndex(self.m.settings_tab)
        self.tap(self.combo)
        view = self.combo.view()
        self.tap(view.viewport(), view.visualRect(view.model().index(1, 0)).center())
        self.assertTrue(self.lang.norwegian)
        # Navigation folds the keyboard as before. The pending value survives.
        self.assertIsNone(self.m.pad.target)
        self.assertEqual(w.feedOverride.property("touchDraft")[1], draft)
        self.assertEqual(w.feedOverride.value(), before)
        self.assertEqual(w.materialsTable.currentRow(), 0)
        self.assertIn("Navn: Left", w.materialDetails.toPlainText())
        self.assertIn("Right • Error", w.materialDetails.toPlainText())
        self.assertEqual(self.actions.mock_calls, [])

    def test_resource_validation_and_failed_sync(self):
        bad = self.folder / "partial.json"
        bad.write_text('{"Name": "  ", "Test {}": "Uten", "Text": "{unknown}", "Start": "Start"}')
        self.assertEqual(language.catalog(bad), {"Start": "Start"})
        bad.write_text("{")
        self.assertEqual(language.catalog(bad), {})
        self.start()
        self.prefs.setValue("input_mode", "Desktop")
        with patch.object(self.lang.settings, "setValue", side_effect=OSError("read-only")):
            self.combo.setCurrentIndex(1)
        self.assertEqual(self.prefs.value("input_mode"), "Desktop")
        self.assertIn("denne økten", self.combo.toolTip())
        self.assertEqual(self.lang.translate("OUT OF BOUNDS — X max by 3 mm"),
                         "UTENFOR GRENSENE — X max overskredet med 3 mm")

