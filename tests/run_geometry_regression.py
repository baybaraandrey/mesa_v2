#!/usr/bin/python3
"""Launch the real QtVCP screen twice and collect its in-process geometry test."""

import json
import os
import signal
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "screenshots"


def run_size(size):
    report = OUT / f"geometry_{size}.json"
    report.unlink(missing_ok=True)
    env = os.environ.copy()
    env["MESAV2_TEST_WINDOW"] = "1"
    env["MESAV2_TEST_SIZE"] = size
    env["MESAV2_GEOMETRY_REPORT"] = str(report)
    env["MESAV2_GEOMETRY_EXIT"] = "1"
    process = subprocess.Popen(
        ["linuxcnc", "-r", "simulation.ini"], cwd=ROOT, env=env,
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
        if not data.get("pass"):
            raise AssertionError(f"geometry moved at {size}: {data['moved']}")
        try:
            process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"LinuxCNC did not close after geometry test for {size}")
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
        data = run_size(size)
        print(f"PASS {size}: {data['critical_widget_count']} widgets, zero displacement", flush=True)


if __name__ == "__main__":
    main()
