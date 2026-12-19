"""Embedded vector catalogue and focus-aware local dimensions."""

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from mesa_themes import colors
from language import ROLE, list_entry, options, put, tr
from profiles_xy import generate, outline, qpoint
from nesting import new_feature
from catalog import LIBRARY, field_label
from fabrication import blocked
from metric_grid import number

Qt = C.Qt


def render(p, feature, box, tone):
    raw = generate(feature, 1, 0, 0)
    paths = [(c, outline(c.points())) for c in raw]
    bounds = C.QRectF()
    for _, path in paths:
        bounds = bounds.united(path.boundingRect())
    k = min(box.width() / max(0.01, bounds.width()), box.height() / max(0.01, bounds.height()))
    transform = G.QTransform()
    transform.translate(box.center().x(), box.center().y())
    transform.scale(k, -k)
    transform.translate(-bounds.center().x(), -bounds.center().y())
    for c, path in paths:
        color = tone.pierce if c.inside else tone.cut
        p.setPen(G.QPen(G.QColor(color), 1.6))
        p.drawPath(transform.map(path))
    return bounds, transform, paths


def sketch(widget, p, v):
    from drawings import pen, arrow, label, mark, GREY, RED

    tone = colors(widget)
    template = LIBRARY[v["shape"]]
    key = widget.active.removeprefix("@")
    spec = v["spec"]
    try:
        bounds, transform, paths = render(p, v, C.QRectF(46, 28, widget.width() * 0.49 - 36, 116), tone)
    except (ValueError, ArithmeticError) as e:
        pen(p, RED)
        p.drawText(widget.rect().adjusted(15, 6, -15, -6), Qt.AlignCenter | Qt.TextWordWrap, tr(widget, str(e)))
        return
    b = transform.mapRect(bounds)

    def dim(a, z, value, highlight):
        pen(p, tone.pierce if highlight else GREY, 1.4)
        p.drawLine(qpoint(a), qpoint(z))
        arrow(p, a, z, 5)
        arrow(p, z, a, 5)
        label(p, (a + z) / 2, number(value))

    dim(
        complex(b.left(), 162),
        complex(b.right(), 162),
        bounds.width(),
        key in ("w", "a", "od", "length", "d"),
    )
    dim(complex(23, b.top()), complex(23, b.bottom()), bounds.height(), key in ("h", "dep", "rheight"))
    if key in spec and type(spec[key]) in (float, int):
        val = spec[key]
        for c, path in paths:
            start = c.start
            for end, o, _ in c.segments:
                if (
                    o is not None
                    and val > 0
                    and (abs(abs(start - o) * 2 - val) < 1e-5 or abs(abs(start - o) - val) < 1e-5)
                ):
                    pen(p, tone.pierce, 2)
                    p.drawLine(transform.map(qpoint(o)), transform.map(qpoint(start)))
                elif o is None and val > 0 and abs(abs(end - start) - val) < 1e-5:
                    pen(p, tone.pierce, 3)
                    p.drawLine(transform.map(qpoint(start)), transform.map(qpoint(end)))
                start = end
    if key in ("pcd", "pcd2", "clock", "clock2"):
        value = spec["pcd2" if key.endswith("2") else "pcd"]
        pen(p, tone.pierce, 1, Qt.DashLine)
        p.drawEllipse(transform.map(C.QPointF()), transform.m11() * value / 2, transform.m11() * value / 2)
    if key in ("px", "py", "pitch", "dist", "off", "lx", "exx", "eyy"):
        centres = [transform.map(path.boundingRect().center()) for c, path in paths if c.inside]
        pen(p, tone.pierce, 1.5)
        for center in centres:
            mark(p, complex(center.x(), center.y()), 4)
    x = int(widget.width() * 0.54)
    right = widget.width() - x - 4
    pen(p, tone.cut)
    p.drawText(C.QRect(x, 1, right, 35), Qt.TextWordWrap | Qt.AlignVCenter, tr(widget, v["shape"]))
    fields = list(spec)
    start = max(0, fields.index(key) - 2) if key in fields else 0
    for i, k in enumerate(fields[start : start + 5]):
        pen(p, tone.pierce if key == k else GREY)
        value = spec[k]
        if type(value) in (int, float):
            value = number(value)
        p.drawText(x, 48 + 18 * i, f"{tr(widget, field_label(template, k))}   {tr(widget, str(value))}")
    pen(p, RED if blocked(v) else GREY)
    text = ("Preview only • " + blocked(v)) if blocked(v) else template.hint
    p.drawText(
        C.QRect(x, 128, right, 56),
        Qt.AlignVCenter | Qt.TextWordWrap,
        p.fontMetrics().elidedText(tr(widget, text), Qt.ElideRight, right * 2 + 30),
    )


class Gallery(W.QWidget):
    def __init__(self, owner):
        super().__init__()
        from workspace import column, row, button

        self.editor = owner
        self.prefs = getattr(owner.h, "feed_settings", None)
        self.favorites = self.read("favorites")
        self.recent = self.read("recent")
        base = column(self)
        top = row(base)
        button(top, "‹ Back", self.close_page)
        self.query = W.QLineEdit()
        self.query.setClearButtonEnabled(True)
        self.query.setPlaceholderText("Number, name or trade term")
        self.query.setMinimumHeight(36)
        top.addWidget(self.query, 1)
        button(top, "Help", lambda: owner.h.reference.open_page("shapes-patterns.md"))
        self.filter = W.QComboBox()
        options(self.filter,
            ["All", "Burny 01–50", "Shipyard", "Favorites", "Recent"]
            + sorted({t.family for t in LIBRARY.values()} - {"Shipyard"})
        )
        self.filter.setFixedHeight(36)
        base.addWidget(self.filter)
        self.cards = W.QListWidget()
        self.cards.setViewMode(W.QListView.IconMode)
        self.cards.setMovement(W.QListView.Static)
        self.cards.setResizeMode(W.QListView.Adjust)
        self.cards.setIconSize(C.QSize(128, 62))
        self.cards.setGridSize(C.QSize(158, 118))
        self.cards.setWordWrap(True)
        self.cards.setVerticalScrollMode(W.QListView.ScrollPerPixel)
        self.cards.setObjectName("galleryCards")
        base.addWidget(self.cards, 1)
        self.hint = W.QLabel()
        self.hint.setWordWrap(True)
        self.hint.setFixedHeight(54)
        self.hint.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        base.addWidget(self.hint)
        bar = row(base)
        self.star = button(bar, "Favorite", self.favorite)
        button(bar, "Replace feature", lambda: self.apply("edit"))
        button(bar, "+ Feature", lambda: self.apply("feature"))
        button(bar, "+ Part", lambda: self.apply("part"))
        self.icons = {}
        self.cards.currentItemChanged.connect(self.select)
        self.cards.itemDoubleClicked.connect(lambda: self.apply("edit"))
        self.query.textChanged.connect(self.populate)
        self.filter.currentIndexChanged.connect(self.populate)

    def read(self, key):
        if self.prefs is None:
            return []
        return [name for name in self.prefs.value("gallery/" + key, [], type=list) if name in LIBRARY]

    def store(self, key, values):
        if self.prefs is not None:
            self.prefs.setValue("gallery/" + key, values)

    def open(self):
        self.editor.stack.setCurrentWidget(self)
        self.populate()
        self.query.setFocus()

    def close_page(self):
        self.editor.stack.setCurrentIndex(0)

    def select(self, item):
        if item:
            name = item.data(ROLE)
            t = LIBRARY[name]
            put(self.star, "★ Saved" if name in self.favorites else "☆ Favorite")
            put(self.hint,
                name
                + "  •  "
                + (
                    "Preview only • " + blocked(new_feature(name)) + " • "
                    if blocked(new_feature(name))
                    else ""
                )
                + t.hint
            )
        else:
            put(self.hint, "No matching shapes")

    def favorite(self):
        item = self.cards.currentItem()
        if item:
            name = item.data(ROLE)
            if name in self.favorites:
                self.favorites.remove(name)
            else:
                self.favorites.append(name)
            self.store("favorites", self.favorites)
            self.select(item)
            if self.filter.itemData(self.filter.currentIndex(), ROLE) == "Favorites":
                self.populate()

    def populate(self):
        self.cards.clear()
        group = self.filter.itemData(self.filter.currentIndex(), ROLE)
        q = self.query.text().strip().lower()
        if q.isdigit():
            q = q.zfill(2)
        for name in self.recent if group == "Recent" else LIBRARY:
            t = LIBRARY[name]
            if group == "Favorites" and name not in self.favorites:
                continue
            if group == "Burny 01–50" and not t.code.isdigit():
                continue
            if self.filter.currentIndex() not in (0, 1, 3, 4) and t.family != group:
                continue
            if not all(
                token in " ".join((name, tr(self, name), t.family, tr(self, t.family), t.keywords)).lower() for token in q.split()
            ):
                continue
            item = W.QListWidgetItem(self.icon(name), name)
            list_entry(self.cards, name, item, t.hint)
        self.cards.setCurrentRow(0)

    def icon(self, name):
        if name not in self.icons:
            img = G.QPixmap(128, 62)
            img.fill(G.QColor("#101310"))
            painter = G.QPainter(img)
            painter.setRenderHint(G.QPainter.Antialiasing)
            render(painter, new_feature(name), C.QRectF(5, 4, 118, 54), colors(self))
            painter.end()
            self.icons[name] = G.QIcon(img)
        return self.icons[name]

    def recolor(self):
        self.icons.clear()
        for i in range(self.cards.count()):
            item = self.cards.item(i)
            item.setIcon(self.icon(item.data(ROLE)))

    def apply(self, mode):
        if not self.cards.currentItem():
            return
        from nesting import part

        e = self.editor
        name = self.cards.currentItem().data(ROLE)
        self.recent = ([name] + [s for s in self.recent if s != name])[:20]
        self.store("recent", self.recent)
        self.close_page()
        if mode == "edit":
            from workspace import NAMES

            e.choose(NAMES.index(name))
            e.tabs.setCurrentIndex(0)
            return
        e.remember()
        if mode == "feature":
            e.current["features"].append(new_feature(name))
            e.k = len(e.current["features"]) - 1
        else:
            e.state["parts"].append(part(name, e.value("x") + 120, e.value("y")))
            e.i = len(e.state["parts"]) - 1
            e.j = e.k = 0
        e.seg = 0
        e.tabs.setCurrentIndex(0)
        e.updated()
