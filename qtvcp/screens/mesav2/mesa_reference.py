"""Read-only local library. No controller, HAL or program loader access."""

from pathlib import Path
from mesa_themes import colors, THEMES, ORIGINAL
from language import ROLE, language, list_entry, put, tr
from machine_guide import Index, Route

from PyQt5 import QtCore, QtGui, QtWidgets


SECTIONS = (
    ("Machine I/O", "machine-io.md"),
    ("Overview", "index.md"),
    ("Quick Start", "quick-start.md"),
    ("Touch mode", "touch-mode.md"),
    ("Operator Manual", "operator-manual.md"),
    ("Bounds and Torch", "job-safety.md"),
    ("Make Parts", "making-parts.md"),
    ("Shape gallery", "shapes-patterns.md"),
    ("Jobs & History", "job-monitor.md"),
    ("Contour Recovery", "contour-recovery.md"),
    ("Architecture", "architecture.md"),
    ("PHC Interface", "phc-interface.md"),
    ("Mesa Wiring", "mesa-wiring.md"),
    ("HAL Reference", "hal-reference.md"),
    ("Signal Directory", "hal-signals.md"),
    ("CAM Postprocessors", "cam-postprocessors.md"),
    ("G-code Reference", "gcode-reference.md"),
    ("Examples", "examples.md"),
    ("Materials", "materials.md"),
    ("Simulation", "simulation.md"),
    ("Troubleshooting", "troubleshooting.md"),
    ("Commissioning", "commissioning.md"),
    ("Original Manuals", "manuals/README.md"),
    ("Audit & Tests", "audit.md"),
    ("Screen checks", "operator-upgrade.md"),
)


def manuals(root):
    project = root.parent / "burny_7i97t_test" / "docs"
    laser = Path.home() / "Laser"
    sources = (
        laser / "7i97tman.pdf", project / "IM_806150r1.pdf",
        laser / "burny_manual_book.pdf", laser / "drivers_encoder_mesa_wiring.txt",
        laser / "mesa_7i97t_burny_encoder_drive_wiring.txt",
        project / "hypertherm_phc_mesa_7i97t_wiring_steps.txt",
        Path("/usr/share/doc/linuxcnc/LinuxCNC_Documentation.pdf"),
    )
    local = root / "docs" / "manuals"
    return {p.name: local / p.name if (local / p.name).is_file() else p for p in sources}


class Reference:
    def __init__(self, w, root):
        self.root = root
        self.w = w
        self.index = Index(root)
        self.files = manuals(root)
        self.pages = [path for _, path in SECTIONS]
        self.menu = QtWidgets.QListWidget()
        self.menu.setObjectName("referenceMenu")
        for name, _ in SECTIONS:
            list_entry(self.menu, name)
        self.menu.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
        self.reader = QtWidgets.QTextBrowser()
        self.reader.setOpenLinks(False)
        self.reader.anchorClicked.connect(self.open_link)
        self.reader.document().setDocumentMargin(14)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Find in this section")
        self.search.setClearButtonEnabled(True)
        self.search.returnPressed.connect(self.find_next)
        find = QtWidgets.QPushButton("FIND NEXT")
        find.clicked.connect(self.find_next)
        self.source = QtWidgets.QPlainTextEdit()
        self.source.setReadOnly(True)
        self.source.setObjectName("referenceSource")
        self.examples = QtWidgets.QComboBox()
        self.examples.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.sources = {p.name: p for p in (root / "nc_files").glob("*.ngc")}
        posts = root / "postprocessors"
        for pattern in ("*.md", "*/README.md", "sheetcam/mesa_v2.scpost",
                        "freecad/mesa_v2_post.py", "fusion360/mesa_v2.cps", "examples/*/*.ngc"):
            for path in posts.glob(pattern):
                self.sources[str(path.relative_to(root))] = path
        self.examples.addItems(sorted(self.sources))
        self.examples.currentTextChanged.connect(self.example)
        self.example("runtime_smoke.ngc")
        panel = QtWidgets.QWidget()
        layout = QtWidgets.QGridLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.menu, 0, 0, 3, 1)
        title = QtWidgets.QLabel("  SOURCE   /   READ ONLY")
        title.setObjectName("sourceTitle")
        title.setFixedHeight(30)
        layout.addWidget(title, 0, 1)
        layout.addWidget(self.examples, 1, 1)
        layout.addWidget(self.source, 2, 1)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 2)
        page = QtWidgets.QWidget()
        column = QtWidgets.QGridLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.search, 0, 0)
        column.addWidget(find, 0, 1)
        column.addWidget(self.reader, 1, 0, 1, 2)
        for control in (find, self.search, self.examples):
            control.setMinimumHeight(38)
        self.results = QtWidgets.QListWidget()
        self.results.setObjectName("shapeList")
        self.results.currentRowChanged.connect(self.card)
        self.route_panel = QtWidgets.QWidget()
        route_layout = QtWidgets.QVBoxLayout(self.route_panel)
        route_layout.setContentsMargins(0,0,0,0)
        route_layout.addWidget(self.results,1)
        self.diagram = QtWidgets.QTextBrowser()
        self.diagram.setOpenLinks(False)
        route_layout.addWidget(self.diagram,3)
        self.diagram.hide()
        layout.addWidget(self.route_panel, 1, 1, 2, 1)
        self.title = title
        w.leftPages.addWidget(panel)
        w.rightPages.addWidget(page)
        self.tab = w.mainTabs.addTab("HELP / MACHINE I/O")
        self.menu.currentRowChanged.connect(self.show)
        self.menu.setCurrentRow(0)
        self.search.textChanged.connect(self.filter_routes)

    def open_page(self, path):
        self.w.mainTabs.setCurrentIndex(self.tab)
        self.menu.setCurrentRow(self.pages.index(path))

    def lookup(self, text):
        self.open_page('machine-io.md')
        self.search.setText(text)
        self.filter_routes(text)

    def filter_routes(self, text):
        if self.menu.currentRow()!=0:
            return
        self.diagram.hide()
        self.hits = self.index.search(text)
        self.results.clear()
        for i in self.hits:
            list_entry(self.results, self.index.rows[i][0])
        if text and self.hits:
            self.results.setCurrentRow(0)
        elif text:
            self.reader.setPlainText(tr(self.w, 'No route found • try TB5 13, Motion Ready or a signal name'))
        else:
            self.render(0)

    def card(self, row):
        if row>=0:
            value = self.index.rows[self.hits[row]][3]
            self.diagram.setVisible(isinstance(value,Route))
            if isinstance(value,Route):
                from html import escape
                tone = colors(self.reader)
                original = tone is THEMES[ORIGINAL]
                detail = "#63e2e1" if original else tone.text
                separator = f'<br><span style="color:{tone.dro}">↓</span><br>'
                steps = separator.join(escape(tr(self.w, step)) for step in value.trace())
                self.diagram.setHtml(f'<p align="center" style="color:{detail}">{steps}</p>')
                article = value.article(lambda text: tr(self.w, text)).replace("#63e2e1", detail)
                if tone is THEMES["industrial_light"]:
                    article = article.replace("#ffb347", "#8b3700")
                self.reader.setHtml(article)
            else:
                self.reader.setHtml(value)
            self.reader.moveCursor(QtGui.QTextCursor.Start)

    def example(self, name):
        if self.examples.findText(name) < 0:
            return
        with QtCore.QSignalBlocker(self.examples):
            self.examples.setCurrentText(name)
        self.source.setPlainText(self.read(self.sources[name]))

    def read(self, path):
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return tr(self.w, f"Unavailable — {exc}")

    def page(self, row):
        lang = language(self.w)
        path = self.pages[row]
        if lang and lang.norwegian and path in lang.help:
            page = lang.help[path]
            if path == "hal-signals.md":
                source = self.read(self.root / "docs" / path)
                # Keep the signal directory tied to the actual project nets.
                for entry in source.split("\n\n")[3:]:
                    pins, _, rule = entry.strip().rpartition("\n")
                    page += "\n\n" + pins + "\n" + lang.translate(rule)
            elif path == "shapes-patterns.md":
                from catalog import LIBRARY
                for name, template in LIBRARY.items():
                    page += f"\n\n**{lang.translate(name)}**  \n{lang.translate(template.hint)}"
            return page
        return self.read(self.root / "docs" / path)

    def retranslate(self):
        lang = language(self.w)
        self.index = Index(self.root, lang.help if lang.norwegian else {}, lambda s: tr(self.w, s))
        row = self.menu.currentRow()
        scroll = self.reader.verticalScrollBar()
        position = scroll.value()
        if row == 0:
            current = self.results.currentItem()
            selected = current.data(ROLE) if current else None
            self.filter_routes(self.search.text())
            for i, hit in enumerate(self.hits):
                if self.index.rows[hit][0] == selected:
                    self.results.setCurrentRow(i)
                    break
        else:
            self.render(row)
        scroll.setValue(position)

    def show(self, row):
        put(self.title, '  ROUTES    /    READ ONLY' if not row else '  SOURCE   /   READ ONLY')
        self.route_panel.setVisible(not row)
        self.examples.setVisible(bool(row))
        self.source.setVisible(bool(row))
        put(self.search, 'Search I/O • M65 P0, TB5 13, pin, signal…' if not row else 'Find in this section', 'hint')
        self.search.clear()
        if not row:
            self.filter_routes('')
        else:
            self.render(row)

    def render(self, row):
        self.reader.setMarkdown(self.page(row))
        self.color_links()
        self.reader.moveCursor(QtGui.QTextCursor.Start)

    def recolor(self):
        scroll = self.reader.verticalScrollBar()
        pos = scroll.value()
        if self.menu.currentRow() == 0 and self.results.currentRow() >= 0:
            self.card(self.results.currentRow())
        else:
            self.color_links()
        scroll.setValue(pos)

    def color_links(self):
        # Qt 5 Markdown hardcodes dark blue anchors even on a dark palette.
        doc = self.reader.document()
        style = QtGui.QTextCharFormat()
        tone = colors(self.reader)
        # The I/O landing page originally used Qt's blue links, other chapters amber.
        original = "#ffb347" if self.menu.currentRow() else "#0000ff"
        style.setForeground(QtGui.QColor(original if tone is THEMES[ORIGINAL] else tone.dro))
        style.setFontUnderline(tone is not THEMES[ORIGINAL] or self.menu.currentRow() != 0)
        cursor = QtGui.QTextCursor(doc)
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                if fragment.charFormat().isAnchor():
                    cursor.setPosition(fragment.position())
                    cursor.setPosition(fragment.position() + fragment.length(), cursor.KeepAnchor)
                    cursor.mergeCharFormat(style)
                it += 1
            block = block.next()

    def find_next(self):
        if self.menu.currentRow()==0:
            if self.hits:
                self.results.setCurrentRow((self.results.currentRow()+1)%len(self.hits))
            return
        text = self.search.text()
        if text and not self.reader.find(text):
            self.reader.moveCursor(QtGui.QTextCursor.Start)
            if not self.reader.find(text):
                QtWidgets.QToolTip.showText(self.search.mapToGlobal(self.search.rect().bottomLeft()),
                                            tr(self.w, "No match in this section"))

    def open_link(self, url):
        path = url.path()
        if url.scheme() == "https" and url.host() in ("linuxcnc.org", "partners.hypertherm.com"):
            if QtGui.QDesktopServices.openUrl(url):
                return
        elif url.isRelative() and path in self.pages:
            self.menu.setCurrentRow(self.pages.index(path))
            return
        elif url.isRelative() and path.startswith("../nc_files/"):
            self.example(url.fileName())
            return
        elif url.isRelative() and path.startswith("../postprocessors/") and path[3:] in self.sources:
            self.example(path[3:])
            return
        elif url.isRelative() and path in self.files:
            target = self.files[path]
            if target.is_file():
                if target.suffix == ".txt":
                    self.reader.setPlainText(self.read(target))
                    return
                if QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(target))):
                    return
        QtWidgets.QMessageBox.information(self.reader, "Reference", f"Unavailable here — {path}")
