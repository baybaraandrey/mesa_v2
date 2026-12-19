"""Injected into the disposable screen after its refresh timer stops."""


def capture(self):
    from pathlib import Path
    import json, os
    from PyQt5 import QtCore as C, QtWidgets as W
    from PyQt5.QtTest import QTest
    import hal
    from fabrication_examples import example
    from touch_mode import file_name

    w, m = self.w, self.touch_ui
    assert self.simulation and Path.cwd().name.startswith("mesav2-display-")
    w.activateWindow()
    pad = m.pad
    dest = Path(os.environ["CAPTURE_DIR"])

    def click(obj):
        QTest.mouseClick(obj, C.Qt.LeftButton)
        QTest.qWait(25)

    sizes = {}

    def shot(name, dialog=False):
        QTest.qWait(120)
        if pad.isVisible():
            rect = C.QRect(pad.mapToGlobal(C.QPoint()), pad.size())
            for widget in (w.btn_abort, w.btn_estop, w.phcStatus, w.faultMessage, m.toggle, pad.target):
                assert not rect.intersects(C.QRect(widget.mapToGlobal(C.QPoint()), widget.size())), name
            scaled = []
            for b in (*pad.keys.values(), pad.hide_button):
                assert b.isVisible() and pad.rect().contains(b.geometry()), (name, b.text())
                assert pad.childAt(b.geometry().center()) is b
                scaled.append((b.width(), b.height()))
            sizes[name] = [min(r[i] for r in scaled) for i in (0, 1)]
            assert min(sizes[name]) >= 44, sizes
        image = (
            w.screen().grabWindow(0, w.x(), w.y(), w.width(), w.height())
            if dialog
            else w.screen().grabWindow(int(w.winId()))
        )
        assert image.save(str(dest / (name + ".png")))

    def fixed():
        row = self._geometry_snapshot()
        toggle = m.toggle
        p = toggle.mapTo(w, C.QPoint())
        row[toggle.objectName()] = [p.x(), p.y(), toggle.width(), toggle.height()]
        return row

    def wait():
        for _ in range(300):
            QTest.qWait(15)
            if not e.worker and not e.timer.isActive():
                return
        raise AssertionError("No conversational preview")

    QTest.qWait(120)
    assert not m.enabled
    base = fixed()
    shot("desktop")
    click(m.toggle)
    shot("touch")
    assert m.enabled
    active = fixed()
    assert not self.loaded_program
    # Replace dispatch before touching the MDI field, even for entry without Execute.
    called = []
    old = self.mdi.dispatch
    self.mdi.dispatch = lambda text: called.append(text)
    click(w.mdiLine)
    assert pad.target is w.mdiLine
    shot("numeric")
    click(pad.keys["ABC"])
    click(pad.keys["G"])
    click(pad.keys["1"])
    shot("letters")
    click(pad.keys["#+="])
    shot("symbols")
    click(pad.keys["Done"])
    assert not called and w.mdiLine.text() == "G1"
    w.mdiLine.clear()
    self.mdi.dispatch = old
    click(w.feedOverrideValue)
    assert pad.target is w.feedOverride
    shot("override")
    click(pad.keys["Cancel"])
    if w.width() == 1280:
        w.mainTabs.setCurrentIndex(1)
        shot("materials")
        material = MaterialDialog(parent=w)  # noqa: F821 - temporary handler scope
        material.open()
        QTest.qWait(130)
        click(material.controls["name"])
        assert pad.target is material.controls["name"]
        shot("material-dialog", True)
        material.reject()
        for index, name in (
            (2, "diagnostics"),
            (3, "simulation"),
            (self.jobs.index, "jobs"),
            (self.reference.tab, "help"),
        ):
            w.mainTabs.setCurrentIndex(index)
            shot(name)
    e = self.conversation
    w.mainTabs.setCurrentIndex(self.conversation_index)
    e.state = example("08")
    e.updated()
    wait()
    e.plot.fit("job")
    shot("conversation")
    scroll = e.scroll.verticalScrollBar()
    scroll.setValue(scroll.maximum())
    click(e.inputs["uy"].lineEdit())
    assert pad.target is e.inputs["uy"]
    shot("bottom")
    click(pad.keys["Cancel"])
    errors = []

    def modal():
        d = W.QApplication.activeModalWidget()
        try:
            field = d.findChild(W.QLineEdit, "fileNameEdit")
            click(field)
            assert pad.target is field
            shot("file", True)
        except Exception as exc:
            errors.append(repr(exc))
        finally:
            if d:
                d.reject()

    C.QTimer.singleShot(250, modal)
    file_name(e, "Save new program + editable draft", "sheet.ngc", "G-code (*.ngc)", True)
    assert not errors, errors
    assert not pad.isVisible()
    w.mainTabs.setCurrentIndex(0)
    QTest.qWait(100)
    after = fixed()
    click(m.toggle)
    QTest.qWait(120)
    report = dict(
        window=[w.width(), w.height()],
        scale=w.devicePixelRatioF(),
        desktop=base,
        touch=active,
        keys=sizes,
        after=after,
        restored=fixed(),
        minimum=[w.minimumWidth(), w.minimumHeight()],
    )
    (dest / "touch.json").write_text(json.dumps(report, indent=2))
    assert base == active == after == fixed(), report
    assert not self.loaded_program and not self._pin("status-armed")
    for pin in (
        "live-command.and",
        "phc-corner-hold-any.out",
        "phc-operating-permission.out",
        "motion.digital-out-00",
        "motion.digital-out-01",
    ):
        assert not hal.get_value(pin)
