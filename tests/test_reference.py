"""Exercise the offline Qt reader without loading LinuxCNC or the screen handler."""
import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "qtvcp/screens/mesav2"))
try:
    from PyQt5 import QtCore, QtGui, QtWidgets
    from mesa_reference import Reference, SECTIONS
except ImportError:
    QtWidgets = None


@unittest.skipUnless(QtWidgets, "requires the system PyQt5")
class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_offline_navigation_and_manual_targets(self):
        widgets = SimpleNamespace(leftPages=QtWidgets.QStackedWidget(),
                                  rightPages=QtWidgets.QStackedWidget(),
                                  mainTabs=QtWidgets.QTabBar())
        reader = Reference(widgets, ROOT)
        self.assertTrue(reader.reader.isReadOnly() and reader.source.isReadOnly())
        self.assertFalse(reader.reader.openLinks())
        for index, (_, page) in enumerate(SECTIONS):
            reader.menu.setCurrentRow(index)
            markdown = (ROOT / "docs" / page).read_text()
            self.assertTrue(reader.reader.toPlainText().startswith(markdown.splitlines()[0][2:]), page)
            links = re.findall(r'\]\(([^)]+)\)', markdown)
            self.assertEqual(len(links), reader.reader.toHtml().count("href="), page)
            for link in links:
                if link.startswith("https://"):
                    continue
                url = QtCore.QUrl(link)
                if link in reader.files:
                    path = reader.files[link]
                    # Optional manufacturer files are external to a checkout.
                    if not path.is_file():
                        with patch.object(QtWidgets.QMessageBox, "information") as unavailable:
                            reader.open_link(url)
                            unavailable.assert_called_once()
                    elif path.suffix == ".pdf":
                        with path.open("rb") as pdf:
                            self.assertEqual(pdf.read(4), b"%PDF")
                        with patch.object(QtGui.QDesktopServices, "openUrl", return_value=True) as op:
                            reader.open_link(url)
                            op.assert_called_once_with(QtCore.QUrl.fromLocalFile(str(path)))
                    else:
                        reader.open_link(url)
                        self.assertEqual(path.read_text().strip(), reader.reader.toPlainText().strip())
                elif link.startswith(("../nc_files/", "../postprocessors/")):
                    reader.open_link(url)
                    self.assertEqual((ROOT / "docs" / link).read_text(), reader.source.toPlainText())
                else:
                    self.assertIn(link, reader.pages)
                    reader.open_link(url)
                    self.assertEqual(reader.menu.currentRow(), reader.pages.index(link))
        with patch.object(QtWidgets.QMessageBox, "information"), \
             patch.object(QtGui.QDesktopServices, "openUrl") as op:
            reader.open_link(QtCore.QUrl("file:///tmp/unknown.ngc"))
            op.assert_not_called()


class ContractTests(unittest.TestCase):
    def test_every_hal_endpoint_documented(self):
        directory = (ROOT / "docs/hal-signals.md").read_text()
        entries = dict(re.findall(r"^\*\*(\S+)\*\* · (?:float|bit|s32).*\n(.+)", directory, re.M))
        nets = set()
        for path in (ROOT / "hal").glob("*.hal"):
            for line in path.read_text().splitlines():
                if line.startswith("net "):
                    _, net, *pins = line.replace("[MESA](BOARD)", "7i97").split()
                    nets.add(net)
                    for pin in set(pins) - {"=>", "<=", "<=>"}:
                        self.assertIn(pin, entries[net], (path, net))
        self.assertEqual(nets, set(entries))

    def test_safety_loop_and_separate_state(self):
        self.assertIn("estop-loop", (ROOT / "hal/sim_motion.hal").read_text())
        self.assertNotIn("estop-loop", (ROOT / "hal/motion.hal").read_text())
        self.assertIn("setp iocontrol.0.emc-enable-in false", (ROOT / "hal/hardware.hal").read_text())
        for key in ("PARAMETER_FILE", "TOOL_TABLE", "MDI_HISTORY_FILE", "LOG_FILE"):
            values = [re.search(rf"^{key} = (.+)$", (ROOT / name).read_text(), re.M)[1]
                      for name in ("simulation.ini", "machine.ini")]
            self.assertNotEqual(*values)

    def test_touch_off_and_native_feedback(self):
        ui = (ROOT / "qtvcp/screens/mesav2/mesav2.ui").read_text()
        for axis in ("X", "Y", "XY"):
            self.assertIn(f'name="zero{axis}"', ui)
            self.assertIn(f'<string>ZERO {axis}</string>', ui)
        self.assertEqual(2, ui.count('name="Qreference_type" stdset="0"><number>1</number>'))
        self.assertIn('class="QPushButton" name="feedOverrideCaption"', ui)
