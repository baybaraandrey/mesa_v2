"""Offline job and dimension views. No motion bounds or machine state here."""

from cmath import phase, rect
from math import isfinite, radians
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from mesa_themes import colors
from language import tr
from profiles_xy import generate, qpoint, outline
from nesting import new_feature
from metric_grid import indices, number, spacing

Qt = C.Qt
INK, GREY, RED = "#101310", "#abb5ac", "#ff7460"


def pen(p, color, width=1, style=Qt.SolidLine):
    p.setPen(G.QPen(G.QColor(color), width, style))


def arrow(p, a, b, size=7):
    if abs(a - b) < 0.1:
        return
    d = (a - b) * size / abs(a - b)
    p.drawLine(qpoint(b), qpoint(b + d * (1 + 0.45j)))
    p.drawLine(qpoint(b), qpoint(b + d * (1 - 0.45j)))


def mark(p, z, size=5):
    p.drawLine(qpoint(z - size), qpoint(z + size))
    p.drawLine(qpoint(z - size * 1j), qpoint(z + size * 1j))


def label(p, z, text):
    w = p.fontMetrics().horizontalAdvance(text) + 6
    box = C.QRectF(z.real - w / 2, z.imag - 10, w, 20)
    p.fillRect(box, G.QColor(INK))
    p.drawText(box, Qt.AlignCenter, text)


class Camera:
    """Job millimetres to logical pixels, including the ruler insets."""

    def __init__(self, view, frame, mag, pan):
        self.view = view
        self.middle = complex(view.center().x(), view.center().y())
        self.scale = mag * min(
            (view.width() - 56) / max(frame.width(), 0.01),
            (view.height() - 56) / max(frame.height(), 0.01),
        )
        center = complex(frame.center().x(), frame.center().y())
        self.zero = self.middle + pan - center.conjugate() * self.scale
        self.transform = G.QTransform(self.scale, 0, 0, -self.scale, self.zero.real, self.zero.imag)

    def screen(self, z):
        return self.zero + self.scale * z.conjugate()

    def world(self, point):
        return ((point - self.zero) / self.scale).conjugate()


class Trace:
    """Cache existing transformed curves once per completed preview."""

    def __init__(self, nominal, cut, item):
        self.key, self.error = item.key, item.error
        self.owner = cut.owner
        self.feature_key = cut.feature_key
        self.plate_guide = cut.plate_guide
        self.drill = (
            cut.inside
            and len(cut.segments) == 1
            and cut.segments[0][1] is not None
            and cut.entry is None
            and cut.exit is None
        )
        # Curve.points includes exact circular extrema after rotation/reflection.
        self.points = cut.points()
        self.cut = outline(self.points)
        self.nominal = (
            self.cut
            if nominal.start == cut.start and nominal.segments == cut.segments
            else outline(nominal.points())
        )
        a, b = self.points[0], self.points[-1]
        self.entry = a if cut.entry is None else cut.entry
        self.exit = b if cut.exit is None else cut.exit
        before, after = cut.lead_points()
        self.leads = outline(before + [a])
        self.leads.addPath(outline([b] + after))
        self.bounds = self.nominal.boundingRect().united(self.cut.boundingRect())
        # A point-sized QRectF is ignored by united (including equal lead endpoints).
        for z in before + after:
            self.bounds.setCoords(
                min(self.bounds.left(), z.real),
                min(self.bounds.top(), z.imag),
                max(self.bounds.right(), z.real),
                max(self.bounds.bottom(), z.imag),
            )


def edge_distances(stock, box):
    # QRectF.top() is minimum Y in job space.
    return (
        box.left() - stock.left(),
        stock.right() - box.right(),
        box.top() - stock.top(),
        stock.bottom() - box.bottom(),
    )


class Plot(W.QWidget):
    picked = C.pyqtSignal(object)
    guide = None
    press = None
    LEFT, BOTTOM, STATUS = 74, 27, 64

    def __init__(self):
        super().__init__()
        self.grid = True
        self.pointer = self.drag = None
        self.selected = None
        self.setMouseTracking(True)
        self.setMinimumHeight(180)
        self.fit()
        self.set_layout(None)

    def set_layout(self, data):
        self.layout_data = data
        self.stale = data is None
        self.stock = self.job = self.nest = C.QRectF()
        self.bounds, self.traces = {}, []
        self.rapids = G.QPainterPath()
        if data:
            s = data.settings
            if (
                all(s.get(k) is not None and isfinite(s[k]) for k in ("sw", "sh", "sx", "sy"))
                and min(s["sw"], s["sh"]) > 0
            ):
                self.stock = C.QRectF(s["sx"], s["sy"], s["sw"], s["sh"])
            previous = None
            for item in data.items:
                for n, c in item.pairs:
                    trace = Trace(n, c, item)
                    if previous is not None:
                        self.rapids.moveTo(qpoint(previous))
                        self.rapids.lineTo(qpoint(trace.entry))
                    previous = trace.exit
                    self.traces.append(trace)
                    box = trace.nominal.boundingRect()
                    self.bounds[item.key] = self.bounds.get(item.key, C.QRectF()).united(box)
                    self.nest = self.nest.united(box)
                    self.job = self.job.united(trace.bounds)
        if (self.mode == "job" and not self.traces) or (
            self.mode == "sheet" and not self.stock.isValid()
        ):
            self.fit()
        self.update()

    def camera(self):
        view = C.QRectF(self.rect()).adjusted(self.LEFT, 0, 0, -self.BOTTOM - self.STATUS)
        if min(view.width(), view.height()) <= 56:
            return None
        frame = {"sheet": self.stock, "job": self.job}.get(self.mode, self.stock.united(self.job))
        if frame.isNull():
            frame = C.QRectF(-300, -200, 600, 400)
        cam = Camera(view, frame, self.mag, self.pan)
        if cam.scale > 0 and all(map(isfinite, (cam.scale, cam.zero.real, cam.zero.imag))):
            return cam

    def fit(self, mode="both"):
        self.mode, self.mag, self.pan = mode, 1, 0j
        self.interval = None
        self.update()

    def zoom(self, factor, anchor=None):
        cam = self.camera()
        if cam is None or not isfinite(factor) or factor <= 0:
            return
        if anchor is None:
            anchor = cam.middle
        mag = min(5000, max(0.25, self.mag * factor))
        self.pan += (anchor - cam.middle - self.pan) * (1 - mag / self.mag)
        self.mag = mag
        self.update()

    def wheelEvent(self, event):
        point = event.position()
        cam = self.camera()
        if event.angleDelta().y() and cam and cam.view.contains(point):
            self.pointer = complex(point.x(), point.y())
            self.zoom(1.25 if event.angleDelta().y() > 0 else 0.8, self.pointer)

    def mousePressEvent(self, event):
        cam = self.camera()
        if cam and cam.view.contains(event.localPos()):
            self.press = complex(event.x(), event.y())
            self.drag = self.press - self.pan

    def mouseReleaseEvent(self, event):
        cam = self.camera()
        pos = complex(event.x(), event.y())
        if self.guide and self.press is not None and abs(pos - self.press) < 4 and cam:
            self.pan = self.press - self.drag
            self.picked.emit(self.camera().world(pos))
        self.press = self.drag = None

    def mouseMoveEvent(self, event):
        self.pointer = complex(event.localPos().x(), event.localPos().y())
        if event.buttons() and self.drag is not None:
            self.pan = self.pointer - self.drag
            self.update()
        self.update(self.cursor_rect())

    def leaveEvent(self, event):
        self.pointer = None
        self.update(self.cursor_rect())

    def cursor_rect(self):
        return C.QRect(self.width() - 253, self.height() - self.STATUS + 1, 245, 20)

    def paintEvent(self, event):
        p = G.QPainter(self)
        cam = self.camera()
        font = G.QFont("DejaVu Sans Mono")
        font.setPixelSize(12)
        p.setFont(font)
        # A hover invalidates only this fixed strip, with no path or grid redraw.
        cursor = self.cursor_rect()
        if not cursor.contains(event.rect()):
            p.fillRect(self.rect(), G.QColor(INK))
            if cam is not None:
                self.draw_view(p, cam)
        p.fillRect(cursor, G.QColor("#191e19"))
        if cam and self.pointer is not None and cam.view.contains(qpoint(self.pointer)):
            z = cam.world(self.pointer)
            pen(p, "#c8d4ce")
            p.drawText(
                cursor, Qt.AlignRight | Qt.AlignVCenter, f"X {number(z.real)}  Y {number(z.imag)} mm"
            )

    def draw_view(self, p, cam):
        v = cam.view
        self.interval = spacing(cam.scale, max(v.width(), v.height()), self.interval)
        if not self.interval:
            return
        box = self.nest if self.selected is None and self.traces else self.bounds.get(self.selected)
        if self.stale:
            box = None
        p.save()
        p.setClipRect(v)
        sheet = cam.transform.mapRect(self.stock)
        if self.stock.isValid():
            p.fillRect(sheet, G.QColor("#20281f"))
        axes = self.axes(cam)
        if self.grid:
            for major, outside, inside in [(False, "#1c201d", "#303830"), (True, "#303631", "#465048")]:
                lines = [line for line, _, large, _ in axes if large == major]
                pen(p, outside)
                p.drawLines(lines)
                if self.stock.isValid():
                    p.save()
                    p.setClipRect(sheet, Qt.IntersectClip)
                    pen(p, inside)
                    p.drawLines(lines)
                    p.restore()
        p.setRenderHint(G.QPainter.Antialiasing)
        occupied = self.draw_sheet(p, cam, sheet)
        self.draw_traces(p, cam, occupied)
        if self.guide:
            self.guide.overlay(p, cam)
        p.restore()
        self.draw_rulers(p, cam, axes, box)
        self.draw_status(p, cam, box)

    def axes(self, cam):
        """The same lines feed grid and rulers, even when Grid is off."""
        v, step = cam.view, self.interval
        low = cam.world(complex(v.left(), v.bottom()))
        high = cam.world(complex(v.right(), v.top()))
        axes = []
        for x, a, b in ((True, low.real, high.real), (False, low.imag, high.imag)):
            for major, interval in ((True, step.major), (False, step.minor)):
                for index in indices(a, b, interval):
                    if not major and index % step.divisions == 0:
                        continue
                    value = index * interval
                    if x:
                        px = cam.screen(value).real
                        line = C.QLineF(px, v.top(), px, v.bottom())
                    else:
                        py = cam.screen(value * 1j).imag
                        line = C.QLineF(v.left(), py, v.right(), py)
                    axes.append((line, value, major, x))
        return axes

    def draw_rulers(self, p, cam, axes, box):
        tone = colors(self)
        v = cam.view
        x0, y0 = v.left(), v.bottom()
        pen(p, "#77857b")
        p.drawLine(C.QLineF(x0, 0, x0, y0))
        p.drawLine(C.QLineF(x0, y0, v.right(), y0))
        step = self.interval
        fm = p.fontMetrics()
        pen(p, GREY)
        p.drawText(C.QRectF(0, 0, 38, 18), Qt.AlignCenter, "Y " + step.unit)
        p.drawText(C.QRectF(0, y0, x0, self.BOTTOM), Qt.AlignCenter, "X " + step.unit)
        last = {True: x0, False: y0}
        for line, value, major, x in axes:
            px, py = line.x1(), line.y1()
            length = 7 if major else 3
            pen(p, "#98a49c" if major else "#566159")
            p.drawLine(C.QLineF(px, y0, px, y0 + length) if x else C.QLineF(x0 - length, py, x0, py))
            if not major:
                continue
            text = step.label(value)
            width = fm.horizontalAdvance(text) + 4
            if x:
                r = C.QRectF(px - width / 2, y0 + 8, width, 17)
                if r.left() < last[x] or r.right() > v.right():
                    continue
                last[x] = r.right() + 4
            else:
                r = C.QRectF(x0 - 9 - width, py - 9, width, 18)
                if r.left() < 0 or r.top() < 18 or r.bottom() > last[x]:
                    continue
                last[x] = r.top() - 3
            pen(p, tone.pierce if value == 0 else "#c1ccc3")
            p.drawText(r, Qt.AlignCenter, text)
        if box is not None:
            proj = cam.transform.mapRect(box)
            pen(p, tone.cut, 2)
            for x in (proj.left(), proj.right()):
                if x0 <= x < v.right():
                    p.drawLine(C.QLineF(x, y0, x, y0 + 7))
            for y in (proj.top(), proj.bottom()):
                if v.top() <= y < y0:
                    p.drawLine(C.QLineF(x0 - 7, y, x0, y))

    def draw_sheet(self, p, cam, sheet):
        tone = colors(self)
        v, z = cam.view, cam.zero
        origin = C.QRectF(z.real - 23, z.imag - 35, 57, 57) if v.contains(qpoint(z)) else C.QRectF()
        occupied = [origin]
        if self.stock.isValid():
            s = self.layout_data.settings
            m = s["margin"] * cam.scale
            pen(p, GREY)
            p.drawRect(sheet)
            pen(p, "#77806c", 1, Qt.DashLine)
            p.drawRect(sheet.adjusted(m, m, -m, -m))
            pen(p, GREY)
            text = tr(self, "Sheet") + f"  {number(s['sw'])} × {number(s['sh'])} mm"
            r = C.QRectF(0, 0, p.fontMetrics().horizontalAdvance(text) + 6, 20)
            r.moveCenter(sheet.center())
            r.moveBottom(sheet.top() - 3)
            if v.contains(r) and not r.intersects(origin):
                p.drawText(r, Qt.AlignCenter, text)
                occupied.append(r)
            if s["sx"] or s["sy"]:
                pen(p, tone.pierce, 2)
                corner = sheet.bottomLeft()
                p.drawRect(C.QRectF(corner.x() - 3, corner.y() - 3, 6, 6))
                text = tr(self, "Sheet") + f" X {number(s['sx'])}  Y {number(s['sy'])} mm"
                r = C.QRectF(
                    corner.x() + 6, corner.y() + 2, p.fontMetrics().horizontalAdvance(text) + 6, 20
                )
                if r.intersects(origin):
                    r.moveLeft(origin.right() + 3)
                if v.contains(r):
                    p.drawText(r, Qt.AlignCenter, text)
                    occupied.append(r)
        if not origin.isNull():
            pen(p, tone.pierce, 1.5)
            mark(p, z, 5)
            for direction, name in ((1, "X"), (-1j, "Y")):
                end = z + direction * 17
                p.drawLine(qpoint(z), qpoint(end))
                arrow(p, z, end, 4)
                r = C.QRectF(0, 0, 12, 16)
                r.moveCenter(qpoint(z + direction * 26))
                if v.contains(r):
                    p.drawText(r, Qt.AlignCenter, name)
            r = C.QRectF(z.real - 21, z.imag + 4, 20, 16)
            if v.contains(r):
                p.drawText(r, Qt.AlignCenter, "0")
        return occupied

    def draw_traces(self, p, cam, occupied):
        tone = colors(self)
        pen(p, "#bb98ff", 1, Qt.DashLine)
        p.drawPath(cam.transform.map(self.rapids))
        nominal = G.QPen(G.QColor(GREY), 3)
        pierce = G.QPen(G.QColor(tone.pierce), 2)
        cuts = {
            (error, selected): G.QPen(G.QColor(RED if error else tone.cut), 1.6 if selected else 1)
            for error in (True, False)
            for selected in (True, False)
        }
        # Batch sub-marker-size holes in dense views. Zoom restores outlines, arrows and pierces.
        dots = {}
        for order, trace in enumerate(self.traces, 1):
            extent = cam.transform.mapRect(trace.bounds)
            if not cam.view.intersects(extent.adjusted(-5, -5, 5, 5)):
                continue
            if trace.drill and len(self.traces) > 1000 and extent.width() < 4:
                dots.setdefault(bool(trace.error), []).append(extent.center())
                continue
            path = cam.transform.map(trace.cut)
            p.setPen(nominal)
            p.drawPath(path if trace.cut is trace.nominal else cam.transform.map(trace.nominal))
            p.setPen(cuts[bool(trace.error), self.selected == trace.key])
            p.drawPath(path)
            points = trace.points
            if extent.width() + extent.height() > 12:
                for i in range(1, len(points)):
                    a, b = points[i - 1], points[i]
                    if abs(a - points[0]) * cam.scale > 12 or abs(b - a) * cam.scale > 26:
                        arrow(p, cam.screen(a), cam.screen((a + b) / 2), 6)
                        break
            p.setPen(pierce)
            if not trace.leads.isEmpty():
                p.drawPath(cam.transform.map(trace.leads))
            start = cam.screen(trace.entry)
            if trace.plate_guide is not None:
                corner = cam.screen(trace.plate_guide)
                pen(p, GREY, 1, Qt.DashLine)
                p.drawLine(qpoint(corner), qpoint(start))
                arrow(p, corner, start, 5)
                p.setPen(pierce)
            p.drawEllipse(qpoint(start), 3, 3)
            if abs(trace.points[0] - trace.points[-1]) > 0.0001:
                end = cam.screen(trace.exit)
                p.drawRect(C.QRectF(end.real - 3, end.imag - 3, 6, 6))
                for a, b in zip(points, points[1:]):
                    if abs(b - a) * cam.scale > 25:
                        arrow(p, cam.screen(a), cam.screen((a + b) * 0.5), 5)
            if max(extent.width(), extent.height()) < 19 or not cam.view.contains(qpoint(start)):
                continue
            text = str(order)
            width = p.fontMetrics().horizontalAdvance(text) + 6
            for shift in (12 + 12j, -12 - 12j, 12 - 12j, -12 + 12j):
                at = start + shift
                r = C.QRectF(at.real - width / 2, at.imag - 10, width, 20)
                if cam.view.contains(r) and not any(r.intersects(old) for old in occupied):
                    label(p, at, text)
                    occupied.append(r)
                    break

        for error, centres in dots.items():
            pen(p, RED if error else tone.pierce, 2)
            p.drawPoints(G.QPolygonF(centres))

    def draw_status(self, p, cam, box):
        tone = colors(self)
        y = self.height() - self.STATUS
        p.fillRect(0, y, self.width(), self.STATUS, G.QColor("#191e19"))
        step = self.interval
        text = f"Major {step.label(step.major)} {step.unit}"
        if step.minor:
            text += f" · Minor {step.label(step.minor, step.minor)} {step.unit}"
        if not self.grid:
            text = tr(self, "Ruler") + "  " + tr(self, text)
        pen(p, "#c8d4ce")
        text = tr(self, text)
        p.drawText(8, y + 15, text)
        start = p.fontMetrics().horizontalAdvance(text) + 22
        end = start + cam.scale * step.major
        if end < self.cursor_rect().x() - 6:
            p.setRenderHint(G.QPainter.Antialiasing)
            p.drawLine(C.QLineF(start, y + 11, end, y + 11))
            for x in (start, end):
                p.drawLine(C.QLineF(x, y + 7, x, y + 15))
            p.setRenderHint(G.QPainter.Antialiasing, False)
        pen(p, RED if self.stale or (self.layout_data and not self.layout_data.valid) else tone.cut)
        if self.stale:
            p.drawText(
                8,
                y + 36,
                tr(self, "STALE   /   REVIEW EDITS")
                if self.layout_data
                else tr(self, "Enter valid sheet dimensions for a preview"),
            )
            return
        if box is None:
            p.drawText(8, y + 36, tr(self, "No placement"))
        else:
            name = tr(self, "Nest") if self.selected is None else f"#{self.selected[0] + 1}.{self.selected[1] + 1}"
            text = (
                f"{name}   X min {number(box.left())}   Y min {number(box.top())}"
                f"   W {number(box.width())}   H {number(box.height())} mm"
            )
            self.status_line(p, y + 36, tr(self, text))
            if self.stock.isValid():
                pen(p, GREY)
                distances = edge_distances(self.stock, box)
                values = "   ".join(k + " " + number(d) for k, d in zip(tr(self, "LRBT"), distances))
                self.status_line(p, y + 56, tr(self, "Nominal edges") + f"   {values} mm")

    def status_line(self, p, y, text):
        if p.fontMetrics().horizontalAdvance(text) > self.width() - 16:
            text = text.replace("   ", " ")
        p.drawText(8, y, text)


class Sketch(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(186)
        self.v = None
        self.active = ""
        self.segment = 0
        self.labels = {}

    def paintEvent(self, event):
        tone = colors(self)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.fillRect(self.rect(), G.QColor(INK))
        if not self.v:
            return
        v = self.v
        if "spec" in v:
            from gallery import sketch

            sketch(self, p, v)
            return
        try:
            curves = generate(v, 1, 0, 0)
            raw = [c.points() for c in curves]
        except (ValueError, ArithmeticError):
            v = new_feature(v["shape"])
            curves = generate(v, 1, 0, 0)
            raw = [c.points() for c in curves]
        pts = [z for line in raw for z in line]
        if "pitch" in self.labels:
            pts.extend([complex(-1, -1) * v["pitch"] / 2, complex(1, 1) * v["pitch"] / 2])
        box = outline(pts).boundingRect()
        k = min((self.width() * 0.48) / max(0.01, box.width()), 110 / max(0.01, box.height()))
        origin = complex(self.width() * 0.32, 87) - complex(box.center().x(), -box.center().y()) * k

        def pos(z):
            return origin + z.conjugate() * k

        pen(p, tone.cut, 1.6)
        for c, line in zip(curves, raw):
            path = [pos(z) for z in line]
            p.drawPath(outline(path))
            arrow(p, path[0], (path[0] + path[1]) / 2 if abs(path[1] - path[0]) > 16 else path[1])
            if len(c.segments) == 1 and c.segments[0][1] is not None:
                mark(p, pos(c.segments[0][1]), 3)
        pen(p, GREY, 1, Qt.DashLine)
        mark(p, origin, 10)
        left, right = pos(complex(box.left(), 0)).real, pos(complex(box.right(), 0)).real
        top, bottom = pos(complex(0, box.bottom())).imag, pos(complex(0, box.top())).imag
        datum = complex(left, bottom) if v["origin"] == "Lower left" else origin
        pen(p, tone.pierce, 2)
        p.drawEllipse(qpoint(datum), 3, 3)

        def dim(key, a, b, offset):
            if key not in self.labels or abs(a - b) < 1:
                return
            pen(p, tone.pierce if key == self.active else GREY, 1.5 if key == self.active else 1)
            for q in (a, b):
                p.drawLine(qpoint(q), qpoint(q + offset * 1.2))
            a, b = a + offset, b + offset
            p.drawLine(qpoint(a), qpoint(b))
            arrow(p, a, b)
            arrow(p, b, a)
            at = (a + b) / 2
            # Keep vertical labels and short diameter callouts inside the sketch.
            width = p.fontMetrics().horizontalAdvance(tr(self, self.labels[key][0])) + 8
            at = complex(
                max(width / 2 + 1, min(self.width() * 0.63 - width / 2, at.real)),
                max(12, min(174, at.imag)),
            )
            label(p, at, tr(self, self.labels[key][0]))

        primary = next(
            (key for key in ("width", "outer", "pitch", "diameter") if key in self.labels), None
        )
        if v["shape"] == "Polygon":
            if v["polygon"] == "Side length":
                a, b = pos(raw[0][1]), pos(raw[0][2])
                dim("diameter", a, b, (a + b - 2 * origin) * 0.13)
                primary = None
            elif v["polygon"] == "Vertex Ø":
                a = pos(raw[0][1])
                dim("diameter", a, 2 * origin - a, 0j)
                primary = None
            else:
                r = v["diameter"] * k / 2
                dim("diameter", origin - r * 1j, origin + r * 1j, 0j)
                primary = None
        if v["shape"] == "Line / arc":
            seg = min(self.segment, len(curves[0].segments) - 1)
            z = pos(0j if not seg else curves[0].segments[seg - 1][0])
            end, c, _ = curves[0].segments[seg]
            t = pos(end)
            mark(p, t)
            if "length" in self.labels:
                dim("length", z, t, 15j)
            else:
                dim("ex", origin, complex(t.real, origin.imag), 18j)
                dim("ey", complex(t.real, origin.imag), t, 18)
            if c is not None:
                pen(p, tone.pierce if self.active == "arc_r" else GREY, 1, Qt.DashLine)
                mark(p, pos(c))
                p.drawLine(qpoint(pos(c)), qpoint(t))
                if "mx" in self.labels:
                    d = v["segments"][seg]
                    mark(p, pos(complex(d["mx"], d["my"])), 6)
        if v["shape"] == "Triangle" and v["triangle"] != "Base + height":
            a, b, c = [pos(z) for z in raw[0][1:4]]
            if not curves[0].inside:
                a, c = c, a
            for key, q, r in (("a", a, b), ("b", b, c), ("c", c, a)):
                dim(key, q, r, (q + r - 2 * origin) * 0.14)
        if v["shape"] == "Gusset":
            dim("height", origin, pos(rect(v["height"], radians(v["incline"]))), -18)
        if v["shape"] == "Sector":
            dim("radius", origin, pos(v["radius"]), 17j)
        if v["shape"] == "Rounded rectangle" or v["shape"] == "Rectangle":
            for _, c, _ in curves[0].segments:
                if c is not None:
                    key = (
                        "radius"
                        if v["shape"] == "Rounded rectangle"
                        else "r"
                        + str((0 if c.real < 0 else 1) if c.imag < 0 else (3 if c.real < 0 else 2))
                    )
                    pen(p, tone.pierce if key == self.active else GREY)
                    mark(p, pos(c), 3)
                    radius = v[key]
                    z = pos(c)
                    end = pos(c + rect(radius, phase(c)))
                    p.drawLine(qpoint(z), qpoint(end))
                    arrow(p, z, end, 4)
        dim(primary, complex(left, bottom), complex(right, bottom), 22j)
        if v["shape"] != "Gusset":
            dim("height", complex(left, top), complex(left, bottom), -19)
        if "pitch" in self.labels:
            pen(p, tone.pierce if self.active == "pitch" else GREY, 1, Qt.DashLine)
            r = v["pitch"] * k / 2
            p.drawEllipse(qpoint(origin), r, r)
            if "outer" in self.labels:
                dim("pitch", origin - r, origin + r, -(r + 10) * 1j)
            center = curves[1 if v["shape"] == "Flange" else 0].segments[0][1]
            z = pos(center)
            # Radial callout to the first hole, away from the pitch dimension.
            pen(p, tone.pierce if self.active == "hole" else GREY)
            target = z + (1 if z.real >= origin.real else -1) * v["hole"] * k / 2
            stop = complex(self.width() * 0.52 if z.real >= origin.real else self.width() * 0.1, 87)
            p.drawLine(qpoint(target), qpoint(stop))
            arrow(p, stop, target, 5)
            label(p, stop, tr(self, self.labels["hole"][0]))
        elif "inner" in self.labels:
            dim("inner", origin - v["inner"] * k / 2, origin + v["inner"] * k / 2, 0j)
        angle = next(
            (n for n in ("sweep", "incline", "alpha", "bearing", "angle") if n in self.labels), None
        )
        if angle and (self.labels[angle][1] % 360 or angle == self.active):
            a = self.labels[angle][1]
            at = origin if v["shape"] in ("Gusset", "Sector", "Line / arc") else complex(right + 30, 38)
            pen(p, tone.pierce if self.active == angle else GREY)
            p.drawArc(C.QRectF(at.real - 16, at.imag - 16, 32, 32), 0, int(a * 16))
            for t in (0, a):
                p.drawLine(qpoint(at), qpoint(at + rect(20, -radians(t))))
        # Legend remains readable even for very small parts and invalid dimensions.
        rows = list(self.labels)
        if self.active in rows and rows.index(self.active) >= 7:
            rows[6] = self.active
        for i, key in enumerate(rows[:7]):
            name, value = self.labels[key]
            pen(p, tone.pierce if self.active == key else tone.cut)
            p.drawText(
                C.QRectF(self.width() * 0.64, 5 + i * 25, self.width() * 0.36 - 4, 24),
                Qt.AlignVCenter | Qt.AlignLeft,
                f"{tr(self, name)}  {value:g}",
            )
