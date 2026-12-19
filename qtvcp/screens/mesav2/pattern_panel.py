"""Temporary pattern edits. The job and undo stack change only on explicit Apply."""

from copy import deepcopy
from math import radians, degrees, fmod
from cmath import phase, rect
from PyQt5 import QtWidgets as W, QtGui as G, QtCore as C
from mesa_themes import colors
from language import options, put, tr

from profiles_xy import check, feature, qpoint
from drawings import arrow, pen, mark
import patterns as model
from metric_grid import number

Qt = C.Qt
NAMES = dict(
    nx="Columns",
    ny="Rows",
    dx="Value 1 mm",
    dy="Value 2 mm",
    mode="Distance 1",
    mode2="Distance 2",
    angle="Angle 1 °",
    angle2="Angle 2 °",
    reverse="Reverse 1",
    reverse2="Reverse 2",
    centred="Centre 1",
    centred2="Centre 2",
    stagger="Stagger mm",
    ax="Anchor ΔX",
    ay="Anchor ΔY",
    cx="Centre X",
    cy="Centre Y",
    radius="Size mm",
    measure="Size by",
    count="Count",
    start="Start °",
    clockwise="Clockwise",
    arc="Distribution",
    sweep="Sweep °",
    step="Step °",
    orient="Orientation",
    offset="Offset °",
)


class PatternPanel(W.QWidget):
    def __init__(self, e):
        super().__init__()
        from workspace import row, button, column

        self.e = e
        self.worker = None
        self.active = False
        self.serial = 0
        self.timer = C.QTimer(self, interval=150, singleShot=True)
        self.timer.timeout.connect(self.preview)
        base = column(self)
        top = row(base)
        self.title = W.QLabel()
        self.title.setObjectName("patternTitle")
        top.addWidget(self.title, 1)
        self.target = W.QComboBox()
        options(self.target, ["Repeat parts", "Repeat features"])
        self.target.setFixedHeight(36)
        self.target.activated.connect(self.configure)
        top.addWidget(self.target, 1)
        button(top, "Help", lambda: e.h.reference.open_page("shapes-patterns.md"))
        self.seed_info = W.QLabel()
        self.seed_info.setFixedHeight(42)
        self.seed_info.setWordWrap(True)
        self.seed_info.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        base.addWidget(self.seed_info)
        self.form = W.QScrollArea()
        self.form.setObjectName("dimensionForm")
        self.form.setWidgetResizable(True)
        base.addWidget(self.form, 1)
        bar = row(base)
        self.pick = button(bar, "Pick centre", self.picking)
        self.pick.setCheckable(True)
        self.from_seed = button(bar, "Use seed", self.use_seed)
        self.repeat = W.QComboBox()
        self.repeat.setFixedHeight(36)
        options(self.repeat,
            [
                "Repeat direction…",
                "Manual ↑",
                "Manual ↓",
                "Manual →",
                "Manual ←",
                "Auto left",
                "Auto right",
            ]
        )
        self.repeat.activated.connect(self.legacy)
        base.insertWidget(2, self.repeat)
        self.edge = W.QComboBox()
        self.edge.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        self.edge.setFixedHeight(36)
        self.edge.activated.connect(self.use_edge)
        bar.addWidget(self.edge, 1)
        self.axis = W.QComboBox()
        options(self.axis, ["Axis 1", "Axis 2"])
        self.axis.setMinimumWidth(90)
        self.axis.setFixedHeight(36)
        bar.addWidget(self.axis)
        button(bar, "Reset exclusions", self.reset)
        self.info = W.QLabel()
        self.info.setWordWrap(True)
        self.info.setFixedHeight(70)
        self.info.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        base.addWidget(self.info)
        bar = row(base)
        self.apply_btn = button(bar, "APPLY", self.apply)
        self.release = button(bar, "EXPLODE", self.explode)
        self.copy_btn = button(bar, "DUPLICATE", self.duplicate)
        button(bar, "CANCEL", self.cancel)
        e.plot.picked.connect(self.clicked)

    def open(self, kind):
        e = self.e
        if e.worker or e.invalid:
            put(e.note, "Finish the current geometry check first")
            return
        self.kind = kind
        self.selected = sorted({e.parts.row(x) for x in e.parts.selectedItems()} | {e.i})
        self.before = (
            e.plot.layout_data,
            e.plot.stale,
            e.plot.selected,
            e.plot.mode,
            e.plot.mag,
            e.plot.pan,
            e.plot.interval,
            e.report.toPlainText(),
        )
        self.was_pending = e.timer.isActive()
        e.timer.stop()
        self.active = True
        self.target.setCurrentIndex(
            int(
                len(self.selected) == 1
                and (
                    "pattern" in e.v
                    or (
                        "pattern" not in e.current
                        and (e.v["side"] == "Internal" or e.v["shape"][:2] in ("32", "33", "34", "35"))
                    )
                )
            )
        )
        self.target.setEnabled(len(self.selected) == 1)
        e.stack.setCurrentWidget(self)
        for item in e.edit_buttons + [e.parts]:
            item.setEnabled(False)
        e.plot.guide = self
        self.configure()

    def configure(self):
        e = self.e
        self.pick.setChecked(False)
        self.feat = bool(self.target.currentIndex())
        self.v = e.v if self.feat else None
        obj = e.v if self.feat else e.current
        existing = obj.get("pattern")
        self.p = (
            deepcopy(existing)
            if existing and existing["kind"] == self.kind
            else model.new(self.kind, self.v)
        )
        put(self.title, "  " + self.kind + (" • Edit" if existing else " • New"))
        put(self.seed_info,
            ("Replace " + existing["kind"] + ". " if existing and existing["kind"] != self.kind else "")
            + (
                "Feature " + str(e.k + 1)
                if self.feat
                else "Rows " + ", ".join(str(i + 1) for i in self.selected)
            )
            + "   •   Local XY mm, +X at 0°. Click a copy to suppress or restore."
        )
        self.release.setEnabled(bool(existing))
        self.copy_btn.setEnabled(bool(existing))
        self.pick.setVisible(self.kind == "Polar")
        self.from_seed.setVisible(self.kind == "Polar")
        self.repeat.setCurrentIndex(0)
        self.repeat.setVisible(self.kind == "Linear" and e.v["shape"][:2] in ("01", "02", "03"))
        for widget in (self.axis, self.edge):
            widget.setVisible(self.kind == "Linear")
        from workspace import Dimension

        page = W.QWidget()
        form = W.QGridLayout(page)
        form.setContentsMargins(4, 3, 4, 3)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(3, 1)
        self.controls = {}
        for k, val in self.p.items():
            if k not in NAMES:
                continue
            if k in model.CHOICES:
                w = W.QComboBox()
                options(w, model.CHOICES[k])
                w.setCurrentIndex(model.CHOICES[k].index(val))
                w.currentIndexChanged.connect(lambda i, key=k: self.change(key, model.CHOICES[key][i]))
            elif type(val) is bool:
                w = W.QCheckBox()
                w.setChecked(val)
                w.toggled.connect(lambda x, key=k: self.change(key, x))
            else:
                w = Dimension()
                count = k in model.COUNTS
                w.setDecimals(0 if count else 3)
                w.setRange(
                    1 if count else -100000, 1000 if k in ("nx", "ny") else 10000 if count else 100000
                )
                w.setValue(val)
                w.valueChanged.connect(
                    lambda x, key=k: self.change(key, int(x) if key in model.COUNTS else x)
                )
            w.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
            w.setFixedHeight(39)
            i = len(self.controls)
            form.addWidget(W.QLabel(NAMES[k]), i // 2, (i % 2) * 2)
            form.addWidget(w, i // 2, (i % 2) * 2 + 1)
            self.controls[k] = w
        form.setRowStretch(len(self.controls) // 2 + 1, 1)
        self.form.setWidget(page)
        self.edge.clear()
        options(self.edge, ["Use straight edge…"])
        self.edges = []
        self.seed_error = None
        try:
            self.base = deepcopy(e.state)
            self.row = e.i
            part = self.base["parts"][e.i]
            pose = part["places"][e.j]
            check(pose, "Place the seed first")
            if len(self.selected) > 1:
                check(
                    all(
                        self.base["parts"][i]["qty"] == 1
                        and "pattern" not in self.base["parts"][i]
                        and not self.base["parts"][i]["mirror"]
                        and not self.base["parts"][i]["flip"]
                        and self.base["parts"][i]["scale"] == 1
                        and self.base["parts"][i]["places"][0]
                        and not self.base["parts"][i]["places"][0][3]
                        for i in self.selected
                    ),
                    "Select placed, unscaled, unlocked single rows",
                )
                for i in reversed(self.selected):
                    if i == e.i:
                        continue
                    other = self.base["parts"].pop(i)
                    if i < e.i:
                        self.row -= 1
                    x, y, t, _ = other["places"][0]
                    for f in other["features"]:
                        check("pattern" not in f, "Group feature patterns before selecting rows")
                        z = (
                            complex(x - pose[0], y - pose[1]) + model.seed(f) * rect(1, radians(t))
                        ) * rect(1, -radians(pose[2]))
                        f.update(ux=z.real, uy=z.imag, rotate=f["rotate"] + t - pose[2])
                        part["features"].append(f)
            self.part = part
            self.obj = part["features"][e.k] if self.feat else part
            self.obj.pop("pattern", None)
            settings = dict(e.s, kerf=0, lead_in=0, lead_out=0)
            self.curves = (
                feature(self.obj, 1, settings)
                if self.feat
                else model.resolve(dict(part, scale=1), settings)
            )
            for n, c in self.curves:
                a = n.start
                for b, o, _ in n.segments:
                    if o is None and len(self.edges) < 128:
                        theta = degrees(phase(b - a))
                        self.edges.append(theta)
                        options(self.edge, [f"Edge {len(self.edges)}   {theta:.2f}°"])
                    a = b
        except (ValueError, ArithmeticError) as err:
            self.seed_error = str(err)
        self.schedule()

    def use_seed(self):
        z = model.anchor(self.p, self.v) - complex(self.p["cx"], self.p["cy"])
        self.controls["radius"].setValue(abs(z) * (2 if self.p["measure"] == "PCD" else 1))
        self.controls["start"].setValue(degrees(phase(z)))

    def legacy(self, i):
        if not i or self.seed_error:
            return
        spec = self.e.v["spec"]
        gap = (self.e.s["gap"] + 2 * self.e.s["kerf"] + 0.1) / self.part["scale"]
        width = spec.get("w", spec.get("od", spec.get("d")))
        h = spec.get("h", width)
        pitch = width + gap
        angle = (0, 90, -90, 0, 180, 90, 90)[i]
        self.controls["mode"].setCurrentIndex(model.CHOICES["mode"].index("Pitch"))
        self.controls["angle"].setValue(angle)
        self.controls["dx"].setValue((h if abs(angle) == 90 else width) + gap)
        self.controls["nx"].setValue(max(2, self.p["nx"]))
        self.controls["ny"].setValue(1)
        self.controls["stagger"].setValue(0)
        self.controls["reverse"].setChecked(False)
        self.controls["reverse2"].setChecked(False)
        if i > 4 and "w" not in spec:
            self.controls["mode2"].setCurrentIndex(model.CHOICES["mode2"].index("Pitch"))
            self.controls["angle"].setValue(0)
            self.controls["angle2"].setValue(90)
            self.controls["nx"].setValue(1)
            self.controls["ny"].setValue(4)
            self.controls["dy"].setValue(pitch * 3**0.5 / 2)
            self.controls["stagger"].setValue(pitch / 2 * (-1 if i == 5 else 1))

    def use_edge(self, i):
        if i:
            self.controls["angle2" if self.axis.currentIndex() else "angle"].setValue(self.edges[i - 1])

    def change(self, k, v):
        if k == "measure" and v != self.p[k]:
            self.controls["radius"].setValue(self.p["radius"] * (2 if v == "PCD" else 0.5))
        self.p[k] = v
        self.schedule()

    def picking(self):
        if self.pick.isChecked():
            put(self.info, "Click a centre in Job XY. The current anchor stays in place.")

    def reset(self):
        self.p["skip"] = []
        self.schedule()

    def schedule(self):
        self.serial += 1
        self.apply_btn.setEnabled(False)
        if self.worker:
            self.worker.requestInterruption()
        self.hits = []
        self.poses = []
        self.skipped = set(self.p["skip"])
        self.e.plot.stale = True
        self.e.plot.update()
        put(self.e.report, "Pattern preview • checking", "report")
        try:
            check(not self.seed_error, self.seed_error)
            self.poses = model.placements(self.p, self.v, self.curves)
            p = self.p
            active = sum(key not in self.skipped for key, _, _ in self.poses)
            text = f"{active} active / {len(self.poses)} requested"
            if self.kind == "Linear":
                a, b = [model.pitch(p, second, self.curves, 1)[1] for second in (False, True)]
                text += f"   •   Pitch {number(a)} × {number(b)} mm"
            else:
                text += f"   •   Seed shift {number(abs(self.poses[0][1] - model.anchor(p, self.v)))} mm"
                for key in ("sweep", "step"):
                    self.controls[key].setEnabled(
                        p["arc"] == ("Partial arc" if key == "sweep" else "Angle step")
                    )
            self.summary = text
            put(self.info, text + "\nChecking…")
            self.timer.start()
        except (ValueError, ArithmeticError) as err:
            self.timer.stop()
            put(self.info, str(err))
            put(self.e.report, "Pattern invalid • " + str(err), "report")

    def preview(self):
        if self.worker:
            self.timer.start()
            return
        from workspace import Calculation

        self.obj["pattern"] = deepcopy(self.p)
        self.worker = Calculation(self.e, False)
        self.worker.state = deepcopy(self.base)
        self.worker.version = self.serial
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def finish(self):
        w, self.worker = self.worker, None
        w.deleteLater()
        if not self.active or w.version != self.serial:
            return
        error = w.error
        if w.layout:
            self.e.plot.set_layout(w.layout)
            self.e.plot.selected = (self.row, self.e.j)
            if len(self.poses) < 1000:
                self.hits = [
                    (tr.feature_key[1] if self.feat else tr.owner, tr)
                    for tr in self.e.plot.traces
                    if tr.key == (self.row, self.e.j)
                    if not self.feat or (tr.feature_key and tr.feature_key[0] == self.e.k)
                ]
            error = next(iter(w.layout.errors), None) or next(iter(w.layout.missing.values()), None)
            self.e.fit_job.setEnabled(bool(w.layout.items))
            self.e.fit_sheet.setEnabled(True)
        # A valid local pattern can be placed by NEST even if the current pose is outside.
        self.apply_btn.setEnabled(w.layout is not None)
        put(self.info,
            self.summary + "\n" + (error or "Ready • Apply keeps instances linked to the seed")
        )
        put(self.e.report,
            "Pattern preview   •   "
            + self.summary
            + "\n"
            + (error or "Dashed construction marks are omitted from output."), "report"
        )

    def world(self, z, reverse=False):
        a = self.part
        x, y, t, _ = a["places"][self.e.j]
        u = rect(a["scale"], radians(t))
        origin = complex(x, y)
        if reverse:
            z = (z - origin) / u
        z = complex(-z.real if a["mirror"] else z.real, -z.imag if a["flip"] else z.imag)
        return z if reverse else origin + u * z

    def clicked(self, z):
        if not self.active or self.seed_error:
            return
        z = self.world(z, True)
        if self.pick.isChecked():
            self.pick.setChecked(False)
            self.p.update(cx=z.real, cy=z.imag)
            delta = model.anchor(self.p, self.v) - z
            self.p.update(
                radius=abs(delta) * (2 if self.p["measure"] == "PCD" else 1), start=degrees(phase(delta))
            )
            for k in ("cx", "cy", "start", "radius"):
                with C.QSignalBlocker(self.controls[k]):
                    self.controls[k].setValue(self.p[k])
                self.p[k] = self.controls[k].value()
            self.schedule()
        elif self.poses:
            key, pos, _ = min(self.poses, key=lambda item: abs(z - item[1]))
            if abs(z - pos) * self.part["scale"] * self.e.plot.camera().scale > 14:
                hit = next((k for k, tr in self.hits if tr.nominal.contains(qpoint(self.world(z)))), None)
                if hit is None:
                    return
                key = hit
            self.skipped.symmetric_difference_update([key])
            self.p["skip"] = sorted(self.skipped)
            self.schedule()

    def overlay(self, p, cam):
        tone = colors(self.e)
        if not self.poses:
            return

        def screen(z):
            return cam.screen(self.world(z))

        start = screen(self.poses[0][1])
        pen(p, tone.pierce, 1, Qt.DashLine)
        for key, trace in self.hits:
            if key and cam.view.intersects(cam.transform.mapRect(trace.bounds)):
                p.drawPath(cam.transform.map(trace.nominal))
        pen(p, tone.pierce, 1, Qt.DashLine)
        if self.kind == "Polar":
            center = complex(self.p["cx"], self.p["cy"])
            mid = screen(center)
            r = abs(start - mid)
            p.drawEllipse(qpoint(mid), r, r)
            p.drawText(qpoint(mid + 10 + 16j), f"R {number(abs(self.poses[0][1] - center))} mm")
            p.drawLine(qpoint(mid), qpoint(start))
            mark(p, mid, 8)
            if len(self.poses) > 1:
                end = screen(self.poses[1][1])
                p.drawLine(qpoint(mid), qpoint(end))
                step = model.polar_step(self.p)
                reflected = self.part["mirror"] != self.part["flip"]
                a = radians(fmod(step, 360)) * (1 if reflected else -1)
                p.drawText(qpoint(mid + 10 + 32j), tr(self.info, f"Step {number(step)}°"))
                arc = [mid + (start - mid) * 0.45 * rect(1, a * i / 24) for i in range(25)]
                p.drawPolyline(G.QPolygonF([qpoint(z) for z in arc]))
                arrow(p, arc[-2], arc[-1])
        else:
            for i in ([1] if self.p["nx"] > 1 else []) + [self.p["nx"]]:
                if 0 < i < len(self.poses):
                    end = screen(self.poses[i][1])
                    p.drawLine(qpoint(start), qpoint(end))
                    arrow(p, start, end)
                    text = number(abs(self.poses[i][1] - self.poses[0][1])) + " mm"
                    p.drawText(qpoint((start + end) / 2 + 6 - 7j), text)
        pen(p, tone.cut, 2)
        mark(p, start, 8)
        p.drawEllipse(qpoint(start), 10, 10)
        pen(p, tone.pierce, 1)
        if len(self.poses) >= 1000 and not self.skipped:
            return
        for key, z, _ in self.poses:
            if len(self.poses) >= 1000 and key not in self.skipped:
                continue
            at = screen(z)
            if not cam.view.contains(qpoint(at)):
                continue
            if key in self.skipped:
                p.drawLine(qpoint(at - 6 - 6j), qpoint(at + 6 + 6j))
                p.drawLine(qpoint(at + 6 - 6j), qpoint(at - 6 + 6j))
            elif len(self.poses) < 1000:
                p.drawEllipse(qpoint(at), 5, 5)

    def shutdown(self):
        self.active = False
        self.timer.stop()
        if self.worker:
            self.worker.requestInterruption()
            self.worker.wait()

    def leave(self):
        e = self.e
        self.active = False
        self.serial += 1
        self.timer.stop()
        if self.worker:
            self.worker.requestInterruption()
        e.plot.guide = None
        e.stack.setCurrentIndex(0)
        for item in e.edit_buttons + [e.parts]:
            item.setEnabled(True)
        e.fit_sheet.setEnabled(bool(e.result))
        e.fit_job.setEnabled(bool(e.result and e.result.items))

    def cancel(self):
        e = self.e
        self.leave()
        data, stale, e.plot.selected, e.plot.mode, e.plot.mag, e.plot.pan, e.plot.interval, report = (
            self.before
        )
        e.plot.set_layout(data)
        e.plot.stale = stale
        put(e.report, report, "report")
        if self.was_pending:
            e.timer.start()

    def apply(self):
        if not self.apply_btn.isEnabled():
            return
        e = self.e
        self.leave()
        e.remember()
        e.state = self.base
        e.i = self.row
        e.updated()

    def explode(self):
        e = self.e
        try:
            items = model.explode(e.current, e.k if self.feat else None)
            target = e.current["features"] if self.feat else e.state["parts"]
            i = e.k if self.feat else e.i
            check(len(target) + len(items) <= 501, "Explode exceeds 500 editor rows")
        except (ValueError, ArithmeticError) as error:
            put(self.info, str(error))
            return
        self.leave()
        e.remember()
        target[i : i + 1] = items
        e.updated()

    def duplicate(self):
        e = self.e
        self.leave()
        if not self.feat:
            e.duplicate()
        else:
            e.remember()
            v = deepcopy(e.v)
            v["ux"] += 20
            if v["pattern"]["kind"] == "Polar":
                v["pattern"]["cx"] += 20
            e.current["features"].append(v)
            e.k = len(e.current["features"]) - 1
            e.updated()
