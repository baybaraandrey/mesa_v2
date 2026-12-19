"""Loaded as a QtVCP rc file only by tests/run_simulation.py."""
import hal
import json
import math
import os
import subprocess
import time
import traceback
from pathlib import Path

import linuxcnc
from PyQt5.QtCore import QTimer, Qt, QUrl
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox
from qtvcp.core import Action, Status

if not self.simulation or not Path.cwd().name.startswith("mesav2-test-") or not __debug__:
    raise RuntimeError("Refusing to drive controls outside the isolated test")
w = self.w
s = Status().stat
a = Action()
pin = self._pin


def wait(check, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        s.poll()
        if check():
            return
        yield 75
    raise AssertionError((check.__code__.co_firstlineno, s.actual_position[:2],
                          s.interp_state, w.faultMessage.text(), w.errorLog.toPlainText()))


def idle():
    return s.interp_state == linuxcnc.INTERP_IDLE and s.inpos


def near(actual, expected):
    assert abs(actual - expected) < 0.002, (actual, expected)


def capture(name):
    screen = QApplication.primaryScreen()
    assert screen.grabWindow(0, 0, 0, w.width(), w.height()).save(
        f"mesav2{name}_{w.width()}x{w.height()}.png")


def click(button):
    assert button.isEnabled(), (button.objectName(), w.faultMessage.text())
    button.click()


def mdi(code, timeout=8):
    a.CALL_MDI(code)
    yield 230
    yield from wait(idle, timeout)
    assert s.state == linuxcnc.RCS_DONE, (code, w.errorLog.toPlainText())


def load(name, feed):
    path = str(Path("nc_files", name + ".ngc").resolve())
    a.OPEN_PROGRAM(path)
    yield from wait(lambda: self.loaded_program == path)
    yield 300
    w.nominalProgramFeed.setValue(feed)
    yield 350


def start(live=True):
    if live and not pin("torch-enabled"):
        yield from wait(w.torch.isEnabled)
        click(w.torch)
        yield from wait(lambda: pin("torch-enabled"))
    assert pin("torch-enabled") == live

    yield from wait(w.phcArm.isEnabled)
    click(w.phcArm)
    yield from wait(w.btn_run.isEnabled)
    click(w.btn_run)
    yield from wait(lambda: not idle())


def touch(button, x, y):
    yield from wait(button.isEnabled)
    before = s.actual_position[:2], s.task_mode, s.file, w.graphics.get_zoom_distance()
    click(button)
    yield from wait(lambda: self.touch is None)
    yield 250
    s.poll()
    assert before[:3] == (s.actual_position[:2], s.task_mode, s.file)
    near(w.graphics.get_zoom_distance(), before[3])
    near(float(w.droX.text()), x)
    near(float(w.droY.text()), y)
    assert not pin("status-cycle-start") and not pin("status-armed")
    print(button.text(), before[:2], x, y, s.g5x_offset[:2])


def controls():
    Path("nc_files/two_feeds.ngc").write_text(
        "G21 G90 G94 G61 G55\nG1 X50 Y0 F2000\nG1 X75 F1000\nM2\n")
    yield from load("two_feeds", 2000)
    assert "G55" in self.program_wcs and "CHECK WCS" in w.faultMessage.text(), (self.program_wcs, w.faultMessage.text())
    assert not self.check.valid(s.file)
    yield from mdi("G55")
    yield from wait(lambda: self.check.valid(s.file))
    w.mainTabs.setCurrentIndex(1)
    row = len(self.profiles)

    def material(speed):
        dialog = QApplication.activeModalWidget()
        dialog.controls["id"].setText("TEMP")
        dialog.controls["name"].setText("Test " * 30)
        dialog.controls["cutting_velocity_mm_min"].setValue(speed)
        dialog.accept()

    QTimer.singleShot(150, lambda: material(1500))
    click(w.materialAdd)
    w.materialsTable.selectRow(row)
    click(w.materialSelect)
    yield 350
    near(s.feedrate, .75)
    serial = a.cmd.serial
    yield 350
    assert serial == a.cmd.serial
    near(pin("reference-velocity"), 25)
    yield from start()
    for line, speed in ((2, 1500), (3, 750)):
        yield from wait(lambda: s.motion_line == line and abs(s.current_vel * 60 - speed) < .01)
        print("Material 75%", line, s.current_vel * 60)
    yield from wait(idle)
    yield 400
    QTimer.singleShot(150, lambda: material(1600))
    click(w.materialEdit)
    yield 350
    near(s.feedrate, .80)
    assert json.loads(self.material_file.read_text())["profiles"][-1]["cutting_velocity_mm_min"] == 1600
    w.nominalProgramFeed.setValue(1000)
    yield 350
    near(s.feedrate, 1.2)
    w.nominalProgramFeed.setValue(0)
    w.materialsTable.selectRow(row)
    click(w.materialSelect)
    yield 350
    assert self.active_profile_id is None and not w.phcArm.isEnabled()
    w.nominalProgramFeed.setValue(2000)
    click(w.materialSelect)
    yield 350
    QTimer.singleShot(150, lambda: QApplication.activeModalWidget().button(QMessageBox.Yes).click())
    click(w.materialDelete)
    yield 350
    near(s.feedrate, 1)
    assert len(self.profiles) == row
    w.mainTabs.setCurrentIndex(0)
    yield from load("feed_override", 2000)
    yield from mdi("G0 X0 Y0")
    w.feedOverride.setValue(50)
    yield 350
    for code, enabled in (("M49", False), ("M48", True), ("M50 P0", False), ("M50 P1", True)):
        yield from mdi(code)
        assert s.feed_override_enabled == enabled and w.feedOverride.isEnabled() == enabled
        print(code, w.feedOverrideValue.text())
    w.jogIncrement.setCurrentIndex(1)
    QTest.mouseClick(w.jogXPlus, Qt.LeftButton)
    yield 900
    near(s.actual_position[0], 10)
    w.jogIncrement.setCurrentIndex(0)
    QTest.mousePress(w.jogXPlus, Qt.LeftButton)
    yield 550
    near(s.joint[0]["velocity"] * 60, 1500)
    QTest.mouseRelease(w.jogXPlus, Qt.LeftButton)
    yield 450
    assert idle()
    QTest.mousePress(w.jogXPlus, Qt.LeftButton)
    yield 300
    assert not w.zeroXY.isEnabled()
    w.mainTabs.setCurrentIndex(2)
    yield 500
    assert idle() and not self.jogging
    QTest.mouseRelease(w.jogXPlus, Qt.LeftButton)
    w.mainTabs.setCurrentIndex(0)
    yield from mdi("G0 X100")
    yield 350
    yield from start()
    yield 900
    near(s.current_vel * 60, 6000)
    w.rapidOverride.setValue(60)
    yield 700
    near(s.current_vel * 60, 3600)
    print("G0 at 60%", s.current_vel * 60)
    near(s.feedrate, .5)
    w.rapidOverride.setValue(100)
    yield from wait(lambda: s.motion_line == 11, 14)
    assert not w.zeroXY.isEnabled()
    for rate in (50, 75, 100, 120):
        if rate == 100:
            click(w.feedOverrideCaption)
        else:
            w.feedOverride.setValue(rate)
        yield 800
        near(s.feedrate, rate / 100)
        near(s.current_vel * 60, rate * 20)
        near(pin("reference-velocity") * 60, 2000)
        assert w.feedOverrideValue.text() == f"{rate}%"
        assert pin("status-auto-corner-hold") == (rate < 90)
        print("F2000", rate, s.current_vel * 60, pin("status-auto-corner-hold"))
        click(w.manualCornerHold)
        yield 200
        assert pin("status-corner-hold")
        click(w.manualCornerHold)
        yield 250
        assert pin("status-corner-hold") == (rate < 90)
    click(w.btn_abort)
    yield from wait(lambda: idle() and not pin("status-cycle-active"))
    yield 500
    w.materialsTable.selectRow(0)
    click(w.materialSelect)
    yield 350
    yield from load("runtime_smoke", 3000)
    assert self.active_profile_id is None
    near(s.feedrate, 1)
    click(w.phcArm)
    yield 400
    yield from mdi("G0 X500 Y300")
    yield 400
    yield from touch(w.zeroX, 0, 300)
    yield from touch(w.zeroY, 0, 0)
    yield from mdi("G55")
    a.SET_MANUAL_MODE()
    yield 350
    yield from touch(w.zeroXY, 0, 0)
    assert w.coordValue.text() == "G55"
    for actual, goal in zip(w.graphics.canon.min_extents[:2] + w.graphics.canon.max_extents[:2],
                            (600, 400, 620, 420)):
        near(actual * 25.4, goal)
    yield from start()
    yield from wait(lambda: s.actual_position[0] > 617 and s.actual_position[1] > 405)
    yield from wait(idle)
    near(s.actual_position[0], 600)
    near(s.actual_position[1], 400)
    assert not pin("status-fault")
    yield from load("complex_cutting", 2100)
    w.zoomIn.click()
    yield 250
    w.zoomIn.click()
    yield 350
    capture("")
    ref = self.reference
    w.mainTabs.setCurrentIndex(ref.tab)
    for i, page in enumerate(ref.pages):
        ref.menu.setCurrentRow(i)
        yield 90
        assert len(ref.reader.toPlainText()) > 120, page
        assert "#0000ff" not in ref.reader.toHtml(), page
    ref.open_link(QUrl("examples.md"))
    ref.open_link(QUrl("../nc_files/feed_override.ngc"))
    assert ref.source.toPlainText() == Path("nc_files/feed_override.ngc").read_text()
    assert s.file.endswith("complex_cutting.ngc") and idle()
    ref.open_page("quick-start.md")
    ref.search.setText("HOME")
    ref.find_next()
    assert ref.reader.textCursor().hasSelection()
    ref.open_page("making-parts.md")
    ref.example("runtime_smoke.ngc")
    yield 500
    capture("_reference")
    w.mainTabs.setCurrentIndex(self.conversation_index)
    form = self.conversation
    form.choose(4)
    for key, value in dict(x=400, y=400, outer=300, inner=150, pitch=240, holes=8, hole=22,
                           kerf=2, lead_in=3, lead_out=2, feed=1500, sw=700, sh=700).items():
        form.change(key,value)
    before = s.file, s.actual_position[:2], pulses()
    form.preview()
    yield from wait(lambda: form.result and form.result.valid)
    assert idle() and before == (s.file, s.actual_position[:2], pulses())
    assert len(form.job().contours) == 10
    capture("_conversation")
    click(form.load)
    yield from wait(lambda: self.check.estimate and self.check.estimate[-1] == 10)
    assert idle() and before[1:] == (s.actual_position[:2], pulses())


def examples():
    w.simStartupDelay.setValue(.3)
    w.simRetractDelay.setValue(.3)
    for name, feed, expected in (("multiple_contours", 1800, 3), ("circles_arcs", 2200, 1),
                                 ("corner_hold", 2400, 1), ("basic_motion", 2000, 0),
                                 ("single_contour", 2000, 1)):
        yield from load(name, feed)
        w.feedOverride.setValue(120)
        yield from start()
        starts = 0
        prev = False
        while not idle():
            state = pin("status-cycle-start")
            starts += int(state and not prev)
            prev = state
            yield 100
        print(name, starts, s.actual_position[:2])
        assert not pin("status-fault") and starts == expected


def limits():
    yield from load("runtime_smoke", 3000)
    yield from mdi("G59.3")
    yield from mdi("G0 X50 Y50")
    yield from mdi("G52 X5 Y7")
    yield from touch(w.zeroXY, 0, 0)
    assert s.g92_offset[:2] == (5, 7) and w.coordValue.text() == "G59.3"
    near(w.graphics.canon.min_extents[0] * 25.4, 150)
    yield from mdi("G52 X0 Y0")
    yield from mdi("G10 L2 P0 X0 Y0 R90")
    yield from touch(w.zeroXY, 0, 0)
    near(s.rotation_xy, 90)
    near(w.graphics.canon.min_extents[0] * 25.4, -70)
    yield from mdi("G54")
    yield from mdi("G0 X100 Y1820", 24)
    a.SET_AUTO_MODE()
    yield 350
    yield from touch(w.zeroXY, 0, 0)
    near(w.graphics.canon.max_extents[1] * 25.4, 1940)
    assert not w.btn_run.isEnabled() and "Y max" in w.bounds.text(), w.bounds.text()
    # Independent native check in this disposable simulation only.
    a.CALL_MDI("G0 X100 Y100")
    yield 1300
    assert idle() and "limit" in w.errorLog.toPlainText().lower(), w.errorLog.toPlainText()


def boundaries():
    for i, (body, error) in enumerate((
            ("G0 X-1 Y10", "X min"), ("G0 X6100 Y0", "X max"),
            ("G0 X1 Y-1", "Y min"), ("G0 X3 Y1902", "Y max"),
            ("G0 X50 Y50", "WITHIN"), ("G0 X[#1] Y1", "UNVERIFIED"),
            ("G0 X5 Y5\nG2 X5 Y5 I-3 J0", "X min"),
            ("G0 X5 Y5\nG1 X50 Y50\nG1 X40 Y-2", "Y min"))):
        Path(f"nc_files/test{i}.ngc").write_text(f"G21 G17 G90 G91.1 G94 F1000\n{body}\nM2\n")
        yield from load(f"test{i}", 1000)
        print(i, w.bounds.text(), self.check.box)
        assert error in w.bounds.text()
    for i, (program, expected) in enumerate((
            ("G20 G90 G17 G91.1 G94 F40\nG0 X1 Y2\nG1 X3 Y4", (25.4,50.8,76.2,101.6)),
            ("G21 G17 G90 G90.1 G94 F800\nG0 X25 Y20\nG3 X25 Y20 I20 J20", (15,15,25,25)),
            ("G21 G17 G90 G94 F800\nG0 X25 Y20\nG3 X25 Y20 I-5 J0", None),
            ("G21 G90 G94 F800\nG0 X5 Y5\nG1 X20 Y20\nG1 X6100 Y10", "X max"),
            ("G21 G90 G94 F800\nG0 X-1 Y5\nG1 X20 Y20", "X min"))):
        Path(f"nc_files/extra{i}.ngc").write_text(program+"\nM2\n")
        yield from load(f"extra{i}", 1000)
        print("extra", i, w.bounds.text())
        if isinstance(expected, tuple):
            for v, goal in zip(self.check.box, expected):
                near(v, goal)
        else:
            assert (expected or "UNVERIFIED") in w.bounds.text()
    yield from load("circles_arcs", 2200)
    assert self.check.valid(s.file), w.bounds.text()
    print("arcs", self.check.box)
    near(self.check.box[0], 300)
    near(self.check.box[2], 700)
    yield from mdi("G52 X100 Y50")
    yield 350
    near(self.check.box[0], 400)


def camfaults():
    yield from faults("../postprocessors/examples/fusion360/mock_multi", 2000)


def faults(name="runtime_smoke", feed=3000):
    yield from load(name, feed)
    yield from mdi("G0 X100 Y100")
    # A blocked arm press must not take effect later as a fault disappears.
    w.simError.setChecked(True)
    yield 300
    self.pins["phc-arm"].set(True)
    yield 300
    w.simError.setChecked(False)
    yield 400
    assert pin("status-fault") and not pin("status-armed")
    self.pins["phc-arm"].set(False)
    QTest.mousePress(w.jogXPlus, Qt.LeftButton)
    yield 500
    QTest.mouseRelease(w.jogXPlus, Qt.LeftButton)
    yield 500
    assert idle() and s.actual_position[0] > 102 and pin("status-fault")
    print("Held reset rejected, disarmed fault jog stopped", s.actual_position[:2])
    w.simStartupDelay.setValue(.3)
    w.simRetractDelay.setValue(.6)
    for case in ("pause", "abort", "simError", "simReadyLoss", "simStuckReady",
                 "simMissingReady", "simMissingRetract", "simStuckRetract", "early", "invalid",
                 "off", "estop", "communication"):
        print("Inject", case)
        base = self.jobs.counts()[0]
        before = case in ("simStuckReady", "simMissingReady", "simMissingRetract", "simStuckRetract")
        if before:
            getattr(w, case).setChecked(True)
            yield 250
        yield from start()
        if not before:
            yield from wait(lambda: pin("status-motion-ready") and s.current_vel > 1)
            if case == "communication":
                subprocess.run(["halcmd", "sets", "phc-communication-fault", "1"], check=True)
            elif case == "early":
                w.simStuckRetract.setChecked(True)
            elif case == "invalid":
                self.pins["reference-velocity"].set(0)
            else:
                click(getattr(w, {"pause": "btn_pause", "abort": "btn_abort",
                                  "off": "btn_machine", "estop": "btn_estop"}.get(case, case)))
        yield from wait(lambda: idle() and pin("status-fault"), 38)
        yield 350
        assert not pin("status-cycle-start") and not pin("status-armed")
        if name.endswith("mock_multi"):
            assert self.jobs.counts()[0] - base == 1
            if case in ("simMissingReady", "simMissingRetract"):
                near(s.actual_position[0], 35)
                near(s.actual_position[1], 20)
            assert self.jobs.blocked() and not w.recovery.isEnabled()
        if case in ("off", "estop", "communication"):
            assert not pin("status-interlock")
            if case == "communication":
                subprocess.run(["halcmd", "sets", "phc-communication-fault", "0"], check=True)
            else:
                if case == "estop":
                    click(w.btn_estop_reset)
                    yield 350
                click(w.btn_machine)
            yield 650
            assert pin("status-recovery-required")
        if case in ("simStuckRetract", "early", "simMissingRetract"):
            assert pin("status-recovery-required") and not w.jogXPlus.isEnabled()
        if case.startswith("sim"):
            getattr(w, case).setChecked(False)
        if case == "early":
            w.simStuckRetract.setChecked(False)
        if case == "invalid":
            self._apply_reference_velocity()
        yield 1100
        assert pin("status-interlock") and not pin("status-armed") and not pin("status-cycle-start")
        if pin("status-recovery-required"):
            click(w.clearanceAck)
            yield 500
        assert pin("status-fault") and not pin("status-recovery-required")
        if not all(s.homed[:2]):
            click(w.btn_home)
            yield 1100
        assert w.jogXPlus.isEnabled() and not w.btn_run.isEnabled()
        print("Stopped", case, s.actual_position[:2], pin("status-interlock"))


def pulses(channel=0):
    return hal.get_value(f"encoder.{channel}.rawcounts")


def torch():
    assert not pin("torch-enabled") and pin("status-interlock")
    Path("nc_files/twice.ngc").write_text(
        Path("nc_files/runtime_smoke.ngc").read_text().replace("M2", "") +
        Path("nc_files/runtime_smoke.ngc").read_text().replace("o19", "o29"))
    yield from load("twice", 3000)
    yield from start(False)
    yield from wait(lambda: pin("dry-ready"))
    assert not w.torch.isEnabled()
    self._pulse("torch-request")
    w.feedOverride.setValue(50)
    yield 450
    assert not pin("torch-enabled") and not pin("status-motion-ready")
    near(s.feedrate, .5)
    yield from wait(idle, 15)
    yield 400
    print("dry", pulses(), pulses(1), pulses(2), pulses(3))
    assert (pulses(), pulses(1), pulses(2), pulses(3)) == (0, 2, 2, 0)
    assert not pin("status-fault")
    yield from start()
    yield from wait(lambda: pin("status-motion-ready"))
    assert not pin("dry-ready")
    click(w.torch)
    yield from wait(lambda: idle() and pin("status-fault"))
    yield from wait(lambda: not pin("status-cycle-active"))
    assert not pin("torch-enabled") and pin("status-interlock") and pulses() == 1
    yield from load("runtime_smoke", 3000)
    yield from start()
    yield from wait(lambda: pin("status-cycle-start"))
    self.refresh_timer.stop()
    yield 2100
    self.refresh_timer.start()
    yield 500
    assert idle() and not pin("torch-enabled") and not pin("status-cycle-start") and pin("status-fault")
    print("heartbeat loss", pulses(), pulses(1))
    yield from wait(lambda: not pin("status-cycle-active"))
    # Leave a raw request asserted while disarmed. A mode or arm press must
    # never convert that old high into an accepted edge.
    subprocess.run(["halcmd", "unlinkp", "motion.digital-out-00"], check=True)
    subprocess.run(["halcmd", "sets", "phc-cycle-start-request", "1"], check=True)
    yield from wait(lambda: pin("phc-cycle-start-request"))
    self._pulse("torch-request")
    self._pulse("phc-arm")
    yield 400
    assert not pin("torch-enabled") and not pin("status-armed") and pulses() == 2
    subprocess.run(["halcmd", "sets", "phc-cycle-start-request", "0"], check=True)
    yield 350
    assert not pin("torch-enabled") and not pin("status-armed") and pulses() == 2
    print("stale request blocked", pulses())



def framing():
    yield from load("runtime_smoke", 3000)
    yield from mdi("G55")
    yield from mdi("G0 X10 Y10")
    yield from touch(w.zeroXY, 0, 0)
    original = s.file
    before = s.g5x_index, s.g5x_offset
    assert w.frameButton.isEnabled(), w.bounds.text()
    self._frame(2400)
    yield from wait(lambda: s.current_vel > 0)
    samples = []
    for _ in range(600):
        samples.append(s.actual_position[:2])
        if self.frame_mode is None:
            break
        yield 20
        s.poll()
    print("frame", s.actual_position[:2], s.file, w.errorLog.toPlainText(), pulses())
    assert original == s.file and before == (s.g5x_index, s.g5x_offset)
    for x, y in [(110,110), (130,110), (130,130), (110,130)]:
        assert min(abs(u-x) + abs(v-y) for u,v in samples) < 2
    near(s.actual_position[0], 110)
    near(s.actual_position[1], 110)
    assert pulses() == 0
    yield from load("circles_arcs", 2200)
    self._frame(1500)
    yield from wait(lambda: s.current_vel > 1)
    click(w.btn_abort)
    yield from wait(lambda: idle() and self.frame_mode is None)
    assert pulses() == 0 and s.file.endswith("circles_arcs.ngc")
    yield from mdi("G52 X5900")
    yield 450
    assert not w.frameButton.isEnabled()
    self._frame(1500)
    assert self.frame_mode is None


def single():
    yield from mdi("G0 X50 Y50")
    for i, (direction, end) in enumerate(zip(("X+", "X-", "Y+", "Y-"),
                                              ((80,50),(50,50),(50,80),(50,50)))):
        before = s.actual_position[:2]
        self._single(direction, 30, 1500)
        yield 700
        assert idle() and before == s.actual_position[:2] and self.check.valid(s.file), w.bounds.text()
        near(pin("reference-velocity"), 25)
        yield from start(i % 2 == 0)
        yield from wait(lambda: abs(s.current_vel - 25) < .01)
        yield from wait(idle)
        yield 350
        for v, goal in zip(s.actual_position, end):
            near(v, goal)
        print(direction, end, pulses(), pulses(1))
    assert pulses() == 2 and pulses(1) == 2
    for length in (0, -1, 6000):
        try:
            self._single("X+", length, 1500)
            raise AssertionError("accepted bad length")
        except ValueError:
            pass


def trace_preview(live):
    canon = w.graphics.canon
    segments = [(a[0]*25.4, a[1]*25.4, (b[0]-a[0])*25.4, (b[1]-a[1])*25.4)
                for _, a, b, *_ in canon.feed + canon.arcfeed]

    def distance(x, y, dx, dy):
        px, py = s.actual_position[0]-x, s.actual_position[1]-y
        t = max(0., min(1., (px*dx+py*dy) / max(1e-12, dx*dx+dy*dy)))
        return math.hypot(px-t*dx, py-t*dy)

    samples = []
    yield from start(live)
    deadline = time.monotonic()+28
    while not idle():
        if pin("job-ready") and s.current_vel > 1:
            samples.append(min(distance(*seg) for seg in segments))
        assert time.monotonic() < deadline
        yield 50
        s.poll()
    print("trajectory samples, max deviation mm", len(samples), max(samples))
    assert max(samples) < .15


def shapes():
    yield from mdi("G0 X40 Y40")
    w.simStartupDelay.setValue(.1)
    w.simRetractDelay.setValue(.15)
    c = self.conversation
    from cut_jobs import SHAPES
    for i,name in enumerate(SHAPES):
        w.mainTabs.setCurrentIndex(self.conversation_index)
        c.choose(i)
        for key, value in dict(x=40, y=40, width=20, height=12, diameter=16, radius=3, outer=32,
                               inner=10, pitch=22, holes=3, hole=4, sides=5, kerf=.5, angle=20,
                               lead_in=.5, lead_out=.5, feed=3000).items():
            c.change(key,value)
        pos = s.actual_position[:2]
        original = s.file
        c.preview()
        yield from wait(lambda: c.result and c.result.valid)
        assert pos == s.actual_position[:2] and idle() and original == s.file, c.note.text()
        job = c.job()
        print("shape", name, len(job.contours))
        if i == 4:
            capture("_small_flange")
        click(c.load)
        yield from wait(lambda: s.file != original and self.check.valid(s.file))
        assert idle()
        live = i % 2 == 0
        channel = 0 if live else 1
        count = pulses(channel)
        yield from trace_preview(live)
        yield 400
        assert not pin("status-fault") and pulses(channel)-count == len(job.contours)
        end = job.contours[-1][-1].split()[1:3]
        for v, goal in zip(s.actual_position, end):
            near(v, float(goal[1:]))

    # Exercise a linked part pattern via the same loader and simulated PHC outputs.
    from nesting import part, SETTINGS
    from patterns import new
    from catalog import CODES
    w.mainTabs.setCurrentIndex(self.conversation_index)
    seed = part(CODES["03"], 40, 40)
    seed["features"][0]["spec"].update(od=22., bore=10.)
    seed["pattern"] = dict(new("Linear"), nx=2, dx=35.)
    c.state = dict(parts=[seed], settings=dict(SETTINGS, kerf=.5, lead_in=.5, lead_out=.5, feed=3000))
    c.updated()
    original = s.file
    c.preview()
    yield from wait(lambda: c.result and c.result.valid)
    assert len(c.job().contours) == 4 and idle() and original == s.file
    click(c.load)
    yield from wait(lambda: s.file != original and self.check.valid(s.file))
    count = pulses(0)
    yield from trace_preview(True)
    yield 400
    assert not pin("status-fault") and pulses(0)-count == 4
    print("patterned rings, simulated PHC cycles", pulses(0)-count)


def stats():
    yield from load("runtime_smoke", 3000)
    j = self.jobs
    w.mainTabs.setCurrentIndex(j.index)
    yield 400
    plan = j.estimate()
    print("estimate", plan)
    near(plan[1], 80)
    near(plan[2], 2**.5*100)
    assert plan[3] == 1 and 3 < plan[4] < 4
    yield from start(False)
    now = time.monotonic()
    yield from wait(idle)
    elapsed = time.monotonic()-now
    yield 400
    print("dry", elapsed, vars(j).get("elapsed"), j.rapid, j.feed, j.completed)
    assert not j.active and not j.live and not j.interrupted and j.completed == 1
    assert abs(j.elapsed-elapsed) < .4 and j.rapid > 1 and j.feed > 1
    yield from start()
    yield from wait(lambda: j.feed > .2)
    click(w.btn_abort)
    yield from wait(idle)
    yield 600
    assert j.live and j.interrupted and j.requested == j.ready == 1 and not j.completed
    assert j.values[-1].text() == "—"


def history():
    yield from load("runtime_smoke", 3000)
    yield from start(False)
    yield from wait(idle)
    yield 500
    yield from start()
    yield from wait(lambda: s.current_vel > 1 and pin("job-ready"))
    click(w.simReadyLoss)
    yield from wait(lambda: idle() and pin("status-fault"))
    yield 1250
    click(w.simReadyLoss)
    w.mainTabs.setCurrentIndex(self.jobs.index)
    yield 400
    history = self.history
    lines = history.view.toPlainText()
    print(lines)
    for text in ("Program loaded", "[SIM LIVE] Retraction confirmed", "Motion Ready lost", "Dry run completed", "Dry run started", "Torch enabled",
                 "PHC fault latched", "Machine enabled", "Program aborted", "Homing completed"):
        assert lines.count(text) == 1, text
    assert "SIM LIVE" in lines and "SIM DRY" in lines and "Retraction confirmed" in lines
    assert lines.count("CycleStart released") == lines.count("PHC cycle requested") == 2
    history.filter.setCurrentIndex(2)
    assert "Motion Ready lost" in history.view.toPlainText() and "INFO" not in history.view.toPlainText()
    history.filter.setCurrentIndex(0)
    capture("_jobs")


def recovery():
    from cut_jobs import shape_job
    from preflight import setup
    j = self.jobs
    w.simStartupDelay.setValue(.4)
    w.simRetractDelay.setValue(.3)
    yield from load("runtime_smoke", 3000)
    assert j.blocked() and not w.recovery.isEnabled()
    yield from mdi("G0 X100 Y100")
    job = shape_job("Bolt pattern", dict(x=100,y=100,hole=14,holes=3,pitch=60,kerf=1,
                                          lead_in=1,lead_out=1,angle=0,feed=1800), "G54")
    for case in ("pause", "error", "abort", "freecad", "last"):
        live = case in ("error", "abort")
        if case == "freecad":
            yield from load("../postprocessors/examples/freecad/freecad_leads", 2000)
            original = Path(s.file)
            target = 1
        else:
            original = Path(self._load_job(job, None))
            yield 650
            target = 3 if case == "last" else 2
        source = original.read_bytes()
        yield from start(live)
        yield from wait(lambda: j.requested == target and pin("job-ready") and s.current_vel > 1, 15)
        click({"pause": w.btn_pause, "error": w.simError, "abort": w.btn_abort,
               "last": w.btn_pause, "freecad": w.btn_pause}[case])
        yield from wait(lambda: idle() and not pin("status-cycle-active"))
        if case == "error":
            w.simError.setChecked(False)
        yield 650
        print("interrupted", case, j.completed, j.requested, j.blocked(), setup(s), s.gcodes)
        assert j.completed == target-1 and j.interrupted and not w.recovery.isEnabled()
        if live:
            yield from wait(w.torch.isEnabled)
            click(w.torch)
            yield from wait(lambda: pin("torch-enabled"))
        yield from wait(w.phcArm.isEnabled)
        click(w.phcArm)
        yield from wait(lambda: pin("status-armed"))
        yield 350
        if case == "last":
            assert "No whole contours" in j.blocked() and not w.recovery.isEnabled()
            j.recover()
            assert not j.pending and idle() and s.file == str(original)
            continue
        assert not j.blocked(), j.blocked()
        assert w.recovery.isEnabled()
        if case == "pause":
            original.write_text(job.program()+"(changed)")
            j.recover()
            assert not j.pending
            original.write_bytes(source)
            self._activate(self.profiles[0])
            assert j.blocked()
            self._select_none()
            w.nominalProgramFeed.setValue(1700)
            assert j.blocked()
            w.nominalProgramFeed.setValue(1800)
            yield from mdi("G55")
            assert j.blocked()
            yield from mdi("G54")
            yield 500
            old = self.check.limits
            self.check.limits = (0, 0, 5, 5)
            assert j.blocked()
            self.check.limits = old
            yield 350
            assert not j.blocked(), (j.blocked(), w.bounds.text())
        before, count, requests = s.actual_position[:2], pulses(), j.counts()[0]
        click(w.recovery)
        yield 750
        print("prepared", j.pending, w.bounds.text())
        assert s.file == j.pending and s.file != str(original) and self.check.valid(s.file)
        assert idle() and before == s.actual_position[:2] and pulses() == count and j.counts()[0] == requests
        assert pin("status-armed") and pin("torch-enabled") == live
        assert original.read_bytes() == source
        child = self.generated[s.file][0]
        assert child.first == target+1 and child.contours == j.job.contours[target:]
        assert child.program().count("M64 P0") == 1
        assert not w.recovery.isEnabled()
        if case == "pause":
            self._activate(self.profiles[0])
            yield 300
            assert not j.allowed()
            self._select_none()
            yield 350
            original.write_text("M2")
            assert not j.allowed(verify=True)
            original.write_bytes(source)
        yield from wait(w.btn_run.isEnabled)
        click(w.btn_run)
        yield from wait(lambda: j.requested == 1 and (pin("status-cycle-start") or pin("dry-cycle-start")))
        assert not pin("job-ready") and s.current_vel < .01
        rapid = next(line for line in child.program().splitlines() if line.startswith("G0 "))
        for v, goal in zip(s.actual_position, rapid.split()[1:]):
            near(v, float(goal[1:]))
        assert {170,210,400,490,540,610,900,911,940}.issubset(s.gcodes), s.gcodes
        near(pin("reference-velocity"), child.feed/60)
        yield from wait(lambda: pin("job-ready"))
        yield from wait(idle, 15)
        yield 500
        assert j.completed == 1 and not j.interrupted and pulses() - count == int(live)
        print("recovered", case, child.first, j.completed, pulses())


def dryfaults():
    yield from load("runtime_smoke", 3000)
    yield from mdi("G0 X100 Y100")
    for case in ("pause", "error", "off", "estop", "communication", "isolation", "watchdog"):
        yield from start(False)
        yield from wait(lambda: pin("dry-ready") and s.current_vel > 1)
        if case == "watchdog":
            self.refresh_timer.stop()
            yield 1850
            self.refresh_timer.start()
        elif case in ("communication", "isolation"):
            sig = "phc-communication-fault" if case == "communication" else "dry-isolated"
            subprocess.run(["halcmd", "sets", sig, str(int(case == "communication"))], check=True)
        else:
            click({"pause":w.btn_pause,"error":w.simError,"off":w.btn_machine,"estop":w.btn_estop}[case])
        yield from wait(lambda: idle() and pin("status-fault"))
        yield 350
        assert not pin("status-armed") and not pin("torch-enabled")
        assert not pulses() and not pulses(3)
        print("status at stop", s.actual_position[:2], hal.get_value("motion.eoffset-active"),
              hal.get_value("motion.eoffset-limited"))
        print("dry stop", case, pulses(), pulses(3), pin("status-interlock"))
        if case in ("communication", "isolation"):
            subprocess.run(["halcmd", "sets", sig, str(int(case == "isolation"))], check=True)
        elif case in ("off","estop"):
            assert not pin("status-interlock")
            if case == "estop":
                click(w.btn_estop_reset)
                yield 400
            click(w.btn_machine)
        elif case == "error":
            assert pin("status-interlock")
            click(w.simError)
        yield 250
        s.poll()
        print("before reset", s.actual_position[:2], hal.get_value("motion.eoffset-active"),
              hal.get_value("motion.eoffset-limited"))
        assert not hal.get_value("motion.eoffset-active") and not any(
            hal.get_value("axis."+axis+".eoffset") for axis in "xy")
        yield 700
        if pin("status-recovery-required"):
            click(w.clearanceAck)
            yield 400
        if not all(s.homed[:2]):
            click(w.btn_home)
            yield 1100
        assert idle() and not pin("status-armed") and not pin("status-cycle-start")


def camabort():
    # Force the interpreter branch ahead of the independent HAL timer.
    # Only the disposable test copy uses shortened waits.
    src = Path("postprocessors/examples/fusion360/mock_multi.ngc").read_text()
    for event, old in (("Ready", "Q30"), ("Retract", "Q10")):
        Path("nc_files/short" + event + ".ngc").write_text(src.replace(old, "Q0.2"))
        yield from load("short" + event, 2000)
        w.simStartupDelay.setValue(1)
        w.simRetractDelay.setValue(1)
        base = self.jobs.counts()
        yield from start()
        yield from wait(idle)
        yield 1400
        print("M66", event, s.actual_position[:2], w.errorLog.toPlainText()[-450:])
        assert (event + " timeout") in w.errorLog.toPlainText()
        assert self.jobs.counts()[0] == base[0]+1 and not pin("status-cycle-start")
        near(s.actual_position[0],35)
        near(s.actual_position[1],20)
        assert not pin("status-armed") and not w.recovery.isEnabled()
        if pin("status-recovery-required"):
            click(w.clearanceAck)
            yield 500


def freecad():
    # Native FreeCAD Profile plus 49 copies. Count real simulated output edges.
    yield from load("../postprocessors/examples/freecad/freecad_10x5", 2000)
    assert self.check.valid(s.file, verify=True), self.check.problem
    plan = self.jobs.estimate()
    assert plan[3] == 100
    for value, target in zip(plan[0], (9.25, 9.25, 464.75, 134.75)):
        near(value, target)
    print("FreeCAD preview", plan[:4])
    w.simStartupDelay.setValue(.15)
    w.simRetractDelay.setValue(.15)
    before = pulses()
    yield from start()
    j = self.jobs
    for total in range(10, 101, 10):
        yield from wait(lambda: j.completed >= total or idle(), 55)
        if total < 100:
            assert j.completed >= total
            print("FreeCAD completed", j.completed, s.actual_position[:2], pulses()-before)
    yield from wait(idle)
    yield 500
    assert j.requested == j.ready == j.returned == j.completed == 100
    assert pulses() - before == 100 and not j.interrupted and not pin("status-fault")
    near(s.actual_position[0], 447.004155)
    near(s.actual_position[1], 134.75)
    print("FreeCAD completed", j.completed, s.actual_position[:2], pulses()-before)


def camduplicates():
    # Native 2 x 2 SheetCam array. Each duplicate has a bore and a profile.
    yield from load("../postprocessors/examples/sheetcam/sheetcam_7_duplicates", 2000)
    w.simStartupDelay.setValue(.3)
    w.simRetractDelay.setValue(.3)
    before = pulses()
    yield from start()
    yield from wait(idle, 55)
    yield 500
    j = self.jobs
    assert j.requested == j.ready == j.returned == j.completed == 8
    assert pulses() - before == 8 and not j.interrupted
    near(s.actual_position[0], 96.75)
    near(s.actual_position[1], 30)
    print("SheetCam duplicates", j.completed, s.actual_position[:2])


def campreview():
    for file in sorted(Path("postprocessors/examples").glob("*/*.ngc")):
        yield from load("../"+str(file.with_suffix("")), 2000)
        assert self.check.valid(s.file,verify=True), (file,self.check.problem)
        plan = self.jobs.estimate()
        assert plan and plan[3] == file.read_text().count("M64 P0")
        print("CAM preview",file,plan[:4])
    for source, count, endpoint in (("sheetcam/sheetcam_7_kerf", 2, (51.39, 30.64)),
                                    ("fusion360/mock_mixed", 1, (70, 40))):
        yield from load("../postprocessors/examples/"+source, 2000)
        before = pulses()
        if count == 2:
            capture("_cam_preview")
        yield from trace_preview(True)
        yield 500
        assert self.jobs.completed == count and not self.jobs.interrupted
        assert pulses() - before == count
        for value, target in zip(s.actual_position, endpoint):
            near(value, target)
    ref = self.reference
    w.mainTabs.setCurrentIndex(ref.tab)
    original = s.file
    ref.open_link(QUrl("cam-postprocessors.md"))
    for post in ("freecad/mesa_v2_post.py", "sheetcam/mesa_v2.scpost", "fusion360/mesa_v2.cps"):
        ref.open_link(QUrl("../postprocessors/" + post))
        assert ref.source.toPlainText() == Path("postprocessors",post).read_text()
        assert idle() and s.file == original


def cam():
    root = "../postprocessors/examples/"
    w.simStartupDelay.setValue(.35)
    w.simRetractDelay.setValue(.3)
    yield from load(root+"sheetcam/sheetcam_7_multi", 2000)
    yield from mdi("G0 X10 Y10")
    yield from touch(w.zeroXY, 0, 0)
    yield from wait(lambda: self.check.valid(s.file))
    assert w.frameButton.isEnabled()
    self._frame(2400)
    yield from wait(lambda: s.current_vel > 0)
    yield from wait(lambda: idle() and self.frame_mode is None, 14)
    near(s.actual_position[0],20)
    near(s.actual_position[1],20)
    assert pulses()==0
    for source,end in (("sheetcam/sheetcam_7_multi",(40,40)), ("fusion360/mock_multi",(20,20))):
        yield from load(root+source, 2000)
        j = self.jobs
        box, length, _, cycles, _ = j.estimate()
        print("Preview", source, box, length, cycles)
        for observed, expected in zip(box,(20,20,60,40)):
            near(observed,expected)
        assert abs(length-120-10*math.pi)<.2 and cycles==2
        for live in (False,True):
            before = pulses()
            yield from start(live)
            yield from wait(lambda: pin("job-ready") and s.current_vel>1)
            yield from wait(idle,15)
            yield 450
            print("Completed",source,live,j.requested,j.ready,j.returned,j.completed,s.actual_position[:2])
            assert j.requested == j.ready == j.returned == j.completed == 2
            assert not j.interrupted and not pin("status-cycle-start") and pin("status-interlock")
            assert pulses()-before == (2 if live else 0)
            assert j.blocked() and not w.recovery.isEnabled()
            near(s.actual_position[0],end[0])
            near(s.actual_position[1],end[1])
    yield from load(root+"sheetcam/mock_straight",2000)
    profile = dict(self.profiles[0], id="TEST",cutting_velocity_mm_min=1500)
    self.profiles.append(profile)
    self._activate(profile)
    yield 400
    near(s.feedrate,.75)
    near(pin("reference-velocity"),25)
    yield from start()
    yield from wait(lambda: abs(s.current_vel-25)<.01 and not pin("status-auto-corner-hold"))
    w.feedOverride.setValue(60)
    yield from wait(lambda: abs(s.current_vel-20)<.01 and pin("status-auto-corner-hold"))
    near(pin("reference-velocity"),25)
    w.feedOverride.setValue(75)
    yield from wait(lambda: abs(s.current_vel-25)<.01 and not pin("status-auto-corner-hold"))
    yield from wait(lambda: abs(s.current_vel-12.5)<.01 and pin("status-auto-corner-hold"),14)
    print("CAM preset, manual override and hold",s.feedrate,s.current_vel,pin("reference-velocity"))
    yield from wait(idle,22)
    yield from mdi("G52 X5900")
    yield 500
    assert not w.frameButton.isEnabled() and not w.btn_run.isEnabled()
    assert self.check.problem.startswith("OUT OF BOUNDS"), self.check.problem


def themes():
    """Switch styles with a real QtVCP preview and a loaded, idle job."""
    from mesa_themes import THEMES
    ui = self.touch_ui
    yield from load("complex_cutting", 2100)
    w.zoomIn.click()
    yield 350
    w.mdiLine.setText("G1 X5.25")
    editor = w.gcodeEditor
    editor.setCursorPosition(3, 0)

    def state():
        s.poll()
        return (s.file, s.task_state, s.task_mode, s.actual_position[:2], s.feedrate,
                s.rapidrate, s.motion_line, editor.getCursorPosition(), editor.text(),
                w.graphics.get_zoom_distance(), w.droX.text(), w.droY.text(), w.mdiLine.text(),
                pin("status-interlock"), pin("status-armed"), pin("status-cycle-start"),
                pin("torch-enabled"), pin("request-count"), pin("reference-velocity"))

    before = state()
    assert not any(before[-4:-1])
    original = w.styleSheet()
    w.mainTabs.setCurrentIndex(ui.settings_tab)
    for code in ("en", "nb_NO"):
        ui.language.combo.setCurrentIndex(ui.language.combo.findData(code))
        for key, palette in THEMES.items():
            ui.theme.setCurrentIndex(ui.theme.findData(key))
            yield 120
            assert ui.theme.currentData() == key and w.mainTabs.currentIndex() == ui.settings_tab
            assert w.leftPages.currentWidget() is w.centerPanel and w.rightPages.currentIndex() == ui.settings_tab
            assert state() == before, key
            assert editor.styleColorBackground.name() == "#000000"
            assert editor.styleColorMarginText.name() == palette.cut.lower(), key
            if code == "nb_NO" and key == "industrial_light":
                capture("_settings_nb")
            if code == "en" and key == "graphite_blue":
                capture("_settings_en")
                w.mainTabs.setCurrentIndex(0)
                yield 200
                capture("_graphite")
                w.mainTabs.setCurrentIndex(ui.settings_tab)
    ui.theme.setCurrentIndex(ui.theme.findData("original_yellow"))
    ui.language.combo.setCurrentIndex(0)
    w.mainTabs.setCurrentIndex(0)
    yield 250
    assert state() == before and original == w.styleSheet()
    assert editor.styleColorMarginText.name() == "#ffee06"


def run():
    yield 1350
    assert not w.zeroXY.isEnabled()
    click(w.btn_estop_reset)
    yield 400
    click(w.btn_machine)
    yield 500
    assert not w.zeroXY.isEnabled()
    click(w.btn_home)
    yield from wait(lambda: all(s.homed[:2]) and w.zeroXY.isEnabled())
    suite = os.environ["MESAV2_SUITE"]
    suites = {fn.__name__: fn for fn in (themes, freecad, camduplicates, campreview, cam, camfaults, camabort, dryfaults, recovery, history, stats, shapes, single,
                                         framing, torch, boundaries, controls, limits, examples, faults)}
    yield from suites[suite]()
    print("PASS", suite)
    Path("pass").touch()


checks = run()


def step():
    try:
        QTimer.singleShot(next(checks), step)
        return
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
        print(w.errorLog.toPlainText())
    w.btn_estop.click()
    QTimer.singleShot(500, w.close)


step()
