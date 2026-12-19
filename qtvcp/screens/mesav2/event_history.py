"""Bounded operator journal. Only the logging worker touches the rotating sink."""
from collections import deque
from datetime import datetime
import logging
from logging.handlers import QueueListener, RotatingFileHandler
from pathlib import Path
from queue import Full, Queue

import linuxcnc
from PyQt5 import QtWidgets as Q
from language import options, put, tr
from preflight import setup
from touch_mode import file_name


class Journal(RotatingFileHandler):
    def __init__(self, root, simulation, size=512*1024):
        path = root / "logs" / ("simulation.log" if simulation else "machine.log")
        self.failed = False
        self.lines = deque(maxlen=500)
        try:
            path.parent.mkdir(exist_ok=True)
            if path.exists():
                self.lines.extend(path.read_text(errors="replace").splitlines())
        except OSError:
            self.failed = True
        super().__init__(path, maxBytes=size, backupCount=3, encoding="utf8", delay=True)
        self.queue = Queue(1024)
        self.worker = QueueListener(self.queue, self)
        self.worker.start()

    def handleError(self, record):
        self.failed = True

    def append(self, line):
        self.lines.append(line)
        try:
            self.queue.put_nowait(logging.makeLogRecord({"msg": line}))
        except Full:
            self.failed = True

    def finish(self):
        self.queue.join()
        self.worker.stop()
        self.close()


class History:
    alarms = {
        "error-seen": "PHC process error", "comm-seen": "Communication fault",
        "phc-ready-loss": "Motion Ready lost", "phc-startup-timeout": "Startup timeout",
        "phc-retract-timeout": "Retraction timeout", "pause-seen": "Program paused",
        "start-rejected": "Invalid or stale start", "mode-trip-seen": "Mode permission lost",
        "invalid-feed-seen": "Invalid nominal velocity", "status-fault": "PHC fault latched",
        "status-recovery-required": "Clearance unresolved",
    }

    def __init__(self, h, root, stat):
        self.h, self.s, self.pin = h, stat, h._pin
        self.journal = Journal(root, h.simulation)
        self.last = {}
        page = Q.QVBoxLayout(h.jobs.events)
        row = Q.QHBoxLayout()
        self.title = Q.QLabel("HISTORY")
        self.title.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Fixed)
        row.addWidget(self.title, 1)
        self.filter = Q.QComboBox()
        options(self.filter, ["All events", "INFO", "ERROR"])
        self.filter.setMinimumSize(120, 40)
        row.addWidget(self.filter)
        export = Q.QPushButton("EXPORT VIEW")
        export.setMinimumHeight(40)
        export.clicked.connect(self.export)
        row.addWidget(export)
        page.addLayout(row)
        self.view = Q.QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(500)
        page.addWidget(self.view)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.refresh()
        self.record("LinuxCNC screen startup")

    def matches(self, line):
        return not self.filter.currentIndex() or line[20:25].strip() == ("", "INFO", "ERROR")[self.filter.currentIndex()]

    def display(self, line):
        prefix, sep, message = line.partition("] ")
        return prefix + sep + tr(self.view, message)

    def refresh(self):
        self.view.clear()
        for line in self.journal.lines:
            if self.matches(line):
                self.view.appendPlainText(self.display(line))

    def export(self):
        path, _ = file_name(self.view, "Export new file", "events.txt", "Text (*.txt)", save=True)
        if path:
            try:
                with Path(path).open("x", encoding="utf8") as out:
                    for line in self.journal.lines:
                        if self.matches(line):
                            print(line, file=out)
            except OSError as exc:
                Q.QMessageBox.warning(self.view, "Export to a new file", str(exc))

    def record(self, message, error=False, cycle=False):
        j = self.h.jobs
        live = j.live if j.active else self.pin("torch-enabled")
        if cycle:
            live = self.pin("live-job")
        mode = ("SIM" if self.h.simulation else "MACHINE") + (" LIVE" if live else " DRY")
        severity = "ERROR" if error else "INFO "
        message = " ".join(message.splitlines())[:400]
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {severity} [{mode}] {message}"
        self.journal.append(line)
        if self.matches(line):
            self.view.appendPlainText(self.display(line))

    def observe(self):
        if self.journal.failed:
            put(self.title, "HISTORY • WRITE ERROR")
        s, pin = self.s, self.pin
        def edge(key, value, on, off=None, error=False):
            old = self.last.get(key, False)
            self.last[key] = value
            if old != value and (value or off):
                self.record(on if value else off, error and value, key.endswith("-count") or key == "start")

        edge("machine", s.task_state == linuxcnc.STATE_ON, "Machine enabled", "Machine disabled")
        edge("estop", s.task_state == linuxcnc.STATE_ESTOP, "Emergency stop", error=True)
        edge("homed", all(s.homed[:2]), "Homing completed")
        edge("torch", pin("torch-enabled"), "Torch enabled", "Torch disabled")
        edge("start", pin("status-cycle-start") or pin("dry-cycle-start"),
             "CycleStart asserted", "CycleStart released")
        for key, text in (("request-count", "PHC cycle requested"), ("ready-count", "Motion Ready received"),
                          ("return-count", "Retraction confirmed")):
            edge(key, pin(key), text)
        for key, text in self.alarms.items():
            edge(key, pin(key), text, "Fault acknowledged" if key == "status-fault" else None, True)
        origin = setup(s)
        if self.last.get("origin", origin) != origin:
            self.record(f"Work origin changed {self.h._coordinate_name(origin[0])} XY {origin[1:3]}")
        self.last["origin"] = origin

    def close(self):
        self.record("LinuxCNC screen shutdown")
        self.journal.finish()
