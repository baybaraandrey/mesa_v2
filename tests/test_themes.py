"""Check the screen through Qt's event loop without connecting to LinuxCNC."""
from contextlib import chdir
import json
from unittest.mock import patch

import test_language as fixture
from test_touch import C, G, W, QTest, Qt
from mesa_themes import ORIGINAL, THEMES


class Settings(fixture.Screen):
    def select(self, key):
        box = self.m.theme
        box.setCurrentIndex(box.findData(key))
        QTest.qWait(15)
        self.assertEqual(box.currentData(), key)
        self.assertIs(self.w.mesa_palette, THEMES[key])

    def test_upgrade_and_storage(self):
        self.start()
        self.assertEqual(self.combo.currentData(), "en")
        self.assertEqual(self.m.theme.currentData(), ORIGINAL)
        self.assertFalse(self.prefs.contains("theme"))
        self.prefs.setValue("language", "nb_NO")
        self.prefs.setValue("nominal_feed_mm_min", 3150)
        self.start()
        self.assertEqual(self.combo.currentData(), "nb_NO")
        self.assertEqual(self.m.theme.currentData(), ORIGINAL)
        self.select("midnight_cyan")
        self.assertEqual(self.prefs.value("theme"), "midnight_cyan")
        self.assertEqual(self.prefs.value("language"), "nb_NO")
        with chdir(self.folder):
            self.start()
            self.assertIs(self.w.mesa_palette, THEMES["midnight_cyan"])
            self.assertIn("#00D4E8", self.w.styleSheet())
            self.assertEqual(self.w.mainTabs.tabText(self.m.settings_tab), "Innstillinger")
        self.prefs.setValue("theme", "invalid")
        self.start()
        self.assertEqual((self.m.theme.currentData(), self.combo.currentData()), (ORIGINAL, "nb_NO"))
        self.prefs.setValue("theme", "classic_green")
        self.prefs.setValue("language", "invalid")
        self.start()
        self.assertEqual((self.m.theme.currentData(), self.combo.currentData()), ("classic_green", "en"))
        self.show()
        self.w.mainTabs.setCurrentIndex(self.m.settings_tab)
        with patch.object(self.m.settings, "setValue", side_effect=OSError("read-only")):
            self.select("industrial_light")
        self.assertIn("session only", self.w.errorLog.toPlainText())
        self.assertEqual(self.prefs.value("theme"), "classic_green")
        self.assertEqual(self.prefs.value("nominal_feed_mm_min"), 3150)
        self.assertEqual(self.actions.mock_calls, [])

    def test_page_order_and_controls(self):
        for sim in (True, False):
            self.start(sim)
            self.show()
            w, ui = self.w, self.m
            self.assertEqual(ui.settings_tab, self.h.reference.tab + 1)
            self.assertEqual(ui.settings_tab, w.mainTabs.count() - 1)
            self.assertEqual(ui.settings_tab, 7 if sim else 6)
            self.assertEqual(w.mainTabs.tabText(ui.settings_tab), "Settings")
            for name, box in (("languageSelector", self.combo), ("themeSelector", ui.theme)):
                self.assertEqual(w.findChildren(W.QComboBox, name), [box])
                self.assertFalse(box.isEditable())
                self.assertFalse(box.isVisible())
            for i in range(w.mainTabs.count()):
                w.mainTabs.setCurrentIndex(i)
                self.assertEqual(w.leftPages.currentIndex(), 0 if i == ui.settings_tab else i)
                self.assertEqual(w.rightPages.currentIndex(), i)
            self.assertEqual(ui.theme.count(), 7)
            self.assertEqual(len(THEMES), 7)
            self.assertEqual([ui.theme.itemData(i) for i in range(7)], list(THEMES))
            self.assertEqual([ui.theme.itemText(i) for i in range(7)], [
                "Original Yellow", "Industrial Yellow", "Graphite Blue", "Industrial Light",
                "Titanium Orange", "Midnight Cyan", "Classic Green"])
            ui.theme.setFocus()
            QTest.keyClick(ui.theme, Qt.Key_Down)
            self.assertEqual(ui.theme.currentData(), "industrial_yellow")
            QTest.qWait(50)
            QTest.mouseClick(ui.theme, Qt.LeftButton)
            view = ui.theme.view()
            QTest.qWait(200)
            self.assertTrue(view.isVisible())
            point = view.visualRect(view.model().index(0, 0)).center()
            QTest.mouseMove(view.viewport(), view.rect().center())
            QTest.mouseMove(view.viewport(), point)
            QTest.qWait(15)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=point)
            self.assertEqual(ui.theme.currentData(), ORIGINAL)
            ui.toggle.click()
            self.tap(ui.theme)
            self.tap(view.viewport(), view.visualRect(view.model().index(2, 0)).center())
            self.assertEqual(ui.theme.currentData(), "graphite_blue")
            self.assertEqual(self.actions.mock_calls, [])
            self.select(ORIGINAL)
            ui.toggle.click()
            w.close()

    def test_all_palettes(self):
        self.start()
        self.show()
        w, ui, editor = self.w, self.m, self.e
        w.mainTabs.setCurrentIndex(self.h.conversation_index)
        editor.inputs["width"].setValue(91.125)
        editor.plot.zoom(1.25)
        editor.plot.pan = 10 + 20j
        self.wait()
        w.mdiLine.setText("G1 X123.5")
        self.h.mdi.entries.append("G54")
        self.h._set_property(w.btn_estop, "estopped", True)
        self.h._set_property(w.faultMessage, "fault", True)
        self.h._set_property(w.ind_cut_permitted, "active", True)
        self.h._set_property(w.torch, "live", True)
        w.btn_run.setEnabled(False)

        def state():
            return (json.dumps(editor.state), editor.result.job("G54").program(), editor.version,
                    editor.plot.mag, editor.plot.pan, editor.parts.currentRow(), self.h.loaded_program,
                    w.mdiLine.text(), list(self.h.mdi.entries), w.feedOverride.value(), w.rapidOverride.value())

        before = state()
        for width in (1280, 1920):
            w.resize(width, width * 9 // 16)
            for touch in (False, True):
                if ui.enabled != touch:
                    ui.toggle.click()
                w.mainTabs.setCurrentIndex(ui.settings_tab)
                QTest.qWait(30)
                controls = (w.btn_run, w.btn_estop, w.btn_machine, w.btn_abort, w.faultMessage,
                            ui.toggle, self.combo, ui.theme, w.torch)
                rects = [b.geometry() for b in controls]
                css = w.styleSheet()
                for nb in (1, 0):
                    self.combo.setCurrentIndex(nb)
                    for key in (*THEMES, "industrial_light", "classic_green", ORIGINAL):
                        self.select(key)
                        self.assertEqual(w.mainTabs.currentIndex(), ui.settings_tab)
                        self.assertEqual(self.combo.currentIndex(), nb)
                        self.assertEqual(ui.enabled, touch)
                        self.assertEqual(ui.theme.currentText(), THEMES[key].name)
                        self.assertEqual(w.size(), C.QSize(width, width * 9 // 16))
                        self.assertEqual(rects, [b.geometry() for b in controls])
                        self.assertTrue(all(b.isVisible() for b in controls))
                        for tab in range(w.mainTabs.count()):
                            bar = w.mainTabs
                            self.assertLessEqual(bar.fontMetrics().horizontalAdvance(bar.tabText(tab)),
                                                 bar.tabRect(tab).width())
                        for control, color in ((w.btn_estop, "#ff0000"), (w.faultMessage, "#ff0000"),
                                               (w.torch, "#ff6500"), (w.ind_cut_permitted, "#ffee06")):
                            self.assertEqual(control.palette().color(G.QPalette.Window).name(), color)
                        self.assertEqual(state(), before)
                    self.assertEqual(w.styleSheet(), css)
        self.assertEqual(self.actions.mock_calls, [])

    def test_dialog_and_restored_drawing(self):
        self.start()
        self.show()
        w, e = self.w, self.e
        w.mainTabs.setCurrentIndex(self.h.reference.tab)
        self.wait()
        reader = self.h.reference.reader
        original = reader.grab().toImage()
        for key in ("industrial_light", "classic_green", ORIGINAL):
            self.select(key)
            self.assertEqual(reader.grab().toImage() == original, key == ORIGINAL)
        w.mainTabs.setCurrentIndex(self.h.conversation_index)
        self.wait()
        original = e.plot.grab().toImage()
        for key in ("industrial_light", "classic_green", ORIGINAL):
            self.select(key)
            shown = e.plot.grab().toImage()
            self.assertEqual(shown == original, key == ORIGINAL)
            dialog = fixture.gui.MaterialDialog({"name": "Original Yellow"}, w)
            dialog.show()
            QTest.qWait(15)
            name = dialog.controls["name"]
            self.assertEqual(name.text(), "Original Yellow")
            self.assertEqual(name.palette().color(G.QPalette.Text).name(), THEMES[key].text.lower())
            dialog.close()
        self.assertEqual(self.actions.mock_calls, [])

