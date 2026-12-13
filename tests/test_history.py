import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qtvcp/screens/mesav2"))
from event_history import Journal


class Persistence(unittest.TestCase):
    def test_rotation_and_separate_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = Journal(root, True, 240)
            for i in range(600):
                log.append("test event " + str(i))
            log.finish()
            self.assertFalse(log.failed)
            self.assertEqual(len(log.lines), 500)
            self.assertEqual(len(list((root / "logs").glob("simulation.log*"))), 4)
            for sim in (True, False):
                journal = Journal(root, sim)
                self.assertEqual("test event 599" in journal.lines, sim)
                journal.finish()
