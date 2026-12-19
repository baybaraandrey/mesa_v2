import os
from pathlib import Path
import json
from PyQt5 import QtCore


def capture(self):
    from PyQt5.QtTest import QTest

    w = self.w
    w.activateWindow()
    assert self.simulation and Path.cwd().name.startswith("mesav2-display-")
    folder = Path(os.environ["CAPTURE_DIR"])

    def grab(name):
        QTest.qWait(300)
        assert w.screen().grabWindow(int(w.winId())).save(str(folder / f"{name}-{w.width()}.png"))

    def rect(widget):
        p = widget.mapTo(w, QtCore.QPoint())
        return [p.x(), p.y(), widget.width(), widget.height()]

    dims = {
        n: rect(getattr(w, n))
        for n in ("mdiLine", "droFrame", "gcodeEditor", "graphics", "btn_abort", "faultMessage")
    }
    dims["font"] = w.mdiLine.fontMetrics().height()
    dims["scale"] = w.devicePixelRatioF()
    (folder / f"layout-{w.width()}.json").write_text(json.dumps(dims))
    grab("main")
    if not hasattr(self, "mdi"):
        return
    self.mdi.toggle()
    grab("history")
    self.mdi.dismiss()
    # Replace the command boundary before sending any test key.
    submitted = []
    original = self.mdi.dispatch
    self.mdi.dispatch = lambda text: submitted.append(text) or True
    try:
        w.mdiLine.setText("draft")
        self.mdi.toggle()
        QTest.keyClick(self.mdi.list, QtCore.Qt.Key_Return)
        assert not submitted and w.mdiLine.text() == "G80"
        QTest.keyClick(w.mdiLine, QtCore.Qt.Key_Return)
        assert submitted == ["G80"] and not w.mdiLine.text()
        w.mdiLine.setText("saved draft")
    finally:
        self.mdi.dispatch = original
    c = self.conversation
    w.mainTabs.setCurrentIndex(self.conversation_index)
    c.choose(4)
    c.change("kerf", 1.5)
    c.change("lead_in", 1)
    w.activateWindow()
    QTest.qWait(60)
    c.inputs["pitch"].setFocus()

    def done():
        c.preview()
        for _ in range(300):
            QTest.qWait(20)
            if not c.worker:
                break

    done()
    grab("dimension")
    c.change("qty", 2)
    c.change("sw", 740)
    c.change("sh", 355)
    c.append()
    c.choose(11)
    c.preview(True)
    for _ in range(300):
        QTest.qWait(20)
        if not c.worker:
            break
    c.tabs.setCurrentIndex(2)
    grab("nest")
    if hasattr(self.reference, "lookup"):
        for i in range(2):
            self.reference.lookup(f"M65 P{i}")
            grab("guide" + str(i))
    w.mainTabs.setCurrentIndex(0)
    assert not any(
        self.pins[n].get()
        for n in (
            "status-cycle-start",
            "status-corner-hold",
            "status-interlock",
            "torch-enabled",
            "dry-cycle-start",
        )
    )
    assert c.result and c.result.valid and len(c.result.items) == 3
    assert w.mdiLine.text() == "saved draft"
    assert not self.loaded_program
    assert self.w.btn_abort.isVisible() and self.w.faultMessage.isVisible()
    assert all(0 <= r[0] and r[0] + r[2] <= w.width() for r in dims.values() if isinstance(r, list))
    assert not self._pin("status-armed")
    import hal

    for output in (
        "live-command.and",
        "phc-corner-hold-any.out",
        "phc-operating-permission.out",
        "motion.digital-out-00",
        "motion.digital-out-01",
    ):
        assert not hal.get_value(output), output
