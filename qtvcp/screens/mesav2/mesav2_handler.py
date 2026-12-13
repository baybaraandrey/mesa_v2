"""Mesa V2 QtVCP screen.

The handler owns presentation, operator commands, JSON material storage, and
non-real-time HAL pins only. All cutting sequence and protection logic lives in
hal/phc.hal.
"""

import json
import os
import subprocess
from pathlib import Path

import hal
import linuxcnc
from PyQt5 import QtCore, QtWidgets
from qtvcp.core import Action, Info, Status


STATUS = Status()
ACTION = Action()
INFO = Info()
PROJECT_ROOT = Path(__file__).resolve().parents[3]
MATERIAL_FILE = PROJECT_ROOT / "materials" / "profiles.json"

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
        form = QtWidgets.QFormLayout(self)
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


class HandlerClass(QtCore.QObject):
    INPUT_PINS = (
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
        "phc-arm", "clearance-ack", "manual-corner-hold", "sim-error",
        "sim-ready-loss", "sim-missing-ready", "sim-missing-retract",
        "sim-stuck-ready", "sim-stuck-retract",
    )
    FLOAT_OUTPUT_PINS = ("reference-velocity", "sim-startup-delay", "sim-retract-delay")

    def __init__(self, halcomp, widgets, paths):
        super().__init__()
        self.h = halcomp
        self.w = widgets
        self.paths = paths
        self.h.comp.setprefix("mesav2")
        machine = (INFO.INI.find("EMC", "MACHINE") or "").lower()
        self.simulation = "simulation" in machine
        self.pins = {}
        for name in self.INPUT_PINS:
            self.pins[name] = self.h.newpin(name, hal.HAL_BIT, hal.HAL_IN)
        for name in self.FLOAT_INPUT_PINS:
            self.pins[name] = self.h.newpin(name, hal.HAL_FLOAT, hal.HAL_IN)
        for name in self.OUTPUT_PINS:
            pin = self.h.newpin(name, hal.HAL_BIT, hal.HAL_OUT)
            pin.set(False)
            self.pins[name] = pin
        for name in self.FLOAT_OUTPUT_PINS:
            pin = self.h.newpin(name, hal.HAL_FLOAT, hal.HAL_OUT)
            pin.set(2000.0 / 60.0 if name == "reference-velocity" else 1.0)
            self.pins[name] = pin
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
        self._load_profiles()
        self._apply_reference_velocity()
        STATUS.connect("file-loaded", self._file_loaded)
        STATUS.connect("state-off", lambda *_: self._stop_all_jogs())
        STATUS.connect("state-estop", lambda *_: self._stop_all_jogs())
        QtWidgets.QApplication.instance().applicationStateChanged.connect(
            self._application_state_changed
        )
        self.refresh_timer = QtCore.QTimer(self)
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
            self.geometry_timer = QtCore.QTimer(self)
            self.geometry_timer.setSingleShot(True)
            self.geometry_timer.timeout.connect(self._run_geometry_regression)
            self.geometry_timer.start(1000)

    def closing_cleanup__(self):
        self._stop_all_jogs()
        for name in self.OUTPUT_PINS:
            self.pins[name].set(False)

    def _connect_controls(self):
        w = self.w
        w.btn_estop.clicked.connect(lambda: ACTION.SET_ESTOP_STATE(True))
        w.btn_estop_reset.clicked.connect(lambda: ACTION.SET_ESTOP_STATE(False))
        w.btn_machine.clicked.connect(self._toggle_machine)
        w.btn_home.clicked.connect(lambda: ACTION.SET_MACHINE_HOMING(-1))
        w.btn_load.clicked.connect(self._load_program)
        w.btn_run.clicked.connect(self._run_program)
        w.btn_pause.clicked.connect(ACTION.PAUSE)
        w.btn_abort.clicked.connect(ACTION.ABORT)
        for widget, joint, direction in (
            (w.jogXMinus, 0, -1), (w.jogXPlus, 0, 1),
            (w.jogYMinus, 1, -1), (w.jogYPlus, 1, 1),
        ):
            widget.pressed.connect(lambda j=joint, d=direction: self._jog(j, d, True))
            widget.released.connect(lambda j=joint, d=direction: self._jog(j, d, False))
            widget.installEventFilter(self)
        w.zeroX.clicked.connect(lambda: ACTION.SET_AXIS_ORIGIN("X", 0.0))
        w.zeroY.clicked.connect(lambda: ACTION.SET_AXIS_ORIGIN("Y", 0.0))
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
        w.phcArm.clicked.connect(lambda: self._pulse("phc-arm"))
        w.clearanceAck.clicked.connect(lambda: self._pulse("clearance-ack"))
        w.manualCornerHold.toggled.connect(
            lambda state: self.pins["manual-corner-hold"].set(bool(state))
        )
        w.nominalProgramFeed.valueChanged.connect(self._apply_reference_velocity)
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
        w.modeBanner.setProperty("simulation", self.simulation)
        w.modeBanner.setProperty("machine", not self.simulation)
        w.modeBanner.setText("SIMULATION" if self.simulation else "PHYSICAL — NOT COMMISSIONED")
        if not self.simulation:
            index = w.mainTabs.indexOf(w.simulationTab)
            if index >= 0:
                w.mainTabs.removeTab(index)
        w.materialsTable.setAlternatingRowColors(True)
        w.materialsTable.horizontalHeader().setStretchLastSection(True)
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

    def eventFilter(self, watched, event):
        if event.type() in (
            QtCore.QEvent.TouchCancel, QtCore.QEvent.WindowDeactivate,
            QtCore.QEvent.Hide, QtCore.QEvent.Close,
        ):
            self._stop_all_jogs()
        return False

    def _application_state_changed(self, state):
        if state != QtCore.Qt.ApplicationActive:
            self._stop_all_jogs()

    def _toggle_machine(self):
        STATUS.stat.poll()
        ACTION.SET_MACHINE_STATE(int(STATUS.stat.task_state) != linuxcnc.STATE_ON)

    def _load_program(self):
        STATUS.stat.poll()
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            self._message("Cannot load a program while the interpreter is active")
            return
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
            self.w, "Load G-code", str(PROJECT_ROOT / "nc_files"), "G-code (*.ngc *.nc *.tap);;All files (*)"
        )
        if filename:
            ACTION.OPEN_PROGRAM(filename)

    def _file_loaded(self, _status, filename):
        self._synchronize_loaded_program(filename)

    def _synchronize_loaded_program(self, filename, force=False):
        filename = filename or ""
        if not force and filename == self.loaded_program:
            return
        self.loaded_program = filename
        self.w.fileNameLabel.setText(Path(filename).name if filename else "NO PROGRAM LOADED")
        if not filename:
            return
        # These are native QtVCP loaders. The status poll fallback also covers
        # a file restored by LinuxCNC before this screen connected its signals.
        self.w.gcodeEditor.load_program(None, filename)
        self.w.graphics.load_program(None, filename)

    def _run_program(self):
        STATUS.stat.poll()
        if not self.loaded_program:
            self._message("Load a program before Run")
            return
        if self._pin("status-fault") or self._pin("status-recovery-required"):
            self._message("PHC fault/recovery blocks automatic execution")
            return
        ACTION.SET_AUTO_MODE()
        ACTION.RUN(0)

    def _reload_program(self):
        if self.loaded_program:
            ACTION.OPEN_PROGRAM(self.loaded_program)
            self._synchronize_loaded_program(self.loaded_program, force=True)

    def _fit_graphics(self):
        ACTION.SET_GRAPHICS_VIEW("z")
        try:
            self.w.graphics.set_current_view()
        except AttributeError:
            pass

    def _jog(self, joint, direction, pressed):
        STATUS.stat.poll()
        if not pressed:
            ACTION.JOG(joint, 0, 0, 0)
            self.jogging.discard(joint)
            return
        if int(STATUS.stat.task_state) != linuxcnc.STATE_ON:
            return
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            return
        ACTION.SET_MANUAL_MODE()
        distance = (0.0, 10.0, 1.0, 0.1, 0.01)[self.w.jogIncrement.currentIndex()]
        ACTION.JOG(joint, direction, self.w.jogRate.value() / 60.0, distance)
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
        for joint in (0, 1):
            if can_issue_stop:
                try:
                    ACTION.JOG(joint, 0, 0, 0)
                except Exception:
                    pass
        self.jogging.clear()

    def _set_jog_increment(self, index):
        value = (0.0, 10.0, 1.0, 0.1, 0.01)[index]
        ACTION.SET_JOG_INCR(value, self.w.jogIncrement.itemText(index))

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
            return
        stat = STATUS.stat
        self._synchronize_loaded_program(getattr(stat, "file", ""))
        machine_on = int(stat.task_state) == linuxcnc.STATE_ON
        idle = stat.interp_state == linuxcnc.INTERP_IDLE
        homed = int(stat.joints) > 0 and all(bool(stat.homed[j]) for j in range(int(stat.joints)))
        fault = bool(self._pin("status-fault"))
        recovery = bool(self._pin("status-recovery-required"))
        armed = bool(self._pin("status-armed"))
        self._set_property(self.w.btn_machine, "machineOn", machine_on)
        self.w.btn_home.setEnabled(machine_on and idle)
        self.w.btn_run.setEnabled(machine_on and homed and idle and bool(self.loaded_program) and armed and not fault and not recovery)
        self.w.btn_pause.setEnabled(stat.interp_state != linuxcnc.INTERP_IDLE)
        self.w.btn_abort.setEnabled(stat.interp_state != linuxcnc.INTERP_IDLE)
        for widget in (self.w.jogXMinus, self.w.jogXPlus, self.w.jogYMinus, self.w.jogYPlus,
                       self.w.zeroX, self.w.zeroY):
            widget.setEnabled(machine_on and idle and not bool(self._pin("status-cycle-active")) and not recovery)
        self.w.coordValue.setText(self._coordinate_name(int(stat.g5x_index)))
        self.w.homedValue.setText("YES" if homed else "NO")
        self.w.actualFeedValue.setText(f"{float(stat.current_vel) * 60.0:07.1f} mm/min")
        programmed = float(stat.settings[1]) if len(stat.settings) > 1 else 0.0
        self.w.programFeedValue.setText(f"{programmed:07.1f} mm/min")
        self.w.feedOverride.blockSignals(True)
        self.w.feedOverride.setValue(round(float(stat.feedrate) * 100.0))
        self.w.feedOverride.blockSignals(False)
        self.w.rapidOverride.blockSignals(True)
        self.w.rapidOverride.setValue(round(float(stat.rapidrate) * 100.0))
        self.w.rapidOverride.blockSignals(False)
        self._refresh_phc()
        self._refresh_errors()
        active_job = not idle or bool(self._pin("status-cycle-active"))
        for widget in (self.w.materialAdd, self.w.materialEdit, self.w.materialDelete,
                       self.w.materialSelect, self.w.materialNone, self.w.nominalProgramFeed):
            widget.setEnabled(not active_job)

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
        self.w.nominalVelocity.setText(f"{reference * 60.0:07.1f} mm/min")
        self.w.trajectoryVelocity.setText(f"{actual * 60.0:07.1f} mm/min")
        self.w.velocityPercent.setText(f"{percent:05.1f} %")
        fault = bool(self._pin("status-fault"))
        recovery = bool(self._pin("status-recovery-required"))
        armed = bool(self._pin("status-armed"))
        if recovery:
            message = "TORCH CLEARANCE UNRESOLVED — retract or acknowledge safe clearance"
        elif fault:
            message = "PHC FAULT LATCHED — correct cause, then Reset / Arm"
        elif armed:
            message = "PHC ARMED — waiting for a fresh CycleStart request"
        else:
            message = "PHC DISARMED — press Reset / Arm when ready"
        self.w.faultMessage.setText(message)
        self._set_property(self.w.faultMessage, "fault", fault or recovery)
        self._set_property(self.w.faultMessage, "ready", armed and not fault)
        self.w.clearanceAck.setEnabled(recovery)
        if self.simulation:
            self.w.simStatusText.setText(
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

    def _run_geometry_regression(self):
        """Exercise dynamic presentation and record actual top-level geometry."""
        print("Mesa V2 geometry regression started")
        self._geometry_critical = (
            "btn_estop", "btn_estop_reset", "btn_machine", "btn_home", "btn_load",
            "btn_run", "btn_pause", "btn_abort", "mainTabs", "leftPanel",
            "centerPanel", "graphics", "gcodeEditor", "phcPanel", "jogXMinus", "jogXPlus",
            "jogYMinus", "jogYPlus", "jogRate", "jogIncrement", "zeroX", "zeroY",
            "feedOverride", "rapidOverride", "phcArm", "manualCornerHold",
            "clearanceAck", "fileNameLabel", "faultMessage",
        )
        self._geometry_baseline = self._geometry_snapshot()
        print("Mesa V2 geometry baseline captured")
        self.w.fileNameLabel.setText("VERY-LONG-INDUSTRIAL-PROGRAM-NAME-" * 8)
        self.w.faultMessage.setText("TORCH CLEARANCE UNRESOLVED — " * 12)
        self.w.activeMaterial.setText("ACTIVE MATERIAL — " * 20)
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
        self.geometry_finish_timer = QtCore.QTimer(self)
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
        return result

    def _finish_geometry_regression(self):
        final = self._geometry_snapshot()
        baseline = self._geometry_baseline
        moved = {name: {"before": baseline[name], "after": final[name]}
                 for name in self._geometry_critical if baseline[name] != final[name]}
        report = {
            "window": [self.w.width(), self.w.height()],
            "critical_widget_count": len(self._geometry_critical),
            "moved": moved,
            "pass": not moved,
        }
        path = Path(os.environ["MESAV2_GEOMETRY_REPORT"])
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Mesa V2 geometry regression complete: {path}")
        if os.environ.get("MESAV2_GEOMETRY_EXIT"):
            QtCore.QTimer.singleShot(250, self.w.close)

    def _coordinate_name(self, index):
        return f"G{53 + index}" if 1 <= index <= 6 else f"G5x #{index}"

    def _refresh_errors(self):
        error = self.error_channel.poll()
        if error:
            kind, text = error
            entry = f"{kind}: {text}"
            if entry != self._last_error:
                self._last_error = entry
                self.w.errorLog.appendPlainText(entry)

    def _message(self, text):
        self.w.errorLog.appendPlainText(text)
        self._last_error = text

    def _launch_tool(self, executable):
        try:
            subprocess.Popen([executable], close_fds=True)
        except OSError as exc:
            self._message(f"Could not launch {executable}: {exc}")

    def _load_profiles(self):
        try:
            data = json.loads(MATERIAL_FILE.read_text(encoding="utf-8"))
            profiles = data.get("profiles", [])
            self.profiles = profiles if isinstance(profiles, list) else []
        except (OSError, ValueError) as exc:
            self.profiles = []
            self._message(f"Material file error: {exc}")
        self._populate_profiles()

    def _save_profiles(self):
        data = {"schema_version": 1, "profiles": self.profiles}
        temporary = MATERIAL_FILE.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        temporary.replace(MATERIAL_FILE)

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
        table.resizeColumnsToContents()
        table.horizontalHeader().setStretchLastSection(True)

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
            lines.append(f"{label}: {profile.get(key, '')}")
        self.w.materialDetails.setPlainText("\n".join(lines))

    def _validate_profile(self, profile, original_id=None):
        if not profile.get("id") or not profile.get("name"):
            raise ValueError("ID and Name are required")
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
                self.profiles.append(profile)
                self._save_profiles()
                self._populate_profiles()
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
                self.profiles[self.profiles.index(profile)] = updated
                if self.active_profile_id == profile.get("id"):
                    self.active_profile_id = updated.get("id")
                self._save_profiles()
                self._populate_profiles()
                self._apply_reference_velocity()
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
            if self.active_profile_id == profile.get("id"):
                self.active_profile_id = None
            self.profiles.remove(profile)
            self._save_profiles()
            self._populate_profiles()
            self._apply_reference_velocity()

    def _select_profile(self):
        profile = self._selected_profile()
        if not profile:
            return
        STATUS.stat.poll()
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            self._message("Material selection is locked during an active job")
            return
        nominal = self.w.nominalProgramFeed.value()
        if nominal <= 0:
            self._message("Material override cannot be applied: nominal program feed is unknown")
            return
        speed = float(profile["cutting_velocity_mm_min"])
        requested = 100.0 * speed / nominal
        applied = max(0.0, min(120.0, requested))
        self.active_profile_id = profile["id"]
        ACTION.SET_FEED_RATE(applied)
        self._apply_reference_velocity()
        self.w.activeMaterial.setText(
            f"ACTIVE: {profile['id']} — requested {requested:.1f}% / applied {applied:.1f}% / cut {speed:.1f} mm/min"
        )

    def _select_none(self):
        STATUS.stat.poll()
        if STATUS.stat.interp_state != linuxcnc.INTERP_IDLE:
            self._message("Select None is available only while idle")
            return
        self.active_profile_id = None
        ACTION.SET_FEED_RATE(100.0)
        self.w.activeMaterial.setText("ACTIVE: NONE — Feed Override 100%")
        self._apply_reference_velocity()

    def _active_profile(self):
        return next((p for p in self.profiles if p.get("id") == self.active_profile_id), None)

    def _apply_reference_velocity(self, *_args):
        profile = self._active_profile()
        mm_min = float(profile["cutting_velocity_mm_min"]) if profile else self.w.nominalProgramFeed.value()
        self.pins["reference-velocity"].set(max(0.0, mm_min / 60.0))


def get_handlers(halcomp, widgets, paths):
    return [HandlerClass(halcomp, widgets, paths)]
