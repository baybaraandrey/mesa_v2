"""Read-only local library. No controller, HAL or program loader access."""

from pathlib import Path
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
        self.menu.addItems([name for name, _ in SECTIONS])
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
        self.results.addItems([self.index.rows[i][0] for i in self.hits])
        if text and self.hits:
            self.results.setCurrentRow(0)
        elif text:
            self.reader.setPlainText('No route found • try TB5 13, Motion Ready or a signal name')
        else:
            self.reader.setMarkdown(self.read(self.root/'docs/machine-io.md'))

    def card(self, row):
        if row>=0:
            value = self.index.rows[self.hits[row]][3]
            self.diagram.setVisible(isinstance(value,Route))
            if isinstance(value,Route):
                from html import escape
                steps = '<br><span style="color:#ffee06">↓</span><br>'.join(escape(step) for step in value.trace())
                self.diagram.setHtml('<p align="center" style="color:#63e2e1">'+steps+'</p>')
                self.reader.setHtml(value.article())
            else:
                self.reader.setHtml(value)
            self.reader.moveCursor(QtGui.QTextCursor.Start)

    def example(self, name):
        if self.examples.findText(name) < 0:
            return
        with QtCore.QSignalBlocker(self.examples):
            self.examples.setCurrentText(name)
        self.source.setPlainText(self.read(self.sources[name]))

    @staticmethod
    def read(path):
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return f"Unavailable — {exc}"

    def show(self, row):
        self.title.setText('  ROUTES    /    READ ONLY' if not row else '  SOURCE   /   READ ONLY')
        self.route_panel.setVisible(not row)
        self.examples.setVisible(bool(row))
        self.source.setVisible(bool(row))
        self.search.setPlaceholderText('Search I/O • M65 P0, TB5 13, pin, signal…' if not row else 'Find in this section')
        self.search.clear()
        if not row:
            self.filter_routes('')
        self.reader.setMarkdown(self.read(self.root / "docs" / self.pages[row]))
        # Qt 5 Markdown hardcodes dark blue anchors even on a dark palette.
        doc = self.reader.document()
        style = QtGui.QTextCharFormat()
        style.setForeground(QtGui.QColor("#ffb347"))
        style.setFontUnderline(True)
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
        self.reader.moveCursor(QtGui.QTextCursor.Start)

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
                                            "No match in this section")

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
