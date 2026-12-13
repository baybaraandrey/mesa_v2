"""Touchscreen data entry for metric XY jobs."""
from PyQt5 import QtWidgets as W
from cut_jobs import line_job, xy


def number(value, high=6000, low=0):
    spin = W.QDoubleSpinBox()
    spin.setRange(low, high)
    spin.setDecimals(3)
    spin.setValue(value)
    spin.setMinimumHeight(39)
    return spin


def materials(combo, handler):
    combo.clear()
    combo.addItem("None • programmed feed", None)
    for p in handler.profiles:
        combo.addItem(p["name"], p["id"])
    combo.setCurrentIndex(max(0, combo.findData(handler.active_profile_id)))


def single_dialog(handler, start):
    dialog = W.QDialog(handler.w)
    dialog.setWindowTitle("SINGLE CUT • work coordinates")
    dialog.setMinimumWidth(470)
    layout = W.QFormLayout(dialog)
    direction, profile = W.QComboBox(), W.QComboBox()
    direction.addItems(["X+", "X-", "Y+", "Y-"])
    for combo in (direction, profile):
        combo.setMinimumHeight(42)
    profile.setMaximumWidth(310)
    materials(profile, handler)
    length = number(1000, low=.001)
    feed = number(handler.w.nominalProgramFeed.value() or 1500, low=1)
    target = W.QLabel()
    for label, widget in (("Start", W.QLabel(xy(*start))), ("Direction", direction),
                          ("Length • mm", length), ("Feed • mm/min", feed),
                          ("Material preset", profile), ("End", target)):
        layout.addRow(label, widget)

    def update():
        _, end = line_job(start, direction.currentText(), length.value(), feed.value(), "")
        target.setText(xy(*end))
    direction.currentIndexChanged.connect(update)
    length.valueChanged.connect(update)
    update()
    buttons = W.QDialogButtonBox(W.QDialogButtonBox.Ok | W.QDialogButtonBox.Cancel)
    buttons.button(W.QDialogButtonBox.Ok).setText("LOAD PREVIEW")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addRow(buttons)
    if dialog.exec_():
        return direction.currentText(), length.value(), feed.value(), profile.currentData()


class Conversation(W.QWidget):
    def __init__(self, handler):
        super().__init__()
        from cut_jobs import SHAPES
        self.h = handler
        self.draft = None
        self.shape = W.QComboBox()
        self.shape.addItems(SHAPES)
        self.profile = W.QComboBox()
        self.profile.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.side = W.QComboBox()
        self.side.addItems(["External", "Internal"])
        self.form = W.QGridLayout(self)
        self.form.setColumnStretch(1, 1)
        self.form.setColumnStretch(3, 1)
        self.inputs = {}
        self.rows = {}
        for key, label, value in (
                ("shape", "Shape", self.shape), ("profile", "Material", self.profile),
                ("x", "X (mm)", 200), ("y", "Y (mm)", 200),
                ("width", "Width", 100), ("height", "Height", 50),
                ("radius", "Corner R", 10), ("diameter", "Diameter", 80),
                ("outer", "Outside Ø", 300), ("inner", "Bore Ø", 150),
                ("pitch", "Bolt circle Ø", 240), ("hole", "Hole Ø", 22),
                ("holes", "Holes", 8), ("sides", "Sides", 6),
                ("angle", "Angle °", 0), ("side", "Cut side", self.side),
                ("lead_in", "Lead in", 0), ("lead_out", "Lead out", 0),
                ("kerf", "Kerf", 0), ("feed", "Feed", 1500)):
            if isinstance(value, W.QComboBox):
                control = value
                control.currentIndexChanged.connect(self.invalidate)
            else:
                control = number(value, 6000, -6000 if key in ("x", "y", "angle") else 0)
                if key in ("holes", "sides"):
                    control.setDecimals(0)
                    control.setMaximum(120)
                control.valueChanged.connect(self.invalidate)
            control.setMinimumHeight(40)
            self.inputs[key] = control
            self.rows[key] = W.QLabel(label), control
        self.shape.currentTextChanged.connect(self.arrange)
        self.note = W.QLabel()
        self.note.setWordWrap(True)
        self.note.setFixedHeight(70)
        self.note.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        self.form.addWidget(self.note, 10, 0, 1, 4)
        self.form.setRowStretch(9, 1)
        self.buttons = []
        bar = W.QHBoxLayout()
        self.form.addLayout(bar, 11, 0, 1, 4)
        for text, callback in (("PREVIEW", self.preview), ("SAVE", self.save), ("LOAD MAIN", self.accept)):
            b = W.QPushButton(text)
            b.setFixedHeight(48)
            b.clicked.connect(callback)
            self.buttons.append(b)
            bar.addWidget(b)
        self.arrange()

    def showEvent(self, event):
        from PyQt5.QtCore import QSignalBlocker
        with QSignalBlocker(self.profile):
            materials(self.profile, self.h)
        super().showEvent(event)

    def arrange(self):
        from cut_jobs import SHAPES
        keys = ["shape", "profile", "x", "y"] + SHAPES[self.shape.currentText()].split()
        keys += ["lead_in", "lead_out", "kerf", "feed"]
        for key, row in self.rows.items():
            for j, item in enumerate(row):
                self.form.removeWidget(item)
                item.setVisible(key in keys)
                if key in keys:
                    i = keys.index(key)
                    self.form.addWidget(item, i//2, 2*(i%2)+j)
        self.invalidate()

    def invalidate(self):
        self.draft = None
        self.note.setText("Dimensions in mm • feed in mm/min • X/Y at center (triangle incenter). "
                          "Check kerf independently of the material feed preset.")

    def preview(self):
        from cut_jobs import shape_job
        values = {k: w.value() for k, w in self.inputs.items() if isinstance(w, W.QDoubleSpinBox)}
        values["side"] = self.side.currentText()
        self.invalidate()
        try:
            job = shape_job(self.shape.currentText(), values, self.h.w.coordValue.text())
            self.draft = self.h._load_job(job, self.profile.currentData())
            self.h.preview_only = self.draft
            self.note.setText(f"{len(job.contours)} contour(s). Inspect limits and geometry. "
                              "LOAD MAIN accepts the preview. Start separately.")
        except ValueError as exc:
            self.note.setText(str(exc))

    def valid(self):
        return (self.draft and self.draft == self.h.loaded_program
                and self.h.check.valid(self.draft) and self.h._can_prepare())

    def accept(self):
        if self.valid() and self.h.check.valid(self.draft, verify=True):
            self.h.preview_only = None
            self.h.w.mainTabs.setCurrentIndex(0)

    def save(self):
        from pathlib import Path
        if not self.valid() or not self.h.check.valid(self.draft, verify=True):
            return
        name, _ = W.QFileDialog.getSaveFileName(self, "Save a new job", Path(self.draft).name, "G-code (*.ngc)")
        if name:
            try:
                with Path(name).open("x") as dest:
                    dest.write(Path(self.draft).read_text())
                self.note.setText("Saved " + name)
            except OSError as error:
                self.note.setText(str(error))
