"""One local edit panel. No key injection, dialog acceptance or controller API."""

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W, sip
from language import put

Qt = C.Qt
Spin = W.QAbstractSpinBox
Multi = (W.QTextEdit, W.QPlainTextEdit)
MACHINE = {
    "feedOverride": "Feed override %",
    "rapidOverride": "Rapid override %",
    "jogRate": "Jog mm/min",
    "nominalProgramFeed": "Nominal feed mm/min",
    "simStartupDelay": "Start delay s",
    "simRetractDelay": "Retract delay s",
}


def alive(w):
    return w is not None and not sip.isdeleted(w)


def editor(w):
    if isinstance(w, W.QLineEdit) and isinstance(w.parentWidget(), Spin):
        w = w.parentWidget()
    if isinstance(w, W.QWidget) and isinstance(w.parentWidget(), Multi):
        w = w.parentWidget()
    if (
        not isinstance(w, (Spin, W.QLineEdit, *Multi, W.QSlider))
        or not w.isEnabled()
        or not w.isVisible()
    ):
        return None
    if isinstance(w, W.QSlider):
        return w if w.objectName() in MACHINE else None
    if w.isReadOnly():
        return None
    combo = w.parentWidget()
    if isinstance(combo, W.QComboBox) and not combo.isEditable():
        return None
    return w


def spin_parser(w):
    # PyQt blocks protected conversion methods on Qt-owned editors (e.g.
    # QInputDialog). Use the same Qt parser with the editor's numeric rules.
    if sip.ispycreated(w):
        return w
    if isinstance(w, W.QDoubleSpinBox):
        parser = W.QDoubleSpinBox()
        parser.setDecimals(w.decimals())
    else:
        parser = W.QSpinBox()
        parser.setDisplayIntegerBase(w.displayIntegerBase())
    parser.setLocale(w.locale())
    parser.setRange(w.minimum(), w.maximum())
    parser.setGroupSeparatorShown(w.isGroupSeparatorShown())
    return parser


def caption(w):
    special = {"mdiLine": "MDI • Execute separately", "fileNameEdit": "File name"}
    name = MACHINE.get(w.objectName()) or special.get(w.objectName()) or getattr(w, "_mesa_name", w.accessibleName())
    if name:
        return name
    parent = w.parentWidget()
    layout = parent.layout() if parent else None
    if isinstance(layout, W.QFormLayout):
        label = layout.labelForField(w)
        if label:
            return getattr(label, "_mesa_sources", {}).get("text", (label.text(),))[0]
    if isinstance(layout, W.QGridLayout):
        i = layout.indexOf(w)
        if i >= 0:
            r, c, *_ = layout.getItemPosition(i)
            item = layout.itemAtPosition(r, c - 1) if c else None
            if item and isinstance(item.widget(), W.QLabel):
                return getattr(item.widget(), "_mesa_sources", {}).get("text", (item.widget().text(),))[0]
    if isinstance(w, W.QLineEdit) and w.placeholderText():
        return w.placeholderText()
    return w.objectName() or w.window().windowTitle() or "Entry"


class Echo(W.QLineEdit):
    """A scrollable single-line projection of the real selection and cursor."""

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.hasSelectedText():
            r = self.cursorRect()
            p = G.QPainter(self)
            p.fillRect(r.center().x(), 6, 2, self.height() - 12, G.QColor("#63e2e1"))


class Keypad(W.QFrame):
    def __init__(self, manager):
        super().__init__(manager.w)
        self.manager = manager
        self.target = None
        self.page = "123"
        self.setObjectName("touchKeyboard")
        self.setStyleSheet("""
        #touchKeyboard { background:#1a211e; border:2px solid #68deda; border-radius:6px; }
        #touchKeyboard QLabel {background:transparent; color:#b9cec8; font:10pt 'DejaVu Sans';}
        #touchKeyboard QLineEdit {background:#090e0b; color:#ffffff; border:1px solid #63e2e1;
            font:14pt 'DejaVu Sans Mono'; min-height:30px; padding:2px 7px;}
        #touchKeyboard QPushButton {min-width:0; min-height:0; padding:0; border:1px solid #75857a;
            background:#29312a; color:#ffee06; font:bold 11pt 'DejaVu Sans';border-radius:4px;}
        #touchKeyboard QPushButton:disabled {background:#161915;color:#868c86;border:1px dashed #535d55;}
        #touchKeyboard QPushButton[accent="true"] {background:#ffee06;color:#151810;}
        #touchKeyboard QPushButton:pressed {background:#63e2e1;color:black;}
        """)
        box = W.QVBoxLayout(self)
        box.setSpacing(4)
        box.setContentsMargins(7, 6, 7, 7)
        self.info = W.QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        box.addWidget(self.info)
        line = W.QHBoxLayout()
        self.echo = Echo()
        self.echo.setReadOnly(True)
        self.echo.setFocusPolicy(Qt.NoFocus)
        self.echo.setMaxLength(1000000)
        self.echo.setFixedHeight(43)
        line.addWidget(self.echo, 5)
        self.hide_button = self.button("Hide")
        self.hide_button.setStyleSheet("min-width:71px; min-height:42px;")
        line.addWidget(self.hide_button, 1)
        box.addLayout(line)
        self.grid = W.QGridLayout()
        self.grid.setSpacing(4)
        box.addLayout(self.grid, 1)
        self.pool = []
        self.keys = {}
        self.repeat = C.QTimer(self, interval=420)
        self.repeat.timeout.connect(self.repeat_key)
        self.hide()
        self.heartbeat = C.QTimer(self, interval=80)
        self.heartbeat.timeout.connect(self.refresh)

    def button(self, key=""):
        b = W.QPushButton(key, self)
        b.setAutoDefault(False)
        b.setFocusPolicy(Qt.NoFocus)
        b.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        b.setProperty("character", key)
        b.clicked.connect(lambda: self.type_key(b.property("character")))
        return b

    def repeat_key(self):
        if self.target is not None and self.held in ("⌫", "←", "→"):
            self.type_key(self.held)
            self.repeat.setInterval(85)

    def arrange(self, page):
        self.page = page
        self.repeat.stop()
        self.keys = {}
        for b in self.pool:
            b.hide()
        dot = self.dot
        minus = "±" if self.numeric else "-"
        if page == "123":
            extra = ["Step −", "Step +"] if self.numeric else ["Space", "↵"]
            rows = [
                ["7", "8", "9", "⌫", "All", "Clear"],
                ["4", "5", "6", "←", "→", "ABC"],
                ["1", "2", "3", minus, dot, "#+="],
                ["0", "00", *extra, "Prev", "Next"],
            ]
        else:
            rows = [list("1234567890")]
            if page == "ABC":
                abc = "QWERTYUIOPASDFGHJKLZXCVBNM"
                if not self.shift ^ self.caps:
                    abc = abc.lower()
                rows.extend(
                    [list(abc[:10]), list(abc[10:19]) + ["⌫"], ["⇧"] + list(abc[19:]) + ["-", "."]]
                )
            elif page == "More":
                rows.extend([list("æøåäöüéèñß"), list("ÆØÅÄÖÜÉÈÑµ"), list("~`^°€£{}|@")])
            else:
                rows.extend([list("#[]<>()_+/"), list("\\*=,.%:;'\""), list("!?@$&^|~{}")])
        if page == "123":
            footer = ["Cancel", "Done"] if not self.staged else ["Cancel", "Done", "Apply"]
        elif page == "ABC":
            footer = ["123", "#+=", "Caps", "Space", "←", "→", "Done"]
        else:
            footer = ["123", "ABC", "More" if page == "#+=" else "#+=", "Space", "-", "⌫", "Done"]
        rows.append(footer)
        # Equal columns within each row, no reliance on translated text size hints.
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.layout():
                row = item.layout()
                while row.count():
                    row.takeAt(0)
                row.deleteLater()
        idx = 0
        for i, row in enumerate(rows):
            bar = W.QHBoxLayout()
            bar.setSpacing(4)
            self.grid.addLayout(bar, i, 0)
            self.grid.setRowStretch(i, 1)
            for key in row:
                if idx == len(self.pool):
                    self.pool.append(self.button())
                b = self.pool[idx]
                idx += 1
                b.setProperty("character", key)
                put(b, "&&" if key == "&" else key)
                b.setProperty(
                    "accent",
                    key in ("Apply", "Done", "123")
                    or key == "Caps"
                    and self.caps
                    or key == "⇧"
                    and self.shift,
                )
                b.style().unpolish(b)
                b.style().polish(b)
                b.setEnabled(
                    not (
                        key == "↵"
                        and not isinstance(self.target, Multi)
                        or self.numeric
                        and (
                            key in ("ABC", "#+=", "Space")
                            or key == "±"
                            and self.target.minimum() >= 0
                            or key == dot
                            and not getattr(self.target, "decimals", lambda: 0)()
                        )
                    )
                )
                bar.addWidget(b, 1)
                b.show()
                self.keys[key] = b
        self.refresh()

    def value(self):
        w = self.target
        if self.numeric:
            return self.buffer
        return w.toPlainText() if isinstance(w, Multi) else w.text()

    def start(self, w):
        if self.target is w:
            return
        self.fold()
        self.target = w
        self.numeric = isinstance(w, (Spin, W.QSlider))
        self.staged = w.objectName() in MACHINE
        # Changing sheet quantity can remove positioned copies. Keep intermediate digits private.
        self.quantity = w.property("dimension") == "qty"
        self.shift = False
        self.caps = w.objectName() == "mdiLine"
        self.dot = w.locale().decimalPoint() if self.numeric else "."
        self.label = caption(w)
        self.error = ""
        self.owner = w.window()
        self.original = w.value() if self.numeric else self.value()
        self.first_change = True
        if self.numeric:
            self.parser = spin_parser(w) if isinstance(w, Spin) else None
            draft = w.property("touchDraft")
            self.buffer = self.parser.textFromValue(w.value()) if isinstance(w, Spin) else str(w.value())
            self.cursor = len(self.buffer)
            self.selection = (0, self.cursor)
            if draft and draft[0] == self.original:
                _, self.buffer, self.cursor, self.selection = draft
        self.manager.highlight(w, True)
        w.setFocus(Qt.MouseFocusReason)
        parent = w.parentWidget()
        while parent and not parent.isWindow():
            if isinstance(parent, W.QScrollArea):
                parent.ensureWidgetVisible(w, 12, 12)
            parent = parent.parentWidget()
        self.arrange("123")
        self.place()
        self.show()
        self.raise_()
        self.heartbeat.start()

    def place(self):
        main = self.manager.w
        if self.owner is main:
            # Keep MAIN's PHC, jog and DRO controls visible during override entry too.
            left_input = main.leftPages.isAncestorOf(self.target)
            area = main.rightPages if left_input else main.leftPages
            pos = area.mapTo(main, C.QPoint())
            width = area.width()
            height = 355 if width >= 560 else 342
            # A child of the opposite page stack keeps the centre controls and status strip clear.
            if self.parentWidget() is not main:
                self.setParent(main)
            bottom = pos.y() + area.height()
            if self.manager.tabs.currentIndex() == 0 and area is main.leftPages:
                bottom = main.graphics.mapTo(main, C.QPoint()).y() + main.graphics.height()
            self.setGeometry(pos.x() + 2, bottom - height - 2, width - 4, height)
        else:
            self.manager.modal_panel(self, self.owner)

    def valid(self):
        w = self.target
        if self.numeric:
            if isinstance(w, W.QSlider):
                try:
                    return w.minimum() <= int(self.buffer) <= w.maximum()
                except ValueError:
                    return False
            return self.parser.validate(self.buffer, self.cursor)[0] == G.QValidator.Acceptable
        return not isinstance(w, W.QLineEdit) or w.hasAcceptableInput()

    def number(self):
        return (
            int(self.buffer)
            if isinstance(self.target, W.QSlider)
            else self.parser.valueFromText(self.buffer)
        )

    def refresh(self):
        w = self.target
        if not alive(w) or not w.isVisible() or not w.isEnabled():
            self.fold()
            return
        if self.numeric:
            a, b = self.selection
            pos = self.cursor
        elif isinstance(w, Multi):
            c = w.textCursor()
            a, b, pos = c.selectionStart(), c.selectionEnd(), c.position()
        else:
            pos = w.cursorPosition()
            a = w.selectionStart()
            if a < 0:
                a = pos
            b = a + len(w.selectedText())
        text = self.value().replace("\n", "↵")
        if self.echo.text() != text:
            self.echo.setText(text)
        if b > a:
            self.echo.setSelection(a, b - a)
        else:
            self.echo.setCursorPosition(pos)
        ok = self.valid()
        msg = self.error
        if self.numeric:
            places = getattr(w, "decimals", lambda: 0)()
            msg = f"{w.minimum():g} … {w.maximum():g}  •  {places} dp"
            if self.staged:
                msg += "  •  Apply only"
            if self.quantity:
                msg += "  •  Done to set"
            if not ok:
                msg = "Invalid  •  " + msg
            if self.error:
                msg = self.error
        elif not ok:
            msg = "Incomplete input"
        put(self.info, self.label + ("    /    " + msg if msg else ""))
        self.info.setStyleSheet("color:#ff9977" if not ok or self.error else "color:#b9cec8")
        for k in ("Apply", "Done"):
            if k in self.keys:
                self.keys[k].setEnabled(ok)

    def position(self, i):
        w = self.target
        if self.numeric:
            self.cursor = i
            self.selection = i, i
        elif isinstance(w, Multi):
            c = w.textCursor()
            c.setPosition(i)
            w.setTextCursor(c)
        else:
            w.setCursorPosition(i)
        self.refresh()

    def edit_number(self, key):
        w = self.target
        a, b = self.selection
        text = self.buffer
        if key in ("Step −", "Step +"):
            if self.valid():
                v = self.number() + (-1 if key == "Step −" else 1) * w.singleStep()
                self.buffer = self.parser.textFromValue(v) if isinstance(w, Spin) else str(v)
                self.cursor = len(self.buffer)
                self.selection = (0, self.cursor)
                self.preview()
            return
        if key == "All":
            self.selection = (0, len(text))
            self.cursor = len(text)
            return
        if key in ("←", "→"):
            self.position(max(0, self.cursor - 1) if key == "←" else min(len(text), self.cursor + 1))
            return
        if key == "±":
            if w.minimum() >= 0:
                return
            if a == 0 and b == len(text) and text:
                # Toggle the selected number, then allow quick replacement of its magnitude.
                self.buffer = text[1:] if text.startswith("-") else "-" + text
                self.selection = (int(self.buffer.startswith("-")), len(self.buffer))
                self.cursor = len(self.buffer)
                self.preview()
                return
            text = text[1:] if text.startswith("-") else "-" + text
            a = len(text)
        elif key == "Clear":
            text, a = "", 0
        else:
            if key == "⌫":
                if a == b:
                    a = max(0, a - 1)
                key = ""
            text = text[:a] + key + text[b:]
            a += len(key)
        self.buffer = text
        self.cursor = a
        self.selection = (a, a)
        self.preview()

    def preview(self):
        if not self.staged and not self.quantity and self.valid():
            self.local_value(self.number())

    def local_value(self, value):
        w = self.target
        if w.value() == value:
            return
        # One gesture should create one entry in the sheet's undo stack.
        w.setProperty("touchContinue", not self.first_change)
        try:
            w.setValue(value)
        finally:
            w.setProperty("touchContinue", False)
        self.first_change = False

    def type_key(self, key):
        w = self.target
        if not alive(w) or not w.isEnabled() or not w.isVisible():
            self.fold()
            return
        self.error = ""
        if key == "Hide":
            return self.fold()
        if key == "Cancel":
            if self.numeric:
                if not self.staged:
                    self.local_value(self.original)
            elif isinstance(w, Multi):
                w.setPlainText(self.original)
            else:
                w.selectAll()
                w.insert(self.original)
            return self.fold(False)
        if key in ("Done", "Apply"):
            if not self.valid():
                return self.refresh()
            if self.quantity:
                self.local_value(self.number())
            if key == "Apply" and self.staged and w.value() != self.original:
                self.error = "Value changed • reopen"
                return self.refresh()
            if key == "Apply" and self.staged and w.isEnabled():
                w.setValue(self.number())
                return self.fold(False)
            return self.fold(self.staged)
        if key in ("Prev", "Next"):
            return self.manager.navigate(w, key == "Next")
        if key in ("123", "ABC", "#+=", "More", "Caps", "⇧"):
            if key == "Caps":
                self.caps = not self.caps
            if key == "⇧":
                self.shift = not self.shift
            return self.arrange("ABC" if key in ("Caps", "⇧") else key)
        if self.numeric:
            self.edit_number(key)
        else:
            if key == "All":
                w.selectAll()
            elif key == "Clear":
                w.selectAll()
                self.insert("")
            elif key in ("←", "→", "⌫"):
                if isinstance(w, Multi):
                    c = w.textCursor()
                    if key == "⌫":
                        c.deletePreviousChar()
                    else:
                        c.movePosition(c.Left if key == "←" else c.Right)
                    w.setTextCursor(c)
                elif key == "⌫":
                    w.backspace()
                elif key == "←":
                    w.cursorBackward(False)
                else:
                    w.cursorForward(False)
            else:
                self.insert({"Space": " ", "↵": "\n"}.get(key, key))
                if self.shift:
                    self.shift = False
                    return self.arrange("ABC")
        self.refresh()

    def insert(self, text):
        w = self.target
        if isinstance(w, Multi):
            w.insertPlainText(text)
        else:
            old = w.text()
            w.insert(text)
            if text and old == w.text():
                self.error = "Check allowed characters or length"

    def fold(self, keep=True):
        self.repeat.stop()
        self.heartbeat.stop()
        w, self.target = self.target, None
        if alive(w):
            if self.numeric:
                invalid = not self._acceptable(w)
                if keep and invalid and not self.staged and w.isVisible():
                    # An unfinished entry must not leave a truncated prefix in the saved job.
                    self.target = w
                    self.local_value(self.original)
                    self.target = None
                draft = (
                    (w.value(), self.buffer, self.cursor, self.selection)
                    if keep
                    and (invalid or self.staged or self.quantity)
                    and (not self.staged or w.value() == self.original)
                    else None
                )
                w.setProperty("touchDraft", draft)
            self.manager.highlight(w, False)
        self.parser = None
        self.hide()
        if self.parentWidget() is not self.manager.w and alive(self.manager.w):
            self.setParent(self.manager.w)

    def _acceptable(self, w):
        return (
            isinstance(w, W.QSlider)
            or self.parser.validate(self.buffer, self.cursor)[0] == G.QValidator.Acceptable
        )
