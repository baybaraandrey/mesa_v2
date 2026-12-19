"""Touchscreen data entry for metric XY jobs."""
from PyQt5 import QtWidgets as W
from language import options
from cut_jobs import line_job, xy
from workspace import Conversation


def number(value, high=6000, low=0):
    spin = W.QDoubleSpinBox()
    spin.setRange(low, high)
    spin.setDecimals(3)
    spin.setValue(value)
    spin.setMinimumHeight(39)
    return spin


def materials(combo, handler):
    combo.clear()
    options(combo, ["None • programmed feed"])
    for p in handler.profiles:
        combo.addItem(p["name"], p["id"])
    combo.setCurrentIndex(max(0, combo.findData(handler.active_profile_id)))


def single_dialog(handler, start):
    dialog = W.QDialog(handler.w)
    dialog.setWindowTitle("SINGLE CUT • work coordinates")
    dialog.setMinimumWidth(470)
    layout = W.QFormLayout(dialog)
    direction, profile = W.QComboBox(), W.QComboBox()
    for axis in ("X+", "X-", "Y+", "Y-"):
        direction.addItem(axis, axis)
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
        _, end = line_job(start, direction.currentData(), length.value(), feed.value(), "")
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
        return direction.currentData(), length.value(), feed.value(), profile.currentData()
