"""Observational job information. Never drive machine outputs from statistics."""
import math
from pathlib import Path
import time

import linuxcnc
from PyQt5 import QtCore, QtWidgets as Q
from preflight import setup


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

    def counts(self):
        return tuple(self.pin(k+"-count") for k in ("request", "ready", "return"))

    def start(self):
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
        if self.h.w.mainTabs.currentIndex() == self.index:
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
