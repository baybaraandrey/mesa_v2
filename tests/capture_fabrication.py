"""Called inside the disposable QtVCP geometry harness."""


def capture(self):
    from pathlib import Path
    import os
    import hal
    from fabrication_examples import example
    from PyQt5.QtTest import QTest

    assert self.simulation and Path.cwd().name.startswith("mesav2-display-")
    w, e = self.w, self.conversation
    folder = Path(os.environ["CAPTURE_DIR"])
    w.mainTabs.setCurrentIndex(self.conversation_index)
    w.activateWindow()

    def wait(test):
        for _ in range(400):
            QTest.qWait(20)
            if test():
                return
        raise AssertionError(e.note.text())

    def grab(name):
        QTest.qWait(160)
        assert w.screen().grabWindow(int(w.winId())).save(str(folder / f"{name}-{w.width()}.png"))

    def show(name, nest=False):
        e.state = example(name)
        e.i = e.j = e.seg = 0
        e.k = int(name in ("polar", "linear"))
        e.updated()
        e.preview(nest)
        wait(lambda: not e.worker)
        if name == "05":
            assert e.result and not e.result.valid and "Preview only" in e.note.text()
            assert not e.save_button.isEnabled() and not e.load.isEnabled()
        else:
            assert e.result and e.result.valid, e.report.toPlainText()
        e.plot.fit("job")

    wait(lambda: e.result is not None)
    e.gallery.open()
    grab("gallery")
    e.gallery.filter.setCurrentText("Shipyard")
    grab("shipyard-gallery")
    e.gallery.close_page()
    show("04")
    grab("chain")
    show("05")
    grab("shared-preview")
    show("S12")
    e.inputs["@pcd"].setFocus()
    grab("shipyard")
    for key in ["linear", "polar"]:
        show(key)
        e.pattern_panel.open(key.title())
        wait(lambda: e.pattern_panel.apply_btn.isEnabled())
        grab(key)
        e.pattern_panel.cancel()
    show("nest", True)
    e.plot.fit("sheet")
    grab("nest")
    assert len(e.result.job("G54").contours) == 84
    w.mainTabs.setCurrentIndex(0)
    assert not self.loaded_program and not self._pin("status-armed")
    for output in (
        "live-command.and",
        "phc-corner-hold-any.out",
        "phc-operating-permission.out",
        "motion.digital-out-00",
        "motion.digital-out-01",
    ):
        assert not hal.get_value(output)
