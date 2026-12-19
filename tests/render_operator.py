"""Capture the real screen in a disposable simulation without commanding LinuxCNC."""

import os
from pathlib import Path
import sys
import tempfile

from run_simulation import copy_simulation
from run_geometry_regression import run_size
import run_geometry_regression

if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    run_geometry_regression.OUT = output
    touch = "touch" in sys.argv[2:]
    sizes = ("1280x720", "1366x768", "1920x1080")
    if touch:
        sizes = sys.argv[3:] or (*sizes, "1536x864@1.25")
    for spec in sizes:
        size, _, scale = spec.partition("@")
        if touch:
            os.environ["QT_SCALE_FACTOR"] = scale or "1"
            run_geometry_regression.OUT = output / spec
            run_geometry_regression.OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="mesav2-display-") as d:
            work = Path(d)
            copy_simulation(work)
            (work / "simulation.mdi_history").write_text("G21\nG90\nG54\nG17\nG40\nG94\nG61\nG49\nG80\n")
            # Extend the existing geometry harness only in this temporary copy.
            script = work / "qtvcp/screens/mesav2/mesav2_handler.py"
            name = "capture_grid.py" if "grid" in sys.argv[2:] else "capture_operator.py"
            if touch or "fabrication" in sys.argv[2:]:
                name = "capture_touch.py" if touch else "capture_fabrication.py"
                fixtures = Path(__file__).with_name("fabrication_examples.py")
                script.with_name(fixtures.name).write_text(fixtures.read_text())
            hook = Path(__file__).with_name(name).read_text()
            script.write_text(
                script.read_text().replace(
                    "        self._geometry_baseline =",
                    "        capture(self)\n        self._geometry_baseline =",
                )
                + "\n"
                + hook
            )
            os.environ["CAPTURE_DIR"] = str(run_geometry_regression.OUT)
            run_size(size, work)
