"""One offline sheet editor. Only explicit Load crosses the controller boundary."""

import copy
import json
from math import cos, radians, sin, isfinite
from pathlib import Path

from PyQt5 import QtWidgets as W, QtCore as C
from mesa_themes import THEMES, colors
from language import list_entry, options, put

from drawings import Plot, Sketch
from touch_mode import file_name
from metric_grid import number
import catalog
from gallery import Gallery
from pattern_panel import PatternPanel
from profiles_xy import NAMES, MODES, TRIANGLES, POLYGONS, check
from nesting import part, new_feature, SETTINGS, SEGMENT, pack, validate

NAMES = NAMES + tuple(catalog.LIBRARY)
Qt = C.Qt
LABELS = dict(
    x="X",
    y="Y",
    width="Width",
    height="Height",
    diameter="Diameter",
    radius="Radius",
    pitch="Pitch Ø",
    hole="Hole Ø",
    outer="Outside Ø",
    inner="Bore Ø",
    ex="End X",
    ey="End Y",
    mx="Through X",
    my="Through Y",
    arc_r="Signed R",
    a="Side a",
    b="Side b",
    c="Side c",
    sx="Origin X",
    sy="Origin Y",
    sw="Sheet W",
    sh="Sheet H",
    gap="Clear gap",
    small="Small Ø ≤",
    percent="Small F %",
    angle="Angle",
    rotate="Local angle",
    incline="Included",
    alpha="Angle A",
    beta="Angle B",
    ux="Local X",
    uy="Local Y",
    turns="Angles °",
    qty="Quantity",
    lead_in="Lead in",
    lead_out="Lead out",
    dx="Pitch X",
    dy="Pitch Y",
    tilt="Array",
    triangle="Solve",
    polygon="Size by",
    feed="F mm/min",
    treatment="Corner",
)
OPTIONS = dict(
    mode=MODES,
    triangle=TRIANGLES,
    polygon=POLYGONS,
    origin=("Datum", "Lower left"),
    side=("External", "Internal"),
    sense=("CCW", "CW"),
    treatment=("Sharp", "Round", "Chamfer"),
)
for i, title in enumerate(("Lower L", "Lower R", "Upper R", "Upper L")):
    OPTIONS["corner" + str(i)] = ("Sharp", "Round", "Chamfer", "Scoop")
    LABELS["corner" + str(i)] = title
    LABELS["r" + str(i)] = title + " R"
ANGLES = "angle rotate incline alpha beta start sweep bearing tilt".split()
COUNTS = "sides points holes qty rows columns".split()
ARRAY = dict(rows=1, columns=2, dx=120, dy=80, tilt=0)


OPTIONS.update({"@" + k: values for k, values in catalog.CHOICES.items()})
COUNTS.extend("@" + k for k in catalog.COUNTS)
ANGLES.extend("@" + k for k in catalog.ANGLES | catalog.SIGNED)


def fields(v, segment):
    if "spec" in v:
        return ["@" + k for k in catalog.LIBRARY[v["shape"]].defaults] + ["origin"]
    shape = v["shape"]
    keys = {
        "Rectangle": "width height",
        "Rounded rectangle": "width height radius",
        "Slot": "width height",
        "Ellipse": "width height",
        "Circle": "diameter",
        "Star": "outer inner points",
        "Polygon": "polygon diameter sides",
        "Gusset": "width height incline treatment radius",
        "Sector": "radius sweep",
        "Flange": "outer inner pitch hole holes start sweep",
        "Ring": "outer inner",
        "Bolt pattern": "pitch hole holes start sweep",
    }.get(shape, "").split()
    if shape == "Line / arc":
        mode = segment["mode"]
        keys = ["mode"] + ("length bearing" if "Polar" in mode else "ex ey").split()
        if mode == "Three points":
            keys += ["mx", "my"]
        if "radius" in mode:
            keys += ["arc_r", "sense"]
        return keys
    if shape == "Triangle":
        keys = ["triangle"] + ("width height", "a b c", "b c alpha", "c alpha beta", "a alpha beta")[
            TRIANGLES.index(v["triangle"])
        ].split()
    if shape not in ("Flange", "Ring", "Bolt pattern"):
        keys += ["side"]
    keys += ["origin"]
    if shape == "Rectangle":
        for i in range(4):
            keys.extend(("corner" + str(i), "r" + str(i)))
    return keys


def label(key, v):
    if key.startswith("@"):
        return catalog.field_label(catalog.LIBRARY[v["shape"]], key[1:])
    name = LABELS.get(key, key.capitalize())
    if v["shape"] == "Slot":
        name = dict(width="Overall L", height="End Ø").get(key, name)
    if v["shape"] == "Star" and key == "inner":
        name = "Root Ø"
    if v["shape"] == "Gusset":
        name = dict(width="Base", height="Leg").get(key, name)
    if key == "diameter" and v["shape"] == "Polygon":
        name = v["polygon"]
    if key in ANGLES:
        return name + " °"
    if (
        key in COUNTS
        or key in OPTIONS
        or key in ("mirror", "flip", "locked", "scale", "turns", "percent", "feed")
    ):
        return name
    return name + " mm"


class Calculation(C.QThread):
    def __init__(self, owner, nest):
        super().__init__(owner)
        self.version = owner.version
        self.state = copy.deepcopy(owner.state)
        self.nest = nest
        self.error = None
        self.layout = None

    def run(self):
        try:
            self.layout = (pack if self.nest else validate)(
                self.state["parts"], self.state["settings"], self.isInterruptionRequested
            )
        except Exception as exc:
            self.error = str(exc)


def row(layout):
    bar = W.QHBoxLayout()
    bar.setSpacing(3)
    layout.addLayout(bar)
    return bar


def button(bar, name, callback):
    b = W.QPushButton(name)
    b.setMinimumHeight(36)
    b.setMinimumWidth(max(35, b.fontMetrics().horizontalAdvance(name) + 8))
    b.clicked.connect(lambda: callback())
    bar.addWidget(b)
    return b


def combo(bar, slot):
    box = W.QComboBox()
    box.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
    box.setFixedHeight(37)
    bar.addWidget(box, 1)
    box.activated.connect(slot)
    return box


def fill(box, names, i):
    with C.QSignalBlocker(box):
        box.clear()
        options(box, names)
        box.setCurrentIndex(i)


def column(w):
    layout = W.QVBoxLayout(w)
    layout.setContentsMargins(2, 2, 2, 2)
    layout.setSpacing(3)
    return layout


class Dimension(W.QDoubleSpinBox):
    """The machine stylesheet supplies empty step buttons. Mark their direction."""

    def paintEvent(self, event):
        from PyQt5.QtGui import QPainter, QColor

        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(QColor(colors(self).accent))
        option = W.QStyleOptionSpinBox()
        self.initStyleOption(option)
        for button, text in ((W.QStyle.SC_SpinBoxUp, "+"), (W.QStyle.SC_SpinBoxDown, "−")):
            box = self.style().subControlRect(W.QStyle.CC_SpinBox, option, button, self)
            painter.drawText(box, Qt.AlignCenter, text)


class Conversation(W.QWidget):
    def __init__(self, handler):
        super().__init__()
        self.h = handler
        self.state = dict(parts=[part()], settings=SETTINGS.copy())
        self.i = self.j = self.k = self.seg = 0
        self.version = 0
        self.past, self.future = [], []
        self.worker = self.result = self.pending = None
        self.invalid = set()
        self.dirty = False
        self.prepared = self.restoring = self.started = False
        self.timer = C.QTimer(self, singleShot=True, interval=220)
        self.timer.timeout.connect(self.preview)
        base = Path(C.QStandardPaths.writableLocation(C.QStandardPaths.GenericDataLocation))
        self.backup = base / "mesa_v2" / ("simulation.json" if handler.simulation else "machine.json")
        self.canvas = W.QWidget()
        left = column(self.canvas)
        top = row(left)
        self.title = W.QLabel("  Job XY")
        self.title.setObjectName("sheetTitle")
        self.title.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        top.addWidget(self.title, 1)
        self.plot = Plot()
        self.grid = button(top, " Grid ", self.toggle_grid)
        self.grid.setCheckable(True)
        prefs = getattr(handler, "feed_settings", None)
        self.plot.grid = prefs.value("conversation_grid", True, type=bool) if prefs is not None else True
        self.grid.setChecked(self.plot.grid)
        self.nest_bounds = button(top, " Nest bounds ", self.select_bounds)
        self.nest_bounds.setCheckable(True)
        button(top, " − ", lambda: self.plot.zoom(0.8))
        button(top, " + ", lambda: self.plot.zoom(1.25))
        self.fit_sheet = button(top, " Fit Sheet ", lambda: self.plot.fit("sheet"))
        self.fit_job = button(top, " Fit Job ", lambda: self.plot.fit("job"))
        for action in (self.fit_sheet, self.fit_job, self.nest_bounds):
            action.setEnabled(False)
        left.addWidget(self.plot, 1)
        legend = row(left)
        self.legend = []
        for text, color in [
            ("Nominal", "#abb5ac"),
            ("Cut →", "#ffee06"),
            ("Pierce / lead / order", "#63e2e1"),
            ("Rapid", "#bb98ff"),
            ("Conflict", "#ff7460"),
        ]:
            tag = W.QLabel(text)
            self.legend.append(tag)
            tag.setStyleSheet("color:" + color)
            legend.addWidget(tag)
        self.report = W.QPlainTextEdit()
        self.report.setFixedHeight(64)
        self.report.setReadOnly(True)
        left.addWidget(self.report)
        self.parts = W.QListWidget()
        self.parts.setObjectName("shapeList")
        self.parts.setFixedHeight(108)
        self.parts.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        self.parts.currentRowChanged.connect(self.select)
        self.parts.itemSelectionChanged.connect(self.select_bounds)
        left.addWidget(self.parts)
        bar = row(left)
        for t, f in [
            ("COPY", self.duplicate),
            ("DELETE", self.delete),
            ("↑", lambda: self.reorder(-1)),
            ("↓", lambda: self.reorder(1)),
            ("GROUP ↑", self.group),
            ("SPLIT", self.split),
        ]:
            button(bar, t, f)
        self.edit_buttons = [bar.itemAt(i).widget() for i in range(bar.count())]
        self.stack = W.QStackedLayout(self)
        self.stack.setContentsMargins(0, 0, 0, 0)
        normal = W.QWidget()
        self.stack.addWidget(normal)
        self.gallery = Gallery(self)
        self.stack.addWidget(self.gallery)
        self.pattern_panel = PatternPanel(self)
        self.stack.addWidget(self.pattern_panel)
        layout = column(normal)
        bar = row(layout)
        button(bar, "Gallery", self.gallery.open)
        button(bar, "‹", lambda: self.choose((self.shape.currentIndex() - 1) % len(NAMES)))
        self.shape = combo(bar, self.choose)
        button(bar, "›", lambda: self.choose((self.shape.currentIndex() + 1) % len(NAMES)))
        self.add = button(bar, "ADD PART", self.append)
        button(bar, "UNDO", lambda: self.undo(False))
        button(bar, "REDO", lambda: self.undo(True))
        button(bar, " ? ", lambda: self.h.reference.open_page("making-parts.md"))
        self.sketch = Sketch()
        layout.addWidget(self.sketch)
        bar = row(layout)
        self.members = combo(bar, self.member)
        self.copies = combo(bar, self.instance)
        self.chain = combo(bar, self.segment)
        self.more = button(bar, "CONTINUE", self.extend)
        self.less = button(bar, "− SEG", self.shorten)
        button(bar, "Linear", lambda: self.pattern_panel.open("Linear"))
        button(bar, "Polar", lambda: self.pattern_panel.open("Polar"))
        self.tabs = W.QTabBar()
        for name in ("SHAPE", "PROCESS", "SHEET", "ARRAY"):
            self.tabs.addTab(name)
        self.tabs.currentChanged.connect(self.arrange)
        layout.addWidget(self.tabs)
        self.scroll = W.QScrollArea()
        self.scroll.setObjectName("dimensionForm")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll, 1)
        self.note = W.QLabel()
        self.note.setFixedHeight(42)
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        self.note.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        layout.addWidget(self.note)
        bar = row(layout)
        button(bar, "NEW", self.new)
        button(bar, "RESTORE", self.restore)
        button(bar, "PREVIEW", self.preview)
        button(bar, "NEST", lambda: self.preview(True))
        button(bar, "CANCEL", self.cancel)
        self.save_button = button(bar, "SAVE", self.save)
        self.load = button(bar, "LOAD MAIN", self.accept)
        self.array = ARRAY.copy()
        self.rebuild()

    def recolor(self):
        tone = colors(self)
        paints = ("#abb5ac", tone.cut, tone.pierce, "#bb98ff", "#ff7460")
        for tag, color in zip(self.legend, paints):
            tag.setStyleSheet("color:" + color + "; background:#101310" if tone is THEMES["industrial_light"]
                              else "color:" + color)
        self.gallery.recolor()
        self.sketch.update()
        self.plot.update()

    @property
    def current(self):
        return self.state["parts"][self.i]

    @property
    def v(self):
        return self.current["features"][self.k]

    @property
    def s(self):
        return self.state["settings"]

    def showEvent(self, event):
        if not self.started:
            self.started = True
            self.s["profile"] = self.h.active_profile_id
            self.rebuild()
            self.invalidate()
        else:
            if self.tabs.currentIndex() == 1:
                self.arrange()
            self.update_access(self.prepared)
        super().showEvent(event)

    def toggle_grid(self):
        self.plot.grid = self.grid.isChecked()
        self.plot.update()
        prefs = getattr(self.h, "feed_settings", None)
        if prefs is not None:
            prefs.setValue("conversation_grid", self.plot.grid)
            prefs.sync()

    def select_bounds(self):
        all_parts = self.nest_bounds.isChecked() or not self.parts.selectedItems()
        self.plot.selected = None if all_parts else (self.i, self.j)
        self.plot.update()

    def rebuild(self, keep_list=False):
        self.restoring = True
        self.i = max(0, min(self.i, len(self.state["parts"]) - 1))
        self.k = min(self.k, len(self.current["features"]) - 1)
        self.j = min(self.j, self.current["qty"] - 1)
        self.seg = min(self.seg, len(self.v["segments"]) - 1)
        if not keep_list:
            self.list_parts()
        self.select_bounds()
        fill(self.shape, NAMES, NAMES.index(self.v["shape"]))
        fill(
            self.members,
            [f"Feature {k + 1} • {v['shape']}" for k, v in enumerate(self.current["features"])],
            self.k,
        )
        fill(
            self.copies,
            [
                f"Copy {j + 1}" + (" • locked" if x and x[3] else "" if x else " • missing")
                for j, x in enumerate(self.current["places"])
            ],
            self.j,
        )
        fill(self.chain, [f"{i + 1} • {a['mode']}" for i, a in enumerate(self.v["segments"])], self.seg)
        for widget in (self.chain, self.more, self.less):
            widget.setVisible(self.v["shape"] == "Line / arc")
        self.restoring = False
        self.arrange()

    def list_parts(self):
        with C.QSignalBlocker(self.parts):
            self.parts.clear()
            for i, p in enumerate(self.state["parts"]):
                names = " + ".join(v["shape"] for v in p["features"])
                names += "".join(
                    "  • " + x["pattern"]["kind"] for x in [p, *p["features"]] if "pattern" in x
                )
                list_entry(self.parts, f"  {i + 1:02}     {p['qty']} ×   {names}")
            self.parts.setCurrentRow(self.i)
        self.select_bounds()

    def arrange(self):
        v = self.v
        self.inputs = {}
        self.invalid.clear()
        page = W.QWidget()
        grid = W.QGridLayout(page)
        grid.setContentsMargins(4, 3, 4, 3)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        seg = v["segments"][self.seg]
        self.shape_keys = fields(v, seg)
        mode = self.tabs.currentIndex()
        keys = (
            ["x", "y"] + self.shape_keys + ["ux", "uy", "rotate"],
            "feed kerf lead_in lead_out small percent".split(),
            "sw sh sx sy margin gap turns qty x y angle locked".split(),
            "scale angle mirror flip columns rows dx dy tilt".split(),
        )[mode]
        pos = 0
        if mode == 1:
            self.profile = W.QComboBox()
            self.profile.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
            self.profile.setFixedHeight(37)
            options(self.profile, ["No material • programmed feed"])
            for item in self.h.profiles:
                self.profile.addItem(item["name"], item["id"])
            self.profile.setCurrentIndex(self.profile.findData(self.s["profile"]))
            self.profile.activated.connect(lambda: self.change("profile", self.profile.currentData()))
            grid.addWidget(W.QLabel("Material"), 0, 0)
            grid.addWidget(self.profile, 0, 1, 1, 3)
            pos = 2
        for key in keys:
            value = self.value(key)
            if key in OPTIONS:
                control = W.QComboBox()
                fill(control, OPTIONS[key], OPTIONS[key].index(value))
                control.activated[int].connect(lambda i, k=key: self.change(k, OPTIONS[k][i]))
            elif isinstance(value, bool):
                control = W.QCheckBox()
                control.setChecked(value)
                control.toggled.connect(lambda val, k=key: self.change(k, val))
            elif key == "turns":
                control = W.QLineEdit(value)
                control.textEdited.connect(lambda val, k=key: self.change(k, val))
            else:
                control = Dimension()
                control.setDecimals(0 if key in COUNTS else 3)
                low = (
                    -6000
                    if key
                    in ANGLES
                    + ["x", "y", "ux", "uy", "sx", "sy", "ex", "ey", "mx", "my", "arc_r", "dx", "dy"]
                    else 0
                )
                if key in ("scale", "rows", "columns", "qty"):
                    low = 0.01 if key == "scale" else 1
                control.setRange(
                    low, 100 if key in ("scale", "percent") else 120 if key in COUNTS else 6000
                )
                control.setValue(value)
                control.valueChanged.connect(
                    lambda val, k=key: self.change(k, int(val) if k in COUNTS else val)
                )
                control.lineEdit().textChanged.connect(
                    lambda text, k=key, b=control: self.check_edit(k, b)
                )
                control.lineEdit().setProperty("dimension", key)
                control.lineEdit().installEventFilter(self)
            control.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
            control.setMinimumHeight(36)
            control.setProperty("dimension", key)
            control.installEventFilter(self)
            self.inputs[key] = control
            self.inputs[key].setAccessibleName(label(key, v))
            text = W.QLabel(label(key, v))
            if key.startswith("@"):
                text.setToolTip(catalog.LIBRARY[v["shape"]].hint)
                text.setStyleSheet("font-size:9pt")
            grid.addWidget(text, pos // 2, 2 * (pos % 2))
            grid.addWidget(control, pos // 2, 2 * (pos % 2) + 1)
            pos += 1
        if mode == 3:
            bar = W.QHBoxLayout()
            button(bar, "APPLY ARRAY", self.apply_array)
            grid.addLayout(bar, (pos + 1) // 2, 0, 1, 4)
        grid.setRowStretch((pos + 1) // 2 + 1, 1)
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        self.scroll.setWidget(page)
        self.sketch.active = ""
        self.update_variants()
        self.draw()

    def update_variants(self):
        if "spec" in self.v:
            enabled = catalog.active_fields(self.v["spec"])
            for k, control in self.inputs.items():
                if k.startswith("@"):
                    control.setEnabled(k[1:] in enabled)

    def check_edit(self, key, box):
        if self.inputs.get(key) is not box:
            return
        if not box.hasAcceptableInput():
            self.invalid.add(key)
            self.invalidate()
        elif key in self.invalid:
            self.invalid.remove(key)
            self.invalidate()

    def eventFilter(self, obj, event):
        if event.type() == C.QEvent.FocusIn:
            self.sketch.active = obj.property("dimension")
            self.draw()
        if event.type() == C.QEvent.Wheel and not obj.hasFocus():
            self.scroll.verticalScrollBar().setValue(
                self.scroll.verticalScrollBar().value() - event.angleDelta().y()
            )
            return True
        return False

    def draw(self):
        v = self.v
        self.sketch.v = v
        self.sketch.segment = self.seg
        keys = self.shape_keys + ["angle"]
        active = self.sketch.active
        if active and active in self.inputs and active not in keys:
            keys = keys + [active]
        self.sketch.labels = {
            k: (label(k, v), self.value(k))
            for k in keys
            if isinstance(self.value(k), (int, float)) and not isinstance(self.value(k), bool)
        }
        self.sketch.update()

    def source(self, key):
        if key in self.array:
            return self.array
        if key in self.s:
            return self.s
        if key in self.current:
            return self.current
        if key in SEGMENT:
            return self.v["segments"][self.seg]
        return self.v

    def value(self, key):
        if key in ("x", "y", "angle", "locked"):
            pose = self.current["places"][self.j] or [0, 0, 0, False]
            return pose[("x", "y", "angle", "locked").index(key)]
        if key.startswith("@"):
            return self.v["spec"][key[1:]]
        return self.source(key)[key]

    def remember(self):
        self.dirty = True
        self.past = self.past[-59:] + [copy.deepcopy(self.state)]
        self.future.clear()

    def change(self, key, value):
        if self.restoring or self.value(key) == value:
            return
        if key in self.array:
            self.array[key] = value
            return
        if key not in self.inputs or not self.inputs[key].property("touchContinue"):
            self.remember()
        if key in ("x", "y", "angle", "locked"):
            poses = self.current["places"]
            pose = poses[self.j] or [0, 0, 0, False]
            pose[("x", "y", "angle", "locked").index(key)] = value
            poses[self.j] = pose
        else:
            if key.startswith("@"):
                self.v["spec"][key[1:]] = value
                self.update_variants()
            else:
                self.source(key)[key] = value
        if key == "qty":
            self.current["places"] = (self.current["places"] + [None] * value)[:value]
            if self.j >= value:
                self.j = value - 1
                C.QTimer.singleShot(0, self.rebuild)
            self.list_parts()
        if key in ("qty", "locked", "x", "y", "angle"):
            fill(
                self.copies,
                [
                    f"Copy {j + 1}" + (" • locked" if x and x[3] else "" if x else " • missing")
                    for j, x in enumerate(self.current["places"])
                ],
                self.j,
            )
        if key in ("mode", "triangle", "polygon"):
            C.QTimer.singleShot(0, self.rebuild)
        self.draw()
        self.invalidate()

    def select(self, i):
        if i >= 0 and not self.restoring:
            self.i, self.j, self.k, self.seg = i, 0, 0, 0
            self.nest_bounds.setChecked(False)
            self.rebuild(keep_list=True)

    def member(self, i):
        self.k, self.seg = i, 0
        self.rebuild()

    def instance(self, i):
        self.j = i
        self.nest_bounds.setChecked(False)
        self.select_bounds()
        self.arrange()

    def segment(self, i):
        self.seg = i
        self.rebuild()

    def updated(self):
        self.rebuild()
        self.invalidate()

    def choose(self, i):
        if NAMES[i] == self.v["shape"]:
            return
        self.remember()
        self.current["features"][self.k] = dict(
            new_feature(NAMES[i]),
            **({"pattern": self.v["pattern"]} if "pattern" in self.v else {}),
            ux=self.v["ux"],
            uy=self.v["uy"],
            rotate=self.v["rotate"],
        )
        self.seg = 0
        self.tabs.setCurrentIndex(0)
        self.updated()

    def extend(self):
        self.remember()
        self.v["segments"].append(dict(SEGMENT, mode="Polar line", bearing=90))
        self.seg = len(self.v["segments"]) - 1
        self.updated()

    def shorten(self):
        if len(self.v["segments"]) > 1:
            self.remember()
            self.v["segments"].pop(self.seg)
            self.updated()

    def append(self):
        self.remember()
        self.state["parts"].append(part(x=self.value("x") + 120, y=self.value("y")))
        self.i, self.j, self.k, self.seg = len(self.state["parts"]) - 1, 0, 0, 0
        self.tabs.setCurrentIndex(0)
        self.updated()

    def duplicate(self):
        self.remember()
        p = copy.deepcopy(self.current)
        p.update(qty=1, places=[[self.value("x") + 120, self.value("y"), self.value("angle"), False]])
        self.i += 1
        self.j = 0
        self.state["parts"].insert(self.i, p)
        self.updated()

    def delete(self):
        if len(self.state["parts"]) > 1:
            self.remember()
            self.state["parts"].pop(self.i)
            self.k = self.j = self.seg = 0
            self.updated()

    def reorder(self, d):
        parts = self.state["parts"]
        if 0 <= self.i + d < len(parts):
            self.remember()
            parts.insert(self.i + d, parts.pop(self.i))
            self.i += d
            self.updated()

    def group(self):
        if not self.i:
            put(self.note, "Select the lower of two adjacent parts to group")
            return
        a, b = self.state["parts"][self.i - 1 : self.i + 1]
        if any(
            "pattern" in p
            or any("pattern" in v for v in p["features"])
            or p["qty"] != 1
            or not p["places"][0]
            or p["places"][0][3]
            or p["mirror"]
            or p["flip"]
            or p["scale"] != 1
            for p in (a, b)
        ):
            put(self.note, "Group unlocked single rows before scaling, reflection or patterns")
            return
        self.remember()
        x, y, angle, _ = a["places"][0]
        u, v, theta, _ = b["places"][0]
        for f in b["features"]:
            z = complex(u - x, v - y) + complex(f["ux"], f["uy"]) * complex(
                cos(radians(theta)), sin(radians(theta))
            )
            z *= complex(cos(radians(angle)), -sin(radians(angle)))
            f.update(ux=z.real, uy=z.imag, rotate=f["rotate"] + theta - angle)
            a["features"].append(f)
        self.state["parts"].pop(self.i)
        self.i -= 1
        self.k = len(a["features"]) - 1
        self.updated()

    def split(self):
        if "pattern" in self.current:
            put(self.note, "Explode the part pattern before splitting")
            return
        if len(self.current["features"]) > 1:
            self.remember()
            child = copy.deepcopy(self.current)
            child["features"] = [self.current["features"].pop(self.k)]
            self.state["parts"].insert(self.i + 1, child)
            self.i += 1
            self.k = 0
            self.updated()

    def apply_array(self):
        if "pattern" in self.current:
            put(self.note, "Use Linear or Polar to edit linked copies, or Explode first")
            return
        a = self.array
        if a["rows"] * a["columns"] > 120 or any(x and x[3] for x in self.current["places"]):
            put(self.note, "Array requires unlocked copies and at most 120 positions")
            return
        self.remember()
        t = radians(a["tilt"])
        x, y = self.value("x"), self.value("y")
        poses = []
        for r in range(a["rows"]):
            for c in range(a["columns"]):
                z = complex(c * a["dx"], r * a["dy"]) * complex(cos(t), sin(t))
                poses.append([x + z.real, y + z.imag, self.value("angle"), False])
        self.current.update(qty=len(poses), places=poses)
        self.j = 0
        self.updated()

    def undo(self, redo):
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if src:
            self.dirty = True
            dst.append(self.state)
            self.state = src.pop()
            self.updated()

    def invalidate(self):
        self.pending = None
        self.version += 1
        self.result = None
        self.plot.stale = True
        if min(self.s["sw"], self.s["sh"]) <= 0 or self.invalid.intersection(("sw", "sh", "sx", "sy")):
            self.plot.set_layout(None)
            self.plot.fit()
        self.fit_sheet.setEnabled(False)
        self.fit_job.setEnabled(False)
        self.nest_bounds.setEnabled(False)
        put(self.title, "  Job XY")
        put(self.report, "Review in progress • previous positions unverified", "report")
        self.plot.update()
        self.update_access(self.prepared)
        put(self.note, "Checking sheet…")
        if self.worker:
            self.worker.requestInterruption()
        if self.invalid:
            self.timer.stop()
            put(self.note, label(sorted(self.invalid)[0], self.v) + " • enter a valid value")
        else:
            self.timer.start()

    def preview(self, nest=False):
        self.timer.stop()
        self.invalidate()
        self.timer.stop()
        if self.invalid:
            return
        if self.worker:
            self.pending = nest
            return
        self.pending = None
        put(self.note,
            "Nesting…   CANCEL keeps the previous positions" if nest else "Checking geometry…"
        )
        self.worker = Calculation(self, nest)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def finish(self):
        w, self.worker = self.worker, None
        w.deleteLater()
        if w.version != self.version:
            if self.pending is not None and not self.timer.isActive():
                self.preview(self.pending)
            return
        if w.error:
            put(self.note, w.error)
            put(self.report, "STALE • " + w.error, "report")
            return
        if w.nest:
            self.remember()
            self.state = w.state
            self.rebuild()
            self.plot.fit()
        self.result = w.layout
        self.plot.set_layout(w.layout)
        self.fit_sheet.setEnabled(self.plot.stock.isValid())
        self.fit_job.setEnabled(bool(self.plot.traces))
        self.nest_bounds.setEnabled(bool(self.plot.traces))
        if not w.layout.valid:
            put(self.title, "  Job XY  •  EXPORT BLOCKED")
        elif len(w.layout.items) > 1:
            box = self.plot.nest
            title = f"  Job XY • Nest {number(box.width())} × {number(box.height())} mm"
            if self.title.fontMetrics().horizontalAdvance(title) + 4 <= min(250, self.title.width()):
                put(self.title, title)
        data = self.result
        reasons = data.errors + [f"#{i + 1} {msg}" for i, msg in data.missing.items()]
        put(self.note,
            reasons[0]
            if reasons
            else "Sheet checked • LOAD MAIN for limits. START still targets the loaded file."
        )
        from fabrication import process_mode

        chain = next(
            (f for part in self.state["parts"] for f in part["features"] if process_mode(f)), None
        )
        hint = "Placed / requested   •   drag to pan, wheel to zoom"
        if chain:
            spec = chain["spec"]
            hint = f"{spec['plate']} plate • scrap {spec['s']:g} mm • cyan pierce • yellow links • square exit"
        lines = list(reasons)
        if chain or not lines:
            lines.append(hint)
        if not reasons and any(
            "spec" in v or "pattern" in v or "pattern" in p
            for p in self.state["parts"]
            for v in p["features"]
        ):
            if not self.s["kerf"]:
                lines.append("Advisory • zero kerf gives an uncompensated cut")
            elif self.s["percent"] < 100 and any(c.slow for item in data.items for _, c in item.pairs):
                lines.append(f"Advisory • small circles use {self.s['percent']:g}% of feed")
        put(self.report, data.summary() + "\n" + "\n".join(lines), "report")
        self.update_access(self.prepared)

    def cancel(self):
        self.timer.stop()
        self.pending = None
        if not self.result:
            put(self.note, "Cancelled • Preview to revalidate")
        if self.worker:
            self.version += 1
            self.worker.requestInterruption()
            put(self.note, "Cancelled • Preview to revalidate")

    def shutdown(self):
        self.pattern_panel.shutdown()
        self.cancel()
        if self.worker:
            self.worker.wait()
        if self.dirty:
            if self.backup.exists():
                # Retain the previous unsaved session until a deliberate Restore.
                self.back_up(True)
            else:
                self.back_up()

    def update_access(self, allowed):
        self.prepared = allowed
        valid = bool(self.result and self.result.valid)
        self.load.setEnabled(valid and allowed)
        self.save_button.setEnabled(valid)
        self.add.setEnabled(valid)

    def job(self):
        check(self.result and self.result.valid, "Preview and correct the sheet first")
        check(
            self.s["profile"] is None or any(p["id"] == self.s["profile"] for p in self.h.profiles),
            "Material removed • select again",
        )
        return self.result.job(self.h.w.coordValue.text())

    def accept(self):
        try:
            job = self.job()
            self.h._load_job(job, self.s["profile"])
            self.h.w.mainTabs.setCurrentIndex(0)
        except ValueError as exc:
            put(self.note, str(exc))

    def back_up(self, archive=False):
        try:
            self.backup.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps(self.state).encode()
            target = self.backup
            if archive:
                stamp = C.QDateTime.currentDateTime().toString("yyyyMMdd-hhmmss-zzz")
                target = target.with_name(target.stem + "-" + stamp + ".json")
            out = C.QSaveFile(str(target))
            if not out.open(C.QIODevice.WriteOnly) or out.write(data) != len(data) or not out.commit():
                raise OSError(out.errorString())
            return True
        except OSError as exc:
            put(self.note, "Could not save draft • " + str(exc))
            return False

    def new(self):
        if W.QMessageBox.question(
            self, "New sheet", "Archive the current draft and start a new sheet?"
        ) == W.QMessageBox.Yes and self.back_up(True):
            self.remember()
            self.state = dict(parts=[part()], settings=dict(self.s))
            self.i = self.j = self.k = self.seg = 0
            self.updated()

    def restore(self):
        name, _ = file_name(
            self, "Open editable draft", str(self.backup), "Mesa draft (*.json)"
        )
        if not name:
            return
        try:
            data = json.loads(Path(name).read_text())
            validate_document(data)
            if self.dirty and not self.back_up(True):
                return
            self.remember()
            self.state = data
            self.i = self.j = self.k = self.seg = 0
            self.updated()
        except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
            put(self.note, "Cannot open draft • " + str(exc))

    def save(self):
        name, _ = file_name(
            self, "Save new program + editable draft", "sheet.ngc", "G-code (*.ngc)", save=True
        )
        if not name:
            return
        try:
            program = self.job().program()
            target = Path(name)
            if target.suffix.lower() != ".ngc":
                target = Path(name + ".ngc")
            check(not target.exists(), "Choose a new file name")
            with target.with_suffix(".json").open("x") as stream:
                json.dump(self.state, stream, indent=2)
            with target.open("x") as stream:
                stream.write(program)
            put(self.note, "Saved " + str(target))
            self.dirty = False
        except (ValueError, OSError) as exc:
            put(self.note, str(exc))


def validate_document(data):
    def verify(value, example, key=""):
        if isinstance(example, dict):
            check(isinstance(value, dict), "Unexpected document type")
            value = value.copy()
            if "features" in example or "shape" in example:
                if "pattern" in value:
                    from patterns import validate_spec

                    validate_spec(value.pop("pattern"))
                if "shape" in example and value.get("shape") in catalog.LIBRARY:
                    from fabrication import dimensions

                    check(type(value.get("spec")) is dict, "Missing dimensions")
                    dimensions(catalog.LIBRARY[value["shape"]], value.pop("spec"))
            check(value.keys() == example.keys(), "Unexpected fields")
            for k, v in example.items():
                verify(value[k], v, k)
        elif isinstance(example, list):
            check(isinstance(value, list) and 0 < len(value) <= 500, "Invalid list")
            if key == "places":
                for pose in value:
                    if pose is not None:
                        check(len(pose) == 4, "Invalid position")
                        for n, k, v in zip(pose, ("x", "y", "angle", "locked"), example[0]):
                            verify(n, v, k)
            else:
                for v in value:
                    verify(v, example[0])
        elif key == "profile":
            check(value is None or isinstance(value, (str, int)), "Invalid profile")
        elif isinstance(example, bool):
            check(type(value) == bool, key)
        elif isinstance(example, str):
            check(
                isinstance(value, str)
                and value in OPTIONS.get(key, NAMES if key == "shape" else (value,)),
                key,
            )
        else:
            check(type(value) in (int, float) and isfinite(value) and abs(value) <= 6000, key)
            if key in COUNTS:
                check(type(value) == int and 1 <= value <= 120, key)
            if key not in ANGLES + ["x", "y", "ex", "ey", "mx", "my", "arc_r", "ux", "uy", "sx", "sy"]:
                check(value >= 0, key)

    verify(data, dict(parts=[part()], settings=SETTINGS))
    for p in data["parts"]:
        check(len(p["places"]) == p["qty"] and 0.01 <= p["scale"] <= 100, "Invalid quantity or scale")
