"""Exercise the real feed field and preference file without a controller."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5 import QtWidgets, uic

SCREEN = Path(__file__).resolve().parents[1] / "qtvcp/screens/mesav2"
sys.path.insert(0, str(SCREEN))
with patch.dict(sys.modules, {"qtvcp.core": Mock()}):
    import mesav2_handler as screen


class NominalFeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        field = ET.parse(SCREEN / "mesav2.ui").find(".//widget[@name='nominalProgramFeed']")
        cls.ui = b'<ui version="4.0"><class>Feed</class>' + ET.tostring(field) + b'</ui>'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(screen, "PROJECT_ROOT", Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)

    def handler(self, simulation=True):
        h = screen.HandlerClass.__new__(screen.HandlerClass)
        h.simulation = simulation
        h.w = Mock(nominalProgramFeed=uic.loadUi(io.BytesIO(self.ui)))
        h.w.gcodeEditor.text.return_value = ""
        h.loaded_program, h.generated, h.profiles = "", {}, []
        h.program_wcs = set()
        h.active_profile_id = None
        h.history = Mock()
        h._materials_idle = lambda: True
        h._set_header = Mock()
        h._pin = lambda name: 0
        h.pins = {"reference-velocity": Mock()}
        h._configure_nominal_feed()
        return h

    def test_new_file_reload_and_restart(self):
        h = self.handler()
        field = h.w.nominalProgramFeed
        h._file_loaded(None, "first.ngc")
        self.assertEqual(field.value(), 3000)
        h.pins["reference-velocity"].set.assert_called_with(50)
        field.setValue(2450.5)
        h.active_profile_id = "test"
        h._file_loaded(None, "second.ngc")
        self.assertIsNone(h.active_profile_id)
        screen.ACTION.SET_FEED_RATE.assert_called_with(100)
        h._file_loaded(None, "second.ngc")
        self.assertEqual(field.value(), 2450.5)
        self.assertEqual(self.handler().w.nominalProgramFeed.value(), 2450.5)
        self.assertEqual(self.handler(False).w.nominalProgramFeed.value(), 3000)

    def test_job_feed_and_zero_do_not_replace_preference(self):
        h = self.handler()
        field = h.w.nominalProgramFeed
        field.setValue(2200)
        h.generated["preview.ngc"] = (Mock(feed=1500), None, "signature")
        h._file_loaded(None, "preview.ngc")
        self.assertEqual(field.value(), 1500)
        h.pins["reference-velocity"].set.assert_called_with(25)
        h._file_loaded(None, "external.ngc")
        self.assertEqual(field.value(), 2200)
        field.setValue(0)
        self.assertEqual(field.text(), "SET FEED")
        self.assertEqual(self.handler().w.nominalProgramFeed.value(), 2200)

    def test_invalid_saved_value_uses_default(self):
        for invalid in ("broken", "nan", "-1", "100001"):
            (screen.PROJECT_ROOT / "simulation.prefs").write_text(
                f"[General]\nnominal_feed_mm_min={invalid}\n")
            self.assertEqual(self.handler().w.nominalProgramFeed.value(), 3000)
