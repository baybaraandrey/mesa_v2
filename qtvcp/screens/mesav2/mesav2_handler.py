"""Mesa V2 QtVCP screen.

The handler owns presentation, operator commands, JSON material storage, and
non-real-time HAL pins only. All cutting sequence and protection logic lives in
hal/phc.hal.
"""

import json
import os
import re
import tempfile
import time
import subprocess
from collections import deque
from pathlib import Path

import hal
import linuxcnc
from PyQt5 import QtCore, QtGui, QtWidgets
from language import ROLE, put, tr
from qtvcp.core import Action, Info, Status
from preflight import Preflight, setup, violations, digest
from cut_jobs import line_job, machine_point
from cut_forms import single_dialog, Conversation
from event_history import History
from job_info import Jobs
from mesa_reference import Reference
from mdi_entry import Entry
from touch_mode import TouchMode, file_name


STATUS = Status()
ACTION = Action()
INFO = Info()
PROJECT_ROOT = Path(__file__).resolve().parents[3]


PROFILE_FIELDS = (
    ("id", "ID", "text"),
    ("name", "Name", "text"),
    ("material", "Material", "text"),
    ("thickness_mm", "Thickness (mm)", "number"),
    ("cutting_velocity_mm_min", "Cutting velocity (mm/min)", "number"),
    ("kerf_width_mm", "Kerf width (mm)", "number"),
    ("recommended_current_a", "Recommended current (A)", "number"),
    ("recommended_arc_voltage_v", "Recommended arc voltage (V)", "number"),
    ("recommended_pierce_height_mm", "Recommended pierce height (mm)", "number"),
    ("recommended_cut_height_mm", "Recommended cut height (mm)", "number"),
    ("recommended_pierce_delay_s", "Recommended pierce delay (s)", "number"),
    ("notes", "Notes", "notes"),
)


class MaterialDialog(QtWidgets.QDialog):
    def __init__(self, values=None, parent=None):
        super().__init__(parent)
        values = values or {}
        self.setWindowTitle("Mesa V2 material profile")
        self.setMinimumWidth(560)
        touch = parent is not None and parent.property("touchMode")
        if touch:
            box = QtWidgets.QVBoxLayout(self)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            fields = QtWidgets.QWidget()
            scroll.setWidget(fields)
            box.addWidget(scroll)
            self.resize(570, 575)
        form = QtWidgets.QFormLayout(fields if touch else self)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        self.controls = {}
        for key, label, kind in PROFILE_FIELDS:
            if kind == "number":
                control = QtWidgets.QDoubleSpinBox()
                control.setRange(0.0, 100000.0)
                control.setDecimals(3)
                control.setValue(float(values.get(key, 0.0)))
            elif kind == "notes":
                control = QtWidgets.QPlainTextEdit(str(values.get(key, "")))
                control.setMaximumHeight(80)
            else:
                control = QtWidgets.QLineEdit(str(values.get(key, "")))
            self.controls[key] = control
            form.addRow(label, control)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        if touch:
            box.addWidget(buttons)
        else:
            form.addRow(buttons)

    def result_profile(self):
        result = {}
        for key, _, kind in PROFILE_FIELDS:
            control = self.controls[key]
            if kind == "number":
                result[key] = control.value()
            elif kind == "notes":
                result[key] = control.toPlainText().strip()
            else:
                result[key] = control.text().strip()
        return result


class _ScreenEvents(QtCore.QObject):
    # QtVCP exports public handler methods onto the main window. Keep QObject
    # here so its event() and findChildren() cannot replace the window's.
    def __init__(self, handler):
        super().__init__(handler.w)
        self.handler = handler

    def eventFilter(self, watched, event):
        if watched in (self.handler.w.fileNameLabel, self.handler.w.previewMaterial):
            if event.type() == QtCore.QEvent.Resize and watched.toolTip():
                watched.setText(watched.fontMetrics().elidedText(
                    watched.toolTip(), QtCore.Qt.ElideMiddle, watched.contentsRect().width()))
            return False
        if event.type() in (
            QtCore.QEvent.TouchCancel, QtCore.QEvent.WindowDeactivate,
            QtCore.QEvent.Hide, QtCore.QEvent.Close,
        ):
            self.handler._stop_all_jogs()
        return False


class HandlerClass:
    INPUT_PINS = (
        "torch-enabled", "dry-permission", "dry-cycle-start", "dry-ready", "dry-retracted",
        "job-ready", "phc-retract-confirmed", "phc-cycle-start-request", "phc-startup-timeout",
        "live-job", "error-seen", "comm-seen", "pause-seen", "start-rejected", "mode-trip-seen", "invalid-feed-seen",
        "phc-retract-timeout", "phc-ready-loss", "gui-alive",
        "status-cycle-start", "status-corner-hold", "status-interlock",
        "status-motion-ready", "status-error", "status-retract-complete",
        "status-cut-permitted", "status-fault", "status-retraction-pending",
        "status-recovery-required", "status-auto-corner-hold",
        "status-cycle-active", "status-armed",
        "sim-status-ready", "sim-status-error", "sim-status-retract",
        "sim-status-cycle-start", "sim-status-interlock",
    )
    FLOAT_INPUT_PINS = ("status-current-velocity",)
    OUTPUT_PINS = (
        "torch-request", "torch-disable", "gui-heartbeat", "disarm-request",
        "phc-arm", "clearance-ack", "manual-corner-hold", "sim-error",
        "sim-ready-loss", "sim-missing-ready", "sim-missing-retract",
        "sim-stuck-ready", "sim-stuck-retract",
    )
    FLOAT_OUTPUT_PINS = ("reference-velocity", "sim-startup-delay", "sim-retract-delay")

    def __init__(self, halcomp, widgets, paths):
        self.h = halcomp
        self.w = widgets
        self.events = _ScreenEvents(self)
        self.paths = paths
        self.h.comp.setprefix("mesav2")
        machine = (INFO.INI.find("EMC", "MACHINE") or "").lower()
        self.simulation = machine == "mesa_v2_simulation"
        self.material_file = PROJECT_ROOT / "materials" / (
            "profiles.json" if self.simulation else "machine_profiles.json")
        self.materials_writable = True
        self.touch = None
        self.notice_until = 0
        self.program_wcs = set()
        self.pins = {}
        for name in self.INPUT_PINS:
            self.pins[name] = self.h.newpin(name, hal.HAL_BIT, hal.HAL_IN)
        for name in ("request-count", "ready-count", "return-count"):
            self.pins[name] = self.h.newpin(name, hal.HAL_S32, hal.HAL_IN)
        for name in self.FLOAT_INPUT_PINS:
            self.pins[name] = self.h.newpin(name, hal.HAL_FLOAT, hal.HAL_IN)
        for name in self.OUTPUT_PINS:
            pin = self.h.newpin(name, hal.HAL_BIT, hal.HAL_OUT)
            pin.set(False)
            self.pins[name] = pin
        for name in self.FLOAT_OUTPUT_PINS:
            pin = self.h.newpin(name, hal.HAL_FLOAT, hal.HAL_OUT)
            # Publish the restored reference only after the controls are initialized.
            pin.set(0.0 if name == "reference-velocity" else 1.0)
            self.pins[name] = pin
        self.job_dir = tempfile.TemporaryDirectory(prefix="mesav2-jobs-")
        self.generated = {}
        self.loaded_program = ""
        self.active_profile_id = None
        self.profiles = []
        self.jogging = set()
        self.error_channel = linuxcnc.error_channel()
        self._last_error = ""

    def initialized__(self):
        print("Mesa V2 QtVCP handler initialized")
        self._connect_controls()
        self._configure_screen()
        self.touch_ui = TouchMode(self)
        self._load_profiles()
        self._apply_reference_velocity()
        STATUS.connect("file-loaded", self._file_loaded)
        STATUS.connect("error", lambda _status, kind, text: self._message(f"{kind}: {text}"))
        STATUS.connect("state-off", lambda *_: self._stop_all_jogs())
        STATUS.connect("state-estop", lambda *_: self._stop_all_jogs())
        QtWidgets.QApplication.instance().applicationStateChanged.connect(
            self._application_state_changed
        )
        self.refresh_timer = QtCore.QTimer(self.w)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self._refresh)
        self.refresh_timer.start()
        ACTION.SET_GRAPHICS_VIEW("z")
        test_size = os.environ.get("MESAV2_TEST_SIZE")
        if test_size:
            width, height = (int(value) for value in test_size.lower().split("x", 1))
            self.w.resize(width, height)
        elif not os.environ.get("MESAV2_TEST_WINDOW"):
            self.w.showMaximized()
        self._refresh()
        if os.environ.get("MESAV2_GEOMETRY_REPORT"):
            self.geometry_timer = QtCore.QTimer(self.w)
            self.geometry_timer.setSingleShot(True)
            self.geometry_timer.timeout.connect(self._run_geometry_regression)
            self.geometry_timer.start(1000)

    def before_loop__(self):
        # QtVCP reapplies its default QSS between initialized__ and the event loop.
        self.touch_ui.restyle()

    def closing_cleanup__(self):
        self.touch_ui.close()
        self._stop_all_jogs()
        for name in self.OUTPUT_PINS:
            self.pins[name].set(False)

        self.pins["torch-disable"].set(True)

        self.conversation.shutdown()
        self.history.close()

        # QtVCP may exit before Python runs TemporaryDirectory finalizers.
        if STATUS.stat.interp_state == linuxcnc.INTERP_IDLE:
            try:
                self.job_dir.cleanup()
            except OSError as exc:
                print("Temporary job cleanup failed", exc)

    def _connect_controls(self):
        w = self.w
        w.btn_estop.clicked.connect(lambda: ACTION.SET_ESTOP_STATE(True))
        w.btn_estop_reset.clicked.connect(lambda: ACTION.SET_ESTOP_STATE(False))
        w.btn_machine.clicked.connect(self._toggle_machine)
        w.btn_home.clicked.connect(lambda: ACTION.SET_MACHINE_HOMING(-1))
        w.btn_load.clicked.connect(self._load_program)
        w.btn_run.clicked.connect(self._run_program)
        w.btn_pause.clicked.connect(lambda: ACTION.cmd.auto(linuxcnc.AUTO_PAUSE))
        w.btn_abort.clicked.connect(self._abort)
        for widget, joint, direction in (
            (w.jogXMinus, 0, -1), (w.jogXPlus, 0, 1),
            (w.jogYMinus, 1, -1), (w.jogYPlus, 1, 1),
        ):
            widget.pressed.connect(lambda j=joint, d=direction: self._jog(j, d, True))
            widget.released.connect(lambda j=joint, d=direction: self._jog(j, d, False))
            widget.installEventFilter(self.events)
        for axes in ("X", "Y", "XY"):
            getattr(w, "zero" + axes).clicked.connect(lambda _, a=axes: self._touch_off(a))
        w.jogRate.valueChanged.connect(lambda value: ACTION.SET_JOG_RATE(float(value)))
        w.jogIncrement.currentIndexChanged.connect(self._set_jog_increment)
        w.feedOverride.valueChanged.connect(lambda value: ACTION.SET_FEED_RATE(float(value)))
        w.rapidOverride.valueChanged.connect(lambda value: ACTION.SET_RAPID_RATE(float(value)))
        w.viewTop.clicked.connect(lambda: ACTION.SET_GRAPHICS_VIEW("z"))
        w.zoomIn.clicked.connect(lambda: ACTION.SET_GRAPHICS_VIEW("zoom-in"))
        w.zoomOut.clicked.connect(lambda: ACTION.SET_GRAPHICS_VIEW("zoom-out"))
        w.viewFit.clicked.connect(self._fit_graphics)
        w.clearPlot.clicked.connect(lambda: ACTION.SET_GRAPHICS_VIEW("clear"))
        w.reloadProgram.clicked.connect(self._reload_program)
        w.phcArm.clicked.connect(lambda: self._pulse("disarm-request" if self._pin("status-armed") else "phc-arm"))
        w.clearanceAck.clicked.connect(lambda: self._pulse("clearance-ack"))
        w.manualCornerHold.toggled.connect(
            lambda state: self.pins["manual-corner-hold"].set(bool(state))
        )
        w.feedOverride.setMaximum(round(INFO.MAX_FEED_OVERRIDE))
        w.feedOverrideCaption.clicked.connect(lambda: ACTION.SET_FEED_RATE(100.0))
        self._configure_nominal_feed()
        w.materialAdd.clicked.connect(self._add_profile)
        w.materialEdit.clicked.connect(self._edit_profile)
        w.materialDelete.clicked.connect(self._delete_profile)
        w.materialSelect.clicked.connect(self._select_profile)
        w.materialNone.clicked.connect(self._select_none)
        w.materialsTable.itemSelectionChanged.connect(self._show_selected_profile)
        w.simStartupDelay.valueChanged.connect(
            lambda value: self.pins["sim-startup-delay"].set(float(value))
        )
        w.simRetractDelay.valueChanged.connect(
            lambda value: self.pins["sim-retract-delay"].set(float(value))
        )
        for widget_name, pin_name in (
            ("simError", "sim-error"), ("simReadyLoss", "sim-ready-loss"),
            ("simMissingReady", "sim-missing-ready"),
            ("simMissingRetract", "sim-missing-retract"),
            ("simStuckReady", "sim-stuck-ready"),
            ("simStuckRetract", "sim-stuck-retract"),
        ):
            getattr(w, widget_name).toggled.connect(
                lambda state, pin=pin_name: self.pins[pin].set(bool(state))
            )
        w.openHalshow.clicked.connect(lambda: self._launch_tool("halshow"))
        w.openHalscope.clicked.connect(lambda: self._launch_tool("halscope"))
        w.openHalmeter.clicked.connect(lambda: self._launch_tool("halmeter"))

    def _configure_screen(self):
        w = self.w
        w.jogIncrement.setItemData(0, w.jogIncrement.itemText(0), ROLE)
        w.modeBanner.setProperty("simulation", self.simulation)
        w.modeBanner.setProperty("machine", not self.simulation)
        w.modeBanner.setText("SIMULATION" if self.simulation else "NOT COMMISSIONED")
        # The machine column stays in place between the two page stacks.
        for title in ("MAIN", "MATERIALS", "DIAGNOSTICS"):
            w.mainTabs.addTab(title)
        if self.simulation:
            w.mainTabs.addTab("SIMULATION")
        else:
            w.leftPages.removeWidget(w.simulationTab)
            w.rightPages.removeWidget(w.simStatusFrame)
        self.preview_only = None
        self.conversation = Conversation(self)
        self.conversation_index = w.mainTabs.addTab("CONVERSATIONAL")
        w.leftPages.addWidget(self.conversation.canvas)
        w.rightPages.addWidget(self.conversation)
        self.jobs = Jobs(self, STATUS.stat, INFO.INI)
        self.history = History(self, PROJECT_ROOT, STATUS.stat)
        self.reference = Reference(w, PROJECT_ROOT)
        self.mdi = Entry(w, INFO.MDI_HISTORY_PATH, self._dispatch_mdi, self._message,
                         lambda: self.reference.open_page("operator-manual.md"))
        w.mainTabs.currentChanged.connect(w.rightPages.setCurrentIndex)
        self.job_bar = QtWidgets.QHBoxLayout()
        w.centerLayout.addLayout(self.job_bar)
        w.torch = QtWidgets.QPushButton()
        w.torch.setObjectName("torch")
        w.torch.setFixedHeight(44)
        w.torch.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        w.torch.clicked.connect(self._toggle_torch)
        self.frame_feed = 1500
        self.frame_mode = None
        self.frame_visible = False
        w.frameButton = QtWidgets.QPushButton("FRAME")
        w.frameButton.setFixedHeight(44)
        w.frameButton.clicked.connect(self._frame_dialog)
        self.job_bar.addWidget(w.frameButton)
        w.graphics.user_plot = self._draw_frame
        w.singleCut = QtWidgets.QPushButton("SINGLE CUT")
        w.singleCut.setFixedHeight(44)
        w.singleCut.clicked.connect(self._single_dialog)
        self.job_bar.addWidget(w.singleCut)
        w.recovery = QtWidgets.QPushButton("RECOVERY")
        w.recovery.setFixedHeight(44)
        w.recovery.clicked.connect(self.jobs.recover)
        self.job_bar.addWidget(w.recovery)
        for button in (w.frameButton, w.singleCut, w.recovery):
            button.setMinimumWidth(98)
        self.job_bar.addWidget(w.torch, 3)
        self.check = Preflight(w.graphics, STATUS.stat, INFO.INI)
        w.bounds = QtWidgets.QLabel()
        w.bounds.setFixedHeight(23)
        w.bounds.setAlignment(QtCore.Qt.AlignCenter)
        w.bounds.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        w.centerLayout.addWidget(w.bounds)
        w.graphics.use_relative = False  # Machine coordinates here, work coordinates in DRO.
        w.graphics.grid_size = 50 / 25.4  # QtVCP grid spacing is in inches.
        w.graphics.set_alpha_mode(True)
        w.graphics._font = "monospace 11"  # Set before QtVCP creates its GL font.
        w.jogRate.valueChanged.connect(w.jogRateValue.setNum)
        for label in (w.fileNameLabel, w.previewMaterial):
            label.setTextFormat(QtCore.Qt.PlainText)
            label.installEventFilter(self.events)
        w.errorLog.setMaximumBlockCount(1000)
        self._diagnostic_messages = deque(maxlen=1000)
        w.faultMessage.setTextFormat(QtCore.Qt.PlainText)
        w.activeMaterial.setTextFormat(QtCore.Qt.PlainText)
        self._set_jog_icons()
        w.materialsTable.setAlternatingRowColors(True)
        header = w.materialsTable.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        w.materialsTable.verticalHeader().setVisible(False)
        w.jogRate.setValue(1500)
        ACTION.SET_JOG_RATE(1500.0)
        self._set_jog_increment(0)
        self.pins["sim-startup-delay"].set(w.simStartupDelay.value())
        self.pins["sim-retract-delay"].set(w.simRetractDelay.value())
        for name in ("fileNameLabel", "faultMessage", "activeMaterial", "actualFeedValue",
                     "programFeedValue", "nominalVelocity", "trajectoryVelocity", "velocityPercent"):
            widget = getattr(w, name)
            widget.setSizePolicy(QtWidgets.QSizePolicy.Ignored, widget.sizePolicy().verticalPolicy())

    def _set_jog_icons(self, color="#ffee06"):
        # Use the installed QtPlasmaC artwork, retaining the XY text as fallback.
        images = Path(self.paths.IMAGEDIR) / "qtplasmac" / "images"
        for axis in ("X", "Y"):
            for direction in ("Minus", "Plus"):
                button = getattr(self.w, f"jog{axis}{direction}")
                svg = images / f"jog_{axis.lower()}_{direction.lower()}.svg"
                pixmap = QtGui.QIcon(str(svg)).pixmap(button.iconSize())
                if pixmap.isNull():
                    continue
                painter = QtGui.QPainter(pixmap)
                painter.setCompositionMode(QtGui.QPainter.CompositionMode_SourceIn)
                painter.fillRect(pixmap.rect(), QtGui.QColor(color))
                painter.end()
                button.setIcon(QtGui.QIcon(pixmap))
                button.setText("")

    def _set_header(self, label, text):
        put(label, text, "elided", raw=label is self.w.fileNameLabel and bool(self.loaded_program))

    def _application_state_changed(self, state):
        if state != QtCore.Qt.ApplicationActive:
            self._stop_all_jogs()

    def _can_prepare(self):
        return self._can_touch() and not self._pin("status-armed") and not self._pin("phc-cycle-start-request")

    def _single_dialog(self):
        STATUS.stat.poll()
        if not self._can_prepare():
            return
        start = STATUS.get_position()[1][:2]
        args = single_dialog(self, start)
        if args:
            STATUS.stat.poll()
            try:
                if start != STATUS.get_position()[1][:2]:
                    raise ValueError("Position changed — verify start again")
                self._single(*args)
            except ValueError as exc:
                QtWidgets.QMessageBox.warning(self.w, "Single Cut", str(exc))

    def _single(self, direction, length, feed, profile=None):
        stat = STATUS.stat
        stat.poll()
        job, end = line_job(STATUS.get_position()[1][:2], direction, length, feed,
                            self._coordinate_name(stat.g5x_index))
        point = machine_point(end, stat)
        error = violations(point * 2, self.check.limits)
        if error:
            raise ValueError(error)
        self._load_job(job, profile)

    def _dispatch_mdi(self, text):
        stat = STATUS.stat
        try:
            stat.poll()
            if (stat.task_state != linuxcnc.STATE_ON or not stat.joints
                    or not all(stat.homed[:stat.joints]) or self.touch or not self._stationary()):
                self._message("MDI unavailable • machine must be on, homed and idle")
                return False
            if ACTION.CALL_MDI(text + "\n") == -1:
                self._message("MDI rejected by QtVCP")
                return False
        except (linuxcnc.error, ValueError) as exc:
            self._message("MDI rejected • " + str(exc))
            return False
        if "g10" in text.lower():
            try:
                linuxcnc.command().task_plan_synch()
                ACTION.RELOAD_DISPLAY()
            except linuxcnc.error as exc:
                self._message("MDI sent • preview refresh failed • " + str(exc))
        return True

    def _load_job(self, job, profile):
        if job.name == "Recovery":
            reason = self.jobs.blocked()
            if reason:
                raise ValueError(reason)
        elif not self._can_prepare():
            raise ValueError("Stop, home, resolve faults and disarm before preparing a job")
        try:
            path = Path(self.job_dir.name) / f"{job.name}_{len(self.generated)+1}.ngc"
            path.write_text(job.program())
            self.generated[str(path)] = (job, profile, digest(path))
            ACTION.OPEN_PROGRAM(str(path))
            return str(path)
        except (OSError, linuxcnc.error) as exc:
            raise ValueError(str(exc)) from exc

    def _can_frame(self):
        return (self.preview_only != self.loaded_program and self.simulation and self.frame_mode is None and self._can_touch()
                and not self._pin("torch-enabled") and not self._pin("status-armed")
                and self._pin("dry-permission") and self._pin("gui-alive")
                and not self._pin("phc-cycle-start-request") and STATUS.stat.feedrate > 0
                and self.check.valid(self.loaded_program))

    def _draw_frame(self):
        if not self.frame_visible or not self.check.box:
            return
        from OpenGL import GL
        x, y, xx, yy = (v / 25.4 for v in self.check.box)
        GL.glPushAttrib(GL.GL_CURRENT_BIT | GL.GL_LINE_BIT | GL.GL_ENABLE_BIT)
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glColor3f(1, .75, .05)
        GL.glBegin(GL.GL_LINE_LOOP)
        for point in ((x, y), (xx, y), (xx, yy), (x, yy)):
            GL.glVertex3f(*point, 0)
        GL.glEnd()
        GL.glPopAttrib()

    def _frame_dialog(self):
        if not self._can_frame():
            return
        box = self.check.box
        self.frame_visible = True
        self.w.graphics.update()
        speed, ok = QtWidgets.QInputDialog.getInt(
            self.w, "FRAME • simulation only",
            f"Check clearance and approach to X{box[0]:.2f} Y{box[1]:.2f}.\n"
            f"Opposite corner X{box[2]:.2f} Y{box[3]:.2f}.\nOK moves XY. Feed (mm/min)",
            self.frame_feed, 1, 6000)
        self.frame_visible = False
        self.w.graphics.update()
        if ok and box == self.check.box:
            self._frame(speed)

    def _frame(self, speed):
        STATUS.stat.poll()
        if not (self._can_frame() and 0 < speed <= 6000
                and self.check.valid(self.loaded_program, verify=True)):
            self._message("Frame blocked — check bounds, clearance, isolation and disarm")
            return
        self.frame_feed = speed
        self.frame_mode = STATUS.stat.task_mode
        self.frame_visible = True
        args = " ".join(f"[{v:.9f}]" for v in (*self.check.box, speed))
        if ACTION.CALL_MDI("O<mesa_frame> call " + args) == -1:
            self.frame_mode = None
            self.frame_visible = False
            self._message("Framing refused")
        self.frame_serial = ACTION.cmd.serial
        self.w.btn_abort.setEnabled(True)

    def _finish_frame(self, stat):
        if stat.task_state == linuxcnc.STATE_ON:
            if stat.interp_state != linuxcnc.INTERP_IDLE or not stat.inpos:
                return
            if stat.echo_serial_number == self.frame_serial and stat.state == linuxcnc.RCS_EXEC:
                return
            if stat.state != linuxcnc.RCS_DONE or stat.echo_serial_number != self.frame_serial:
                self._message("Frame interrupted — check position and modal state")
            ACTION.ensure_mode(self.frame_mode)
        self.frame_mode = None
        self.frame_visible = False
        self.w.graphics.update()

    def _toggle_torch(self):
        if self._pin("torch-enabled"):
            self._pulse("torch-disable")
        elif self._materials_idle() and self._stationary() and not self._pin("status-armed"):
            self._pulse("torch-request")

    def _toggle_machine(self):
        STATUS.stat.poll()
        ACTION.SET_MACHINE_STATE(int(STATUS.stat.task_state) != linuxcnc.STATE_ON)

    def _load_program(self):
        STATUS.stat.poll()
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            self._message("Cannot load a program while the interpreter is active")
            return
        filename, _ = file_name(
            self.w, "Load G-code", str(PROJECT_ROOT / "nc_files"), "G-code (*.ngc *.nc *.tap);;All files (*)"
        )
        if filename and self._materials_idle():
            ACTION.OPEN_PROGRAM(filename)

    def _file_loaded(self, _status, filename):
        self._synchronize_loaded_program(filename, native_event=True)

    def _synchronize_loaded_program(self, filename, native_event=False):
        filename = filename or ""
        if filename == self.loaded_program and not native_event:
            return
        generated = self.generated.get(filename)
        recovery = generated and generated[0].name == "Recovery"
        if filename and filename != self.loaded_program and not recovery and self._materials_idle():
            # A generated job supplies its own F without changing the operator's preference.
            with QtCore.QSignalBlocker(self.w.nominalProgramFeed):
                self.w.nominalProgramFeed.setValue(generated[0].feed if generated else self.last_nominal)
            self._select_none()
            self.notice_until = 0
            if generated and generated[1]:
                profile = generated[1]
                selected = next((p for p in self.profiles if p["id"] == profile), None)
                if selected:
                    self._activate(selected)
        self.loaded_program = filename
        if filename and native_event:
            self.history.record("Program loaded " + Path(filename).name)
        self.program_wcs.clear()
        self._set_header(self.w.fileNameLabel, Path(filename).name if filename else "NO PROGRAM LOADED")
        if not filename:
            return
        # Native widgets already subscribe to file-loaded. Only handle a
        # restored file if we missed its startup event.
        if not native_event and self.w.graphics._reload_filename != filename:
            self.w.gcodeEditor.load_program(None, filename)
            self.w.graphics.load_program(None, filename)
        # Advisory only. A preview's final WCS can just be M2 restoring G54.
        text = re.sub(r"[(][^)]*[)]|;[^\n]*", "", self.w.gcodeEditor.text().upper())
        self.program_wcs = set(re.findall(r"G5[4-9](?:[.][123])?(?![0-9.])", text))

    def _abort(self):
        ACTION.ABORT()
        self.jobs.interrupt()

    def _run_program(self):
        STATUS.stat.poll()
        if (not self.loaded_program or not self._stationary() or not self._pin("status-cut-permitted")
                or self.touch or STATUS.stat.paused):
            self._message("Run requires a loaded program, idle machine and cutting permission")
            return
        if self._pin("status-fault") or self._pin("status-recovery-required"):
            self._message("PHC fault/recovery blocks automatic execution")
            return
        if self.preview_only == self.loaded_program or not self.check.valid(self.loaded_program, verify=True):
            self._message("Check program limits and reload before Run")
            return
        if not self.jobs.allowed(verify=True):
            self._message("Recovery invalid — verify original, setup, profile and clearance")
            return
        ACTION.SET_AUTO_MODE()
        self.jobs.start()
        ACTION.RUN(0)

    def _reload_program(self):
        if self.loaded_program and self._materials_idle():
            ACTION.OPEN_PROGRAM(self.loaded_program)

    def _fit_graphics(self):
        ACTION.SET_GRAPHICS_VIEW("z")
        try:
            self.w.graphics.set_current_view()
        except AttributeError:
            pass

    def _stationary(self):
        stat = STATUS.stat
        return (self.frame_mode is None and stat.interp_state == linuxcnc.INTERP_IDLE and not stat.paused and stat.inpos
                and not stat.queue and not self.jogging and abs(stat.current_vel) < 1e-6
                and all(abs(j["velocity"]) < 1e-6 and not j["homing"] for j in stat.joint[:2])
                and not self._pin("status-cycle-active") and not self._pin("status-recovery-required"))

    def _can_touch(self):
        stat = STATUS.stat
        return (not self.touch and stat.task_state == linuxcnc.STATE_ON and all(stat.homed[:2])
                and self._stationary() and self._pin("status-interlock")
                and not any(stat.limit[:2]) and not self._pin("status-fault")
                and not self._pin("status-error") and not self._pin("status-cycle-start")
                and not self._pin("status-retraction-pending") and not any(stat.tool_offset[:2]))

    def _touch_off(self, axes):
        stat = STATUS.stat
        stat.poll()
        if not self._can_touch():
            self._message("Touch Off blocked — check homing, idle state, clearance and offsets")
            return
        mode = stat.task_mode
        try:
            # Same native command as SET_AXIS_ORIGIN, with one XY transaction
            # and a checked, asynchronous completion instead of an unchecked wait.
            if ACTION.CALL_MDI("G10 L20 P0 " + " ".join(a + "0" for a in axes)) == -1:
                self._message("LinuxCNC refused Touch Off")
                return
            self.touch = (axes, mode, ACTION.cmd.serial, time.monotonic() + 5)
        except linuxcnc.error as exc:
            self._message(f"Touch Off failed — {exc}")

    def _finish_touch(self):
        axes, mode, serial, deadline = self.touch
        stat = STATUS.stat
        if stat.task_state != linuxcnc.STATE_ON:
            self.touch = None
            self._message("Touch Off interrupted — verify work coordinates")
            return
        if (stat.echo_serial_number != serial or stat.state == linuxcnc.RCS_EXEC
                or stat.interp_state != linuxcnc.INTERP_IDLE):
            if time.monotonic() < deadline:
                return
            self.touch = None
            if stat.task_mode == linuxcnc.MODE_MDI and stat.interp_state != linuxcnc.INTERP_IDLE:
                ACTION.ABORT()
            elif self._stationary():
                ACTION.ensure_mode(mode)
            self._message("Touch Off timed out — verify mode and work coordinates")
            return
        ok = stat.state == linuxcnc.RCS_DONE and all(
            abs(STATUS.get_position()[1]["XY".index(a)]) < 0.001 for a in axes)
        self.touch = None
        # Leaving MDI synchronizes the parameter file used by the QtVCP
        # preview interpreter. Reload preserves the native camera and file.
        try:
            ACTION.ensure_mode(linuxcnc.MODE_MANUAL if mode == linuxcnc.MODE_MDI else mode)
            if self.loaded_program and Path(self.loaded_program).is_file():
                graphics = self.w.graphics
                zoom = graphics.get_zoom_distance()
                angles = graphics.get_viewangle()
                ACTION.RELOAD_DISPLAY()
                graphics.set_current_view()
                graphics.set_zoom_distance(zoom)
                graphics.set_viewangle(*angles)
                graphics.update()
            elif self.loaded_program:
                self._message("Preview unavailable — loaded file missing on disk")
            if mode == linuxcnc.MODE_MDI:
                ACTION.ensure_mode(mode)
            stat.poll()
            ok = ok and stat.task_mode == mode
        except linuxcnc.error as exc:
            self._message(f"Touch Off mode change failed — {exc}")
            return
        if not ok:
            self._message("Touch Off failed — verify mode, work offsets and Diagnostics")

    def _jog(self, joint, direction, pressed):
        STATUS.stat.poll()
        if not pressed:
            if joint in self.jogging:
                ACTION.STOP_JOG(joint)
                self.jogging.discard(joint)
            return
        if (int(STATUS.stat.task_state) != linuxcnc.STATE_ON or self.touch
                or self._pin("status-cycle-active") or self._pin("status-recovery-required")):
            return
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            return
        ACTION.SET_MANUAL_MODE()
        distance = (0.0, 10.0, 1.0, 0.1, 0.01)[self.w.jogIncrement.currentIndex()]
        ACTION.JOG(joint, direction, self.w.jogRate.value() / 60.0, distance)
        if not distance:
            self.jogging.add(joint)

    def _stop_all_jogs(self):
        try:
            STATUS.stat.poll()
            can_issue_stop = (
                int(STATUS.stat.task_state) == linuxcnc.STATE_ON
                and int(STATUS.stat.task_mode) == linuxcnc.MODE_MANUAL
            )
        except linuxcnc.error:
            can_issue_stop = False
        for joint in tuple(self.jogging):
            if can_issue_stop:
                try:
                    ACTION.JOG(joint, 0, 0, 0)
                except Exception:
                    pass
        self.jogging.clear()

    def _set_jog_increment(self, index):
        value = (0.0, 10.0, 1.0, 0.1, 0.01)[index]
        ACTION.SET_JOG_INCR(value, self.w.jogIncrement.itemData(index, ROLE) or self.w.jogIncrement.itemText(index))

    def _pulse(self, name):
        self.pins[name].set(True)
        QtCore.QTimer.singleShot(150, lambda: self.pins[name].set(False))

    def _pin(self, name):
        try:
            return self.pins[name].get()
        except Exception:
            return 0

    def _refresh(self):
        try:
            STATUS.stat.poll()
        except linuxcnc.error:
            self.jobs.job = None
            self.w.recovery.setEnabled(False)
            return
        stat = STATUS.stat
        if self.frame_mode is not None:
            self._finish_frame(stat)
        if self.touch:
            self._finish_touch()
        self.history.observe()
        self.jobs.tick()
        self.w.singleCut.setEnabled(self._can_prepare())
        self.w.frameButton.setEnabled(self._can_frame())
        self._synchronize_loaded_program(getattr(stat, "file", ""))
        machine_on = int(stat.task_state) == linuxcnc.STATE_ON
        idle = stat.interp_state == linuxcnc.INTERP_IDLE
        homed = int(stat.joints) > 0 and all(bool(stat.homed[j]) for j in range(int(stat.joints)))
        fault = bool(self._pin("status-fault"))
        recovery = bool(self._pin("status-recovery-required"))
        armed = bool(self._pin("status-armed"))
        self.pins["gui-heartbeat"].set(not self._pin("gui-heartbeat"))
        live = bool(self._pin("torch-enabled"))
        self.w.torch.setEnabled(live or (machine_on and self._stationary() and not self.touch
                                         and not armed and not self._pin("status-error")))
        mode = "DRY RUN" if self._pin("dry-permission") else "DRY LOCKED"
        if fault or recovery:
            mode = "CHECK PHC"
        put(self.w.torch, "TORCH ENABLED • CUT" if live else "TORCH DISABLED • " + mode)
        self._set_property(self.w.torch, "live", live)
        put(self.w.phcArm, "DISARM" if armed else "RESET / ARM")
        self._set_property(self.w.btn_machine, "machineOn", machine_on)
        self._set_property(self.w.btn_estop, "estopped", int(stat.task_state) == linuxcnc.STATE_ESTOP)
        stopped = self._stationary() and not self.touch
        self.w.btn_load.setEnabled(stopped)
        self.w.reloadProgram.setEnabled(stopped and bool(self.loaded_program))
        self.w.btn_home.setEnabled(machine_on and stopped)
        self.mdi.execute.setEnabled(machine_on and homed and stopped)
        if stopped and self.loaded_program and self.check.origin != setup(stat):
            self.check.origin = setup(stat)
            self.check.problem = "UNVERIFIED — offset changed"
            if Path(self.loaded_program).is_file():
                ACTION.RELOAD_DISPLAY()
        valid = self.check.valid(self.loaded_program)
        bounds = self.check.problem or "UNVERIFIED"
        if valid:
            x, y, xx, yy = self.check.box
            bounds = f"WITHIN LIMITS   X {x:.2f} … {xx:.2f}    Y {y:.2f} … {yy:.2f} mm"
        if not self.jobs.allowed():
            bounds = "RECOVERY BLOCKED • verify file, setup, material and clearance"
            valid = False
        put(self.w.bounds, bounds)
        self._set_property(self.w.bounds, "invalidPath", not valid)
        self.conversation.update_access(self._can_prepare())
        self.w.btn_run.setEnabled(self.preview_only != self.loaded_program and valid and self.jobs.allowed() and machine_on and homed and stopped and bool(self.loaded_program)
                                  and bool(self._pin("status-cut-permitted")) and not fault and not recovery)
        self.w.btn_pause.setEnabled(not idle and stat.task_mode == linuxcnc.MODE_AUTO and not stat.paused)
        self.w.btn_abort.setEnabled(self.frame_mode is not None or not idle or bool(self.touch) or not stat.inpos)
        self.w.phcArm.setEnabled(machine_on and stopped and (live or self._pin("dry-permission")) and not self._pin("status-error")
                                 and self.w.nominalProgramFeed.value() > 0)
        for widget in (self.w.jogXMinus, self.w.jogXPlus, self.w.jogYMinus, self.w.jogYPlus):
            widget.setEnabled(machine_on and idle and not self.touch
                              and not self._pin("status-cycle-active") and not recovery)
        for widget in (self.w.zeroX, self.w.zeroY, self.w.zeroXY):
            widget.setEnabled(self._can_touch())
        self.w.coordValue.setText(self._coordinate_name(stat.g5x_index))
        put(self.w.homedValue, "YES" if homed else "NO")
        self.w.actualFeedValue.setText(f"{float(stat.current_vel) * 60.0:.1f} mm/min")
        programmed = float(stat.settings[1]) if len(stat.settings) > 1 else 0.0
        feed_unit = "in/min" if 200 in stat.gcodes else "mm/min"
        self.w.programFeedValue.setText(f"{programmed:.1f} {feed_unit}")
        self.w.feedOverride.blockSignals(True)
        self.w.feedOverride.setValue(round(float(stat.feedrate) * 100.0))
        self.w.feedOverride.blockSignals(False)
        self.w.rapidOverride.blockSignals(True)
        self.w.rapidOverride.setValue(round(float(stat.rapidrate) * 100.0))
        self.w.rapidOverride.blockSignals(False)
        enabled = stat.feed_override_enabled
        self.w.feedOverride.setEnabled(enabled and not self.touch)
        self.w.feedOverrideCaption.setEnabled(enabled and not self.touch)
        self.w.rapidOverride.setEnabled(not self.touch)
        percent = f"{stat.feedrate * 100:.1f}".removesuffix(".0")
        put(self.w.feedOverrideValue, percent + "%" if enabled else "OFF")
        put(self.w.feedOverrideValue, f"Stored override {stat.feedrate * 100:g}%"
            + ("" if enabled else " — disabled by interpreter"), "tip")
        self.w.rapidOverrideValue.setText(f"{self.w.rapidOverride.value()}%")
        self._refresh_phc()
        self._refresh_errors()
        active_job = not idle or bool(self._pin("status-cycle-active"))
        for widget in (self.w.materialAdd, self.w.materialEdit, self.w.materialDelete,
                       self.w.materialSelect, self.w.materialNone, self.w.nominalProgramFeed):
            widget.setEnabled(not active_job and not self.touch and (
                self.materials_writable or widget in (self.w.materialNone, self.w.nominalProgramFeed)))

    def _refresh_phc(self):
        indicator_map = (
            ("ind_cycle_start", "status-cycle-start", "normal"),
            ("ind_corner_hold", "status-corner-hold", "warning"),
            ("ind_interlock", "status-interlock", "normal"),
            ("ind_motion_ready", "status-motion-ready", "normal"),
            ("ind_error", "status-error", "alarm"),
            ("ind_retract", "status-retract-complete", "normal"),
            ("ind_cut_permitted", "status-cut-permitted", "normal"),
            ("ind_fault", "status-fault", "alarm"),
            ("ind_retraction_pending", "status-retraction-pending", "warning"),
            ("ind_recovery", "status-recovery-required", "alarm"),
            ("ind_auto_hold", "status-auto-corner-hold", "warning"),
        )
        for widget_name, pin_name, severity in indicator_map:
            widget = getattr(self.w, widget_name)
            state = bool(self._pin(pin_name))
            self._set_property(widget, "active", state and severity == "normal")
            self._set_property(widget, "warning", state and severity == "warning")
            self._set_property(widget, "alarm", state and severity == "alarm")
        reference = float(self._pin("reference-velocity"))
        actual = float(self._pin("status-current-velocity"))
        percent = 100.0 * actual / reference if reference > 0.001 else 0.0
        self.w.nominalVelocity.setText(f"{reference * 60.0:.1f} mm/min")
        self.w.trajectoryVelocity.setText(f"{actual * 60.0:.1f} mm/min")
        self.w.velocityPercent.setText(f"{percent:.1f} %")
        fault = bool(self._pin("status-fault"))
        recovery = bool(self._pin("status-recovery-required"))
        armed = bool(self._pin("status-armed"))
        if recovery:
            message = "TORCH CLEARANCE UNRESOLVED — retract or acknowledge safe clearance"
        elif fault:
            message = "PHC FAULT LATCHED — correct cause, then Reset / Arm"
        elif time.monotonic() < self.notice_until:
            message = self._last_error
        elif not reference and not self._pin("status-cycle-active"):
            message = "SET NOMINAL PROGRAM FEED IN MATERIALS"
        elif self.program_wcs - {self.w.coordValue.text()}:
            message = "CHECK WCS — program specifies " + ", ".join(sorted(self.program_wcs))
        elif STATUS.stat.rotation_xy or any(STATUS.stat.g92_offset[:2]) or any(STATUS.stat.tool_offset[:2]):
            message = "CHECK OFFSETS — rotation, G52/G92 or tool offset active"
        elif not self._pin("torch-enabled") and self._pin("dry-cycle-start"):
            message = "DRY RUN — virtual Ready" if self._pin("dry-ready") else "DRY RUN — virtual startup"
        elif armed and self._pin("status-cycle-start"):
            message = "PHC ARMED — CycleStart active"
        elif armed:
            message = "PHC ARMED — waiting for a fresh CycleStart request"
        else:
            message = "PHC DISARMED — press Reset / Arm when ready"
        put(self.w.faultMessage, message, "tip")
        put(self.w.faultMessage, message)
        if (fault or recovery) and not self.w.faultMessage.property("fault"):
            self.touch_ui.interrupt()
        self._set_property(self.w.faultMessage, "fault", fault or recovery)
        self._set_property(self.w.faultMessage, "ready", armed and not fault)
        self.w.clearanceAck.setEnabled(recovery and STATUS.stat.interp_state == linuxcnc.INTERP_IDLE)
        if self.simulation:
            put(self.w.simStatusText,
                "CycleStart: {}\nInterlock: {}\nMotion Ready: {}\nError: {}\nRetract Complete: {}".format(
                    self._on_off("sim-status-cycle-start"), self._on_off("sim-status-interlock"),
                    self._on_off("sim-status-ready"), self._on_off("sim-status-error"),
                    self._on_off("sim-status-retract"),
                )
            )

    def _on_off(self, pin):
        return "ON" if self._pin(pin) else "OFF"

    def _set_property(self, widget, name, value):
        if widget.property(name) == value:
            return
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    def _run_geometry_regression(self):
        """Exercise dynamic presentation and record actual top-level geometry."""
        print("Mesa V2 geometry regression started")
        self._geometry_critical = (
            "btn_estop", "btn_estop_reset", "btn_machine", "btn_home", "btn_load",
            "btn_run", "btn_pause", "btn_abort", "mainTabs", "leftPanel",
            "centerPanel", "graphics", "gcodeEditor", "phcPanel", "jogXMinus", "jogXPlus",
            "jogYMinus", "jogYPlus", "jogRate", "jogIncrement", "zeroX", "zeroY", "zeroXY", "feedOverrideCaption",
            "feedOverride", "rapidOverride", "phcArm", "manualCornerHold",
            "clearanceAck", "fileNameLabel", "faultMessage",
            "droX", "droY", "rightPanel", "gcodeFrame", "droFrame", "machineFrame",
            "phcStatus", "outputs", "feedback", "control", "velocity", "jog",
            "viewTop", "viewFit", "zoomIn", "zoomOut", "clearPlot", "reloadProgram",
            "feedOverrideValue", "rapidOverrideValue", "jogRateValue", "mdiLine",
            "coordValue", "homedValue", "previewMaterial", "actualFeedValue",
            "recovery", "singleCut", "frameButton", "torch", "bounds", "statusFrame", "gCodes", "mCodes", "modeBanner",
        )
        self.refresh_timer.stop()
        self._job_widgets = {
            "jobFilename": self.jobs.values[0], "progress": self.jobs.values[-1],
            "contour": self.jobs.next_label, "prepare": self.jobs.prepare,
            "severity": self.history.filter, "history": self.history.view,
        }
        self._geometry_baseline = self._geometry_snapshot()
        self._geometry_tabs = [self.w.mainTabs.tabRect(i) for i in range(self.w.mainTabs.count())]
        print("Mesa V2 geometry baseline captured")
        self.w.bounds.setText("OUT OF BOUNDS " * 40)
        self.w.torch.setText("TORCH ENABLED • CUT")
        for label in self.jobs.values:
            label.setText("99999999 " * 30)
        self.history.view.appendPlainText("Very long fault message " * 30)
        self.w.fileNameLabel.setText("VERY-LONG-INDUSTRIAL-PROGRAM-NAME-" * 8)
        self.w.faultMessage.setText("TORCH CLEARANCE UNRESOLVED — " * 12)
        self.w.activeMaterial.setText("ACTIVE MATERIAL — " * 20)
        self.w.previewMaterial.setText("VERY LONG MATERIAL " * 20)
        self.w.gCodes.setText("G90 G91.1 " * 30)
        self.w.droX.setText("-6000.000")
        self.w.droY.setText("-1900.000")
        self.w.coordValue.setText("G59.3")
        self.w.feedOverrideValue.setText("119.9%")
        self.w.rapidOverrideValue.setText("100%")
        self.w.jogRateValue.setText("6000")
        self.w.actualFeedValue.setText("9999999.9 mm/min")
        self.w.programFeedValue.setText("8888888.8 mm/min")
        self.w.nominalVelocity.setText("7777777.7 mm/min")
        self.w.trajectoryVelocity.setText("6666666.6 mm/min")
        self.w.velocityPercent.setText("999.9 %")
        for widget in (self.w.btn_run, self.w.btn_pause, self.w.btn_abort,
                       self.w.phcArm, self.w.clearanceAck):
            widget.setEnabled(not widget.isEnabled())
        print("Mesa V2 geometry text and enabled states mutated")
        for widget in (self.w.ind_interlock, self.w.ind_error, self.w.ind_recovery):
            self._set_property(widget, "active", True)
            self._set_property(widget, "alarm", True)
            self._set_property(widget, "warning", True)
        print("Mesa V2 geometry indicator states mutated")
        for index in range(self.w.mainTabs.count()):
            self.w.mainTabs.setCurrentIndex(index)
        self.w.mainTabs.setCurrentIndex(0)
        print("Mesa V2 geometry tabs exercised")
        self.geometry_finish_timer = QtCore.QTimer(self.w)
        self.geometry_finish_timer.setSingleShot(True)
        self.geometry_finish_timer.timeout.connect(self._finish_geometry_regression)
        self.geometry_finish_timer.start(500)
        print("Mesa V2 geometry finish scheduled")

    def _geometry_snapshot(self):
        result = {}
        for name in self._geometry_critical:
            widget = getattr(self.w, name)
            x_pos = 0
            y_pos = 0
            current = widget
            while current is not None and current is not self.w:
                rectangle = current.geometry()
                x_pos += rectangle.x()
                y_pos += rectangle.y()
                current = current.parentWidget()
            if current is None:
                raise RuntimeError(f"{name} is not parented below the top-level window")
            result[name] = [x_pos, y_pos, widget.width(), widget.height()]
        self.w.mainTabs.setCurrentIndex(self.jobs.index)
        for widget in (self.jobs.page, self.jobs.events):
            widget.layout().activate()
        for name, widget in self._job_widgets.items():
            p = widget.mapTo(self.w, QtCore.QPoint())
            result[name] = [p.x(), p.y(), widget.width(), widget.height()]
        self.w.mainTabs.setCurrentIndex(0)
        return result

    def _finish_geometry_regression(self):
        final = self._geometry_snapshot()
        baseline = self._geometry_baseline
        moved = {name: {"before": baseline[name], "after": final[name]}
                 for name in baseline if baseline[name] != final[name]}
        tabs = self.w.mainTabs
        tabs_stable = self._geometry_tabs == [tabs.tabRect(i) for i in range(tabs.count())]
        registered = self.w.getRegisteredHalWidgetList()
        displays = all(widget in registered for widget in (
            self.w.graphics, self.w.gcodeEditor, self.w.droX, self.w.droY,
            self.w.gCodes, self.w.mCodes,
        ))
        report = {
            "window": [self.w.width(), self.w.height()],
            "critical_widget_count": len(baseline),
            "moved": moved,
            "tabs_stable": tabs_stable,
            "displays_registered": displays,
            "pass": not moved and tabs_stable and displays,
        }
        path = Path(os.environ["MESAV2_GEOMETRY_REPORT"])
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Mesa V2 geometry regression complete: {path}")
        self.refresh_timer.start()
        if os.environ.get("MESAV2_GEOMETRY_EXIT"):
            QtCore.QTimer.singleShot(250, self.w.close)

    def _coordinate_name(self, index):
        return f"G{53 + index}" if index <= 6 else f"G59.{index - 6}"

    def _refresh_errors(self):
        error = self.error_channel.poll()
        if error:
            kind, text = error
            entry = f"{kind}: {text}"
            if entry != self._last_error or time.monotonic() >= self.notice_until:
                timeout = "timeout" in entry.lower()
                if not timeout or not (self._pin("phc-startup-timeout") or self._pin("phc-retract-timeout")):
                    self.history.record(entry, True, cycle=timeout)
                self._message(entry)

    def _message(self, text):
        if hasattr(self, "touch_ui") and self.touch_ui.enabled:
            self.touch_ui.interrupt()
        self._diagnostic_messages.append(text)
        self.w.errorLog.appendPlainText(tr(self.w, text))
        self._last_error = text
        self.notice_until = time.monotonic() + 5

    def _launch_tool(self, executable):
        try:
            subprocess.Popen([executable], close_fds=True)
        except OSError as exc:
            self._message(f"Could not launch {executable}: {exc}")

    def _load_profiles(self):
        try:
            if self.material_file.exists():
                data = json.loads(self.material_file.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("profiles"), list):
                    raise ValueError("Expected schema version 1 and a profiles list")
                for profile in data["profiles"]:
                    self._validate_profile(profile)
                    self.profiles.append(profile)
        except (OSError, TypeError, ValueError, OverflowError) as exc:
            self.profiles.clear()
            self.materials_writable = False
            self._message(f"Material file error: {exc}")
        self._populate_profiles()

    def _save_profiles(self, profiles):
        if not self.materials_writable or not self._materials_idle():
            raise ValueError("Materials are locked")
        data = {"schema_version": 1, "profiles": profiles}
        temporary = self.material_file.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(self.material_file)
        self.w.materialsTable.clearSelection()
        self.profiles = profiles
        self._populate_profiles()

    def _populate_profiles(self):
        table = self.w.materialsTable
        table.setRowCount(len(self.profiles))
        for row, profile in enumerate(self.profiles):
            values = (
                profile.get("id", ""), profile.get("name", ""), profile.get("material", ""),
                f"{float(profile.get('thickness_mm', 0)):g} mm",
                f"{float(profile.get('cutting_velocity_mm_min', 0)):g} mm/min",
                f"{float(profile.get('kerf_width_mm', 0)):g} mm",
            )
            for column, value in enumerate(values):
                item = QtWidgets.QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                table.setItem(row, column, item)

    def _selected_profile(self):
        rows = self.w.materialsTable.selectionModel().selectedRows()
        return self.profiles[rows[0].row()] if rows else None

    def _show_selected_profile(self):
        profile = self._selected_profile()
        if not profile:
            self.w.materialDetails.clear()
            return
        lines = []
        for key, label, _ in PROFILE_FIELDS:
            lines.append(f"{tr(self.w, label)}: {profile.get(key, '')}")
        self.w.materialDetails.setPlainText("\n".join(lines))

    def _validate_profile(self, profile, original_id=None):
        if not isinstance(profile, dict) or not all(
                isinstance(profile.get(k), str) and profile[k].strip() for k in ("id", "name")):
            raise ValueError("ID and Name are required")
        for key, label, kind in PROFILE_FIELDS:
            if kind == "number" and not 0 <= float(profile.get(key, 0)) <= 100000:
                raise ValueError(f"Invalid {label}")
        if float(profile.get("cutting_velocity_mm_min", 0)) <= 0:
            raise ValueError("Cutting velocity must be greater than zero")
        for existing in self.profiles:
            if existing.get("id") == profile["id"] and existing.get("id") != original_id:
                raise ValueError(f"Material ID {profile['id']} already exists")

    def _add_profile(self):
        dialog = MaterialDialog(parent=self.w)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            profile = dialog.result_profile()
            try:
                self._validate_profile(profile)
                self._save_profiles(self.profiles + [profile])
            except (OSError, ValueError) as exc:
                QtWidgets.QMessageBox.warning(self.w, "Material not saved", str(exc))

    def _edit_profile(self):
        profile = self._selected_profile()
        if not profile:
            return
        dialog = MaterialDialog(profile, self.w)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            updated = dialog.result_profile()
            try:
                self._validate_profile(updated, profile.get("id"))
                self._save_profiles([updated if p is profile else p for p in self.profiles])
                if self.active_profile_id == profile["id"]:
                    self._activate(updated)
            except (OSError, ValueError) as exc:
                QtWidgets.QMessageBox.warning(self.w, "Material not saved", str(exc))

    def _delete_profile(self):
        profile = self._selected_profile()
        if not profile:
            return
        answer = QtWidgets.QMessageBox.question(
            self.w, "Delete material", f"Delete {profile.get('id')} — {profile.get('name')}?"
        )
        if answer == QtWidgets.QMessageBox.Yes:
            try:
                self._save_profiles([p for p in self.profiles if p is not profile])
                if self.active_profile_id == profile["id"]:
                    self._select_none()
            except (OSError, ValueError) as exc:
                QtWidgets.QMessageBox.warning(self.w, "Material not deleted", str(exc))

    def _materials_idle(self):
        STATUS.stat.poll()
        return (STATUS.stat.interp_state == linuxcnc.INTERP_IDLE and not self.touch
                and not self._pin("status-cycle-active"))

    def _configure_nominal_feed(self):
        field = self.w.nominalProgramFeed
        field.setKeyboardTracking(False)
        field.setSpecialValueText("SET FEED")
        filename = "simulation.prefs" if self.simulation else "machine.prefs"
        self.feed_settings = QtCore.QSettings(str(PROJECT_ROOT / filename), QtCore.QSettings.IniFormat)
        try:
            saved = float(self.feed_settings.value("nominal_feed_mm_min", field.value()))
            if 0.1 <= saved <= field.maximum():
                field.setValue(saved)
        except (TypeError, ValueError, OverflowError):
            pass  # Keep the UI default for an unreadable value.
        self.last_nominal = field.value()
        field.valueChanged.connect(self._nominal_changed)

    def _nominal_changed(self):
        value = self.w.nominalProgramFeed.value()
        if value > 0:
            self.last_nominal = value
            self.feed_settings.setValue("nominal_feed_mm_min", value)
            self.feed_settings.sync()
            if self.feed_settings.status() != QtCore.QSettings.NoError:
                self._message("Could not save nominal feed for the next session")
        if self.active_profile_id:
            self._activate(self._active_profile())
        else:
            self._apply_reference_velocity()

    def _select_profile(self):
        profile = self._selected_profile()
        if profile:
            self._activate(profile)

    def _activate(self, profile):
        if not self._materials_idle():
            return
        nominal = self.w.nominalProgramFeed.value()
        if nominal <= 0:
            if self.active_profile_id:
                self._select_none()
            self._message("Enter a positive nominal program feed before selecting a material")
            return
        requested = 100 * float(profile["cutting_velocity_mm_min"]) / nominal
        applied = min(INFO.MAX_FEED_OVERRIDE, requested)
        self.history.record("Material selected " + profile["id"])
        self.active_profile_id = profile["id"]
        ACTION.SET_FEED_RATE(applied)
        put(self.w.activeMaterial,
            f"Preset {requested:.1f}% → {applied:.1f}%   |   {profile['id']}  {profile['name']}")
        self._apply_reference_velocity()

    def _select_none(self):
        if self._materials_idle():
            if self.active_profile_id:
                self.history.record("Material cleared")
            self.active_profile_id = None
            ACTION.SET_FEED_RATE(100.0)
            put(self.w.activeMaterial, "ACTIVE: NONE — initial override 100%")
            self._apply_reference_velocity()

    def _active_profile(self):
        return next((p for p in self.profiles if p.get("id") == self.active_profile_id), None)

    def _apply_reference_velocity(self, *_args):
        profile = self._active_profile()
        material = f"{profile['id']}  {profile.get('name', '')}" if profile else "NONE"
        self._set_header(self.w.previewMaterial, f"MATERIAL = {material}")
        mm_min = float(profile["cutting_velocity_mm_min"]) if profile else self.w.nominalProgramFeed.value()
        if self._pin("reference-velocity") != mm_min / 60.0:
            self.pins["reference-velocity"].set(mm_min / 60.0)


def get_handlers(halcomp, widgets, paths):
    return [HandlerClass(halcomp, widgets, paths)]
