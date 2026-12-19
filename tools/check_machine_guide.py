"""Read-only consistency check. Record unknown mappings for physical review."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qtvcp/screens/mesav2"))
from machine_guide import routes


def audit(root=ROOT, entries=None):
    ini = (root / "machine.ini").read_text()
    board = re.search(r"^BOARD = (\w+)", ini, re.M)[1]
    files = re.findall(r"^(?:POSTGUI_)?HALFILE = (\S+)", ini, re.M)
    errors = []
    if files != ["hal/" + f + ".hal" for f in ("motion", "hardware", "phc", "phc_io_mesa", "postgui")]:
        errors.append("Review changed HAL includes")
    source = "\n".join((root / file).read_text() for file in files).replace("[MESA](BOARD)", board)
    nets = {}
    for line in source.splitlines():
        if line.startswith("net "):
            _, net, *pins = line.split()
            nets.setdefault(net, set()).update(set(pins) - {"=>", "<=", "<=>"})
    firmware = (root / "docs/evidence/7i97t_hmid.txt").read_text()
    endpoints = set()
    for r in entries or routes():
        if r.host:
            endpoints.add((r.net, r.host))
        for stage in r.stages.split("|"):
            for token in re.findall(r"[a-z][\w.-]+(?:\.[\w-]+|-[\w.-]+)", stage):
                if token not in source:
                    errors.append("Missing stage " + token)
        if r.endpoint.startswith("ssr"):
            bit = r.endpoint[-2:]
            pattern = rf"^TB5-{','.join(r.terminals())}\s+\d+\s+IOPort\s+SSR\s+0\s+Out-{bit}\s"
            if not re.search(pattern, firmware, re.M):
                errors.append("SSR mapping " + r.name)
            if f"setp hm2_{board}.0.ssr.00.invert-{bit} false" not in source:
                errors.append("Polarity " + r.name)
        if r.aliases.startswith("M65"):
            if r.stages.split("|")[1] not in nets.get(r.stages.split("|")[2], set()):
                errors.append("Motion request " + r.name)
    for i in range(2):
        endpoints.add((f"joint-{i}-index-enable", f"hm2_7i97.0.encoder.{i:02}.index-enable"))
    actual = {(net, pin) for net, pins in nets.items() for pin in pins if pin.startswith("hm2_")}
    errors.extend("Endpoint mismatch " + str(item) for item in sorted(actual ^ endpoints))
    for token in (
        "setp iocontrol.0.emc-enable-in false",
        "sets dry-isolated false",
        "setp phc-auto-release-timer.on-delay 0.100",
        "setp phc-hold-activation-level.gain 0.90",
        "setp phc-hold-release-level.gain 0.95",
        "setp phc-startup-timer.on-delay 30.0",
        "setp phc-retract-timer.on-delay 10.0",
    ):
        if token not in source:
            errors.append("Review " + token)
    return errors


if __name__ == "__main__":
    errors = audit()
    print(
        "REVIEW • archived HMID only. Verify current firmware, mux inputs, shared enable and cabinet wiring independently."
    )
    if errors:
        sys.exit("\n".join(errors))
    print("PASS • configured production endpoints, SSR channels, motion requests and timers")
