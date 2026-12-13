"""Observational job information. Never drive machine outputs from statistics."""
import math
from pathlib import Path
import time

import linuxcnc
from PyQt5 import QtCore, QtWidgets as Q
from preflight import setup, digest, violations
from cut_jobs import Job


def duration(seconds):
    if seconds is None or not math.isfinite(seconds):
        return "—"
    return f"{int(seconds)//60:02}:{seconds%60:04.1f}"


class Jobs:
    def __init__(self, h, stat, ini):
        self.h, self.s, self.pin = h, stat, h._pin
        self.speed = float(ini.find("TRAJ", "MAX_LINEAR_VELOCITY"))
        self.active = self.interrupted = False
        self.path = ""
        self.pending = ""
        self.parents = ()
        self.job = None
        self.index = h.w.mainTabs.addTab("JOBS")
        self.page, self.events = Q.QWidget(), Q.QWidget()
        h.w.leftPages.addWidget(self.page)
        h.w.rightPages.addWidget(self.events)
        layout = self.layout = Q.QVBoxLayout(self.page)
        self.values = []
        grid = Q.QGridLayout()
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        for row, label in enumerate(("PROGRAM", "XY envelope", "Feed / rapid distance ≈",
                                    "Requests / total time ≈", "RUN", "Elapsed / rapid",
                                    "Ready + feed motion", "Request / Ready / returned",
                                    "Completed sequences", "Contour", "Path / remaining time ≈")):
            value = Q.QLabel()
            value.setTextFormat(QtCore.Qt.PlainText)
            value.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Fixed)
            value.setFixedHeight(28)
            grid.addWidget(Q.QLabel(label), row, 0)
            grid.addWidget(value, row, 1)
            self.values.append(value)
        layout.addWidget(Q.QLabel("≈ Preview estimate   •   Times in min:sec   •   — Unavailable"))
        layout.addWidget(Q.QLabel("Ready and return are controller signals. Verify actual cuts separately."))
        layout.addStretch()

        layout.addWidget(Q.QLabel("CONTOUR RECOVERY   •   Whole contours only"))
        self.reason = Q.QLabel()
        self.reason.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Fixed)
        self.reason.setFixedHeight(54)
        self.reason.setWordWrap(True)
        layout.addWidget(self.reason)
        row = Q.QHBoxLayout()
        self.choice = Q.QComboBox()
        self.choice.setFixedHeight(46)
        self.choice.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Fixed)
        self.prepare = Q.QPushButton("PREPARE + PREVIEW")
        self.prepare.setFixedHeight(46)
        self.prepare.clicked.connect(self.recover)
        row.addWidget(self.choice, 1)
        row.addWidget(self.prepare)
        layout.addLayout(row)

    def open_recovery(self):
        self.h.w.mainTabs.setCurrentIndex(self.index)
        self.h.history.record("Recovery requested")
        self.choice.setFocus()

    def compatible(self):
        return (self.origin == setup(self.s) and not any(self.origin[3:])
                and 400 in self.s.gcodes and self.h._coordinate_name(self.s.g5x_index) == self.job.wcs
                and self.nominal == self.job.feed == self.h.w.nominalProgramFeed.value()
                and self.profile == self.h._active_profile())

    def clearance(self):
        return (self.h.simulation and self.pin("dry-permission") and self.pin("gui-alive")
                and self.pin("status-retract-complete") and not self.pin("status-motion-ready")
                and not self.pin("status-cycle-start") and not self.pin("phc-cycle-start-request"))

    def originals(self):
        try:
            return all(digest(path) == self.h.generated[path][2] for path in self.parents + (self.path,))
        except (KeyError, OSError):
            return False

    def allowed(self, verify=False):
        path = self.h.loaded_program
        if path not in self.h.generated or self.h.generated[path][0].name != "Recovery":
            return True
        if self.active and path == self.path:
            return True
        return (path == self.pending and self.h.generated[path][2] == self.h.check.hash
                and self.compatible() and self.clearance() and (not verify or self.originals()))

    def blocked(self):
        h = self.h
        if not self.job or self.active or not self.interrupted or not self.choice.count():
            return "Requires an interrupted job generated here. External files and arbitrary lines are unavailable."
        if self.path != h.loaded_program or self.signature != h.check.hash:
            return "Reload the unchanged interrupted program."
        if not self.compatible():
            return "Check original work coordinates, offsets, G40, material and nominal feed."
        if not h._can_prepare() or self.pin("torch-enabled") or not self.clearance():
            return "Verify clearance and resolve faults. With torch OFF, reset if needed, then DISARM."
        if not h.check.valid(self.path) or violations(h.check.box, h.check.limits):
            return "Original path unverified or outside limits."
        return ""

    def choices(self):
        self.choice.clear()
        if self.interrupted and self.job and 0 <= self.requested - self.completed <= 1:
            for i in range(len(self.job.contours)):
                state = "Completed" if i < self.completed else "Interrupted" if i < self.requested else "Pending"
                self.choice.addItem(f"Contour {self.job.first+i} • {state}", i)
                if i < self.completed:
                    self.choice.model().item(i).setEnabled(False)
            self.choice.setCurrentIndex(self.completed if self.completed < self.choice.count() else -1)

    def recover(self):
        self.s.poll()
        i = self.choice.currentData()
        if self.blocked() or i is None or i < self.completed:
            return
        if not self.originals() or not self.h.check.valid(self.path, verify=True):
            self.h._message("Recovery refused — original file changed")
            return
        job = Job("Recovery", self.job.contours[i:], self.job.feed, self.job.wcs, self.job.first+i)
        try:
            self.pending = self.h._load_job(job, self.h.active_profile_id)
        except ValueError as exc:
            self.h._message(str(exc))
            return
        self.h.history.record(f"Recovery program loaded from contour {job.first}")
        self.h.w.mainTabs.setCurrentIndex(0)
        self.h._message(f"Recovery from contour {job.first} — verify preview, limits, feed and torch mode")

    def counts(self):
        return tuple(self.pin(k+"-count") for k in ("request", "ready", "return"))

    def start(self):
        self.parents = self.parents + (self.path,) if self.pending == self.h.loaded_program else ()
        self.pending = ""
        self.choice.clear()
        self.path = self.h.loaded_program
        self.origin = setup(self.s)
        self.signature = self.h.check.hash
        self.nominal = self.h.w.nominalProgramFeed.value()
        self.profile = self.h._active_profile()
        self.profile = self.profile.copy() if self.profile else None
        self.job = None
        metadata = self.h.generated.get(self.path)
        if metadata and metadata[2] == self.signature:
            self.job = metadata[0]
        self.live = self.pin("torch-enabled")
        self.plan = self.estimate()
        self.base = self.counts()
        self.elapsed = self.feed = self.rapid = self.distance = 0.
        self.requested = self.ready = self.returned = self.completed = 0
        self.active = True
        self.interrupted = self.moving = False
        self.h.history.record(("Program started " if self.live else "Dry run started ") + Path(self.path).name)
        self.started = self.last = time.monotonic()

    def interrupt(self):
        if self.active:
            self.interrupted = True

    def estimate(self):
        c, s = self.h.check, self.s
        if not c.estimate or not c.valid(self.h.loaded_program):
            return None
        first, rapids, feeds, seconds, cycles = c.estimate
        rapids += math.dist(first, s.actual_position[:2])
        total = None
        live = self.pin("torch-enabled")
        if cycles is not None and s.feedrate and s.rapidrate and (not live or self.h.simulation):
            w = self.h.w
            delay = w.simStartupDelay.value() + w.simRetractDelay.value() if live else .30
            total = seconds / s.feedrate + rapids / (self.speed * s.rapidrate) + cycles * delay
        return c.box, feeds, rapids, cycles, total

    def tick(self):
        if self.active:
            s = self.s
            now = time.monotonic()
            dt = now - self.last
            self.last, self.elapsed = now, now - self.started
            self.moving |= s.interp_state != linuxcnc.INTERP_IDLE
            if s.current_vel > .001:
                self.distance += dt * s.current_vel
                if s.motion_type == linuxcnc.MOTION_TYPE_TRAVERSE:
                    self.rapid += dt
                elif self.pin("job-ready"):
                    self.feed += dt
            self.requested, self.ready, self.returned = (
                v - b for v, b in zip(self.counts(), self.base))
            if (self.pin("status-fault") or self.pin("status-recovery-required")
                    or s.task_state != linuxcnc.STATE_ON or s.paused or s.state == linuxcnc.RCS_ERROR):
                self.interrupt()
            if not self.interrupted:
                self.completed = min(self.requested, self.ready, self.returned)
            if s.interp_state == linuxcnc.INTERP_IDLE and (self.moving or self.elapsed > 2):
                if (not self.moving or not self.plan or self.plan[3] != self.completed
                        or self.requested != self.completed or s.state != linuxcnc.RCS_DONE):
                    self.interrupt()
                if self.interrupted:
                    self.h.history.record("Program aborted or completion unconfirmed", True)
                else:
                    self.h.history.record("Program completed" if self.live else "Dry run completed")
                self.active = False
                self.choices()
        self.h.w.recovery.setEnabled(bool(self.choice.count() and self.choice.currentIndex() >= 0))
        if self.h.w.mainTabs.currentIndex() == self.index:
            reason = self.blocked()
            self.reason.setText(reason or "Verify the part. Select the first contour to include. All following contours will run in order.")
            self.prepare.setEnabled(not reason and self.choice.currentIndex() >= self.completed)
            self.choice.setEnabled(not self.active and self.choice.count() > 0)
            self.show_stats()

    def show_stats(self):
        h = self.h
        same = self.path and self.path == h.loaded_program and self.signature == h.check.hash
        plan = self.plan if self.active else self.estimate()
        rows = [Path(h.loaded_program).name or "—"] + ["—"] * 10
        if plan:
            (x, y, xx, yy), feed, rapid, cycles, total = plan
            rows[1:4] = (f"{xx-x:.2f} × {yy-y:.2f} mm", f"{feed:.1f} / {rapid:.1f} mm",
                         f"{cycles if cycles is not None else '—'} / {duration(total)}")
        if same:
            mode = "LIVE" if self.live else "DRY • synthetic feedback"
            state = "Interrupted / unconfirmed" if self.interrupted else "Active" if self.active else "Completed"
            rows[4:9] = (mode+" • "+state, duration(self.elapsed)+" / "+duration(self.rapid),
                         duration(self.feed), f"{self.requested} / {self.ready} / {self.returned}",
                         str(self.completed))
            if self.job and self.requested > self.completed:
                rows[9] = str(self.job.first + self.requested - 1)
            if self.plan and not self.interrupted:
                _, feed, rapid, _, total = self.plan
                if feed + rapid > 0:
                    frac = min(.99, self.distance / (feed+rapid)) if self.active else 1.
                    rows[10] = f"{frac:.0%} / {duration(total*(1-frac) if total else None)}"
        for label, text in zip(self.values, rows):
            label.setToolTip(text)
            label.setText(label.fontMetrics().elidedText(text, QtCore.Qt.ElideMiddle, label.width()))
