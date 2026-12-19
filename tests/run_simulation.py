#!/usr/bin/python3
"""Run QtVCP acceptance checks in an isolated simulation copy on a test X server."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def copy_simulation(work):
    for folder in ("qtvcp", "hal", "docs", "materials", "nc_files", "postprocessors"):
        shutil.copytree(ROOT / folder, work / folder)
    for name in ("simulation.ini", "tool.tbl"):
        shutil.copyfile(ROOT / name, work / name)
    # Observe every servo sample with native counters in the disposable copy.
    with (work / "hal/sim_phc.hal").open("a") as out:
        print("loadrt encoder num_chan=4", file=out)
        for i, signal_name in enumerate(("phc-cycle-start", "dry-ready", "dry-retracted", "phc-motion-ready-valid")):
            print(f"setp encoder.{i}.counter-mode true", file=out)
            print(f"net {signal_name} => encoder.{i}.phase-A", file=out)
        print("addf encoder.update-counters servo-thread", file=out)
        print("addf encoder.capture-position servo-thread", file=out)
    # Start with fresh simulation offsets, never the operator's parameter file.
    (work / "simulation.var").touch()


def main():
    if Path("/tmp/linuxcnc.lock").exists() or not os.getenv("DISPLAY"):
        raise SystemExit("Requires an unused LinuxCNC session and a test DISPLAY")
    suite = sys.argv[1] if len(sys.argv) == 2 else "controls"
    choices = ("themes", "freecad", "camduplicates", "campreview", "cam", "camfaults", "camabort", "boundaries", "limits", "torch", "dryfaults", "framing", "single", "shapes",
               "stats", "history", "recovery", "controls", "faults", "examples")
    if suite not in choices:
        raise SystemExit("Choose one of " + ", ".join(choices))
    with tempfile.TemporaryDirectory(prefix="mesav2-test-") as tmp:
        work = Path(tmp)
        copy_simulation(work)
        rc = work / ".qtvcp/screens/mesav2/mesav2rc"
        rc.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tests/simulation_checks.py", rc)
        env = dict(os.environ, HOME=tmp, TMPDIR=tmp, MESAV2_SUITE=suite, PYTHONUNBUFFERED="1",
                   MESAV2_TEST_SIZE=os.getenv("MESAV2_TEST_SIZE", "1366x768"),
                   MESAV2_TEST_WINDOW="1")
        process = subprocess.Popen(["linuxcnc", "-r", "simulation.ini"], cwd=work,
                                   start_new_session=True, env=env, stdin=subprocess.DEVNULL)
        try:
            if process.wait(timeout=550 if suite in ("examples", "freecad") else 240) or not (work / "pass").exists():
                raise SystemExit(f"Failed simulation suite {suite}")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
                process.wait(timeout=15)
        if list(work.glob("mesav2-jobs-*")):
            raise SystemExit("Temporary job directory survived normal shutdown")
        journal = (work / "logs/simulation.log").read_text()
        if "LinuxCNC screen startup" not in journal or "LinuxCNC screen shutdown" not in journal:
            raise SystemExit("Missing startup or shutdown journal entry")
        for path in work.glob("mesav2*.png"):
            shutil.copyfile(path, ROOT / "screenshots" / path.name)


if __name__ == "__main__":
    main()
