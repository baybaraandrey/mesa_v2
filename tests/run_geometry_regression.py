#!/usr/bin/python3
"""Launch the real QtVCP screen twice and collect its in-process geometry test."""

import json
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from run_simulation import ROOT, copy_simulation

OUT = ROOT / "screenshots"


def run_size(size, work):
    if Path("/tmp/linuxcnc.lock").exists():
        raise RuntimeError("LinuxCNC is already running. Leaving the current session and reports intact.")
    report = work / f"geometry_{size}.json"
    env = dict(os.environ, HOME=str(work))
    env["MESAV2_TEST_WINDOW"] = "1"
    env["MESAV2_TEST_SIZE"] = size
    env["MESAV2_GEOMETRY_REPORT"] = str(report)
    env["MESAV2_GEOMETRY_EXIT"] = "1"
    process = subprocess.Popen(
        ["linuxcnc", "-r", "simulation.ini"], cwd=work, env=env,
        stdin=subprocess.DEVNULL, start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and not report.exists():
            if process.poll() is not None:
                raise RuntimeError(f"LinuxCNC exited early for {size}")
            time.sleep(0.1)
        if not report.exists():
            raise TimeoutError(f"geometry report not created for {size}")
        data = json.loads(report.read_text(encoding="utf-8"))
        if not data.get("pass") or data["window"] != list(map(int, size.split("x"))):
            raise AssertionError(f"screen regression failed at {size}: {data}")
        try:
            process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"LinuxCNC did not close after geometry test for {size}")
        if process.returncode:
            raise RuntimeError(f"LinuxCNC exited with {process.returncode} for {size}")
        (OUT / report.name).write_bytes(report.read_bytes())
        return data
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)


def main():
    if not os.environ.get("DISPLAY"):
        raise SystemExit("DISPLAY must name an available X server")
    OUT.mkdir(exist_ok=True)
    for size in ("1366x768", "1920x1080"):
        with tempfile.TemporaryDirectory(prefix="mesav2-geometry-") as tmp:
            work = Path(tmp)
            copy_simulation(work)
            data = run_size(size, work)
        print(f"PASS {size}: {data['critical_widget_count']} widgets, zero displacement", flush=True)


if __name__ == "__main__":
    main()
