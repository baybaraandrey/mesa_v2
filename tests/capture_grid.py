"""Hook for render_operator.py. Only the temporary simulation imports this."""


def capture(self):
    import os
    from pathlib import Path
    from PyQt5.QtTest import QTest
    from nesting import SETTINGS, part

    assert self.simulation and Path.cwd().name.startswith("mesav2-display-")
    w, editor = self.w, self.conversation
    plot = editor.plot
    folder = Path(os.environ["CAPTURE_DIR"])
    w.mainTabs.setCurrentIndex(self.conversation_index)
    w.activateWindow()
    QTest.qWait(300)

    def grab(name):
        QTest.qWait(200)
        assert w.screen().grabWindow(int(w.winId())).save(str(folder / f"{name}-{w.width()}.png"))

    def show(parts, **settings):
        editor.state = dict(parts=parts, settings=dict(SETTINGS, **settings))
        editor.i = editor.j = editor.k = editor.seg = 0
        editor.updated()
        editor.preview()
        for _ in range(250):
            QTest.qWait(20)
            if not editor.worker:
                break
        assert editor.result and editor.result.valid, editor.report.toPlainText()
        plot.fit()
        QTest.qWait(80)

    flange = part("Flange", 1150, 1000)
    flange["features"][0].update(outer=1320, inner=590, pitch=990, hole=124)
    flange.update(qty=2, places=[[1150, 1000, 23, False], [4860, 1000, 12, False]])
    slot = part("Slot", 2980, 1460)
    slot["features"][0].update(width=1560, height=420)
    slot["places"][0][2] = 9
    block = part("Rounded rectangle", 2990, 620)
    block["features"][0].update(width=1490, height=670, radius=155)
    block["places"][0][2] = -9
    show([flange, slot, block], sw=6000, sh=2000, margin=40, kerf=2, lead_in=18, lead_out=8)
    from hashlib import sha256

    code = editor.result.job("G54").program().encode()
    (folder / f"program-{w.width()}.sha256").write_text(sha256(code).hexdigest() + "\n")
    grab("sheet")
    hole = editor.result.items[0].pairs[1][0].segments[0][1]
    plot.zoom(18)
    if hasattr(plot, "camera"):
        camera = plot.camera()
        plot.pan += camera.middle - camera.screen(hole)
    else:
        factor = plot.mag * min((plot.width() - 58) / 6000, (plot.height() - 58) / 2000)
        plot.pan = (3000 + 1000j - hole).conjugate() * factor
    plot.update()
    if hasattr(plot, "camera"):
        from PyQt5.QtCore import QPoint

        QTest.mouseMove(plot, QPoint(round(camera.middle.real), round(camera.middle.imag)))
    grab("detail")
    assert editor.result.job("G54").program().encode() == code
    if hasattr(plot, "camera") and w.width() == 1366:
        editor.nest_bounds.click()
        editor.fit_job.click()
        grab("nest")
        editor.grid.click()
        grab("grid-off")
        editor.grid.click()
        assert editor.result.job("G54").program().encode() == code
        editor.nest_bounds.click()
        plate = part("Rectangle", 1250, 400)
        plate["features"][0].update(width=300, height=200, origin="Lower left")
        show([plate], sw=6000, sh=2000)
        plot.fit("job")
        grab("single")
        show([plate], sw=2200, sh=1200, sx=-350, sy=-120)
        grab("offset")
        editor.change("x", -375)
        editor.preview()
        QTest.qWait(350)
        assert editor.result and not editor.result.valid
        grab("outside")
        editor.change("sw", 0)
        editor.preview()
        QTest.qWait(350)
        grab("empty")
    w.mainTabs.setCurrentIndex(0)
    assert not self.loaded_program and not self._pin("status-armed")
    import hal

    for pin in (
        "live-command.and",
        "phc-corner-hold-any.out",
        "phc-operating-permission.out",
        "motion.digital-out-00",
        "motion.digital-out-01",
    ):
        assert not hal.get_value(pin), pin
