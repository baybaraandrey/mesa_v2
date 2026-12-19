"""One dispatch owner. History records requests, never inferred completion."""

from pathlib import Path
from PyQt5 import QtCore as C, QtWidgets as W
from language import put

Qt = C.Qt


class Entry(C.QObject):
    limit = 1000  # AXIS 2.9.4

    def __init__(self, w, path, dispatch, message, help_page):
        super().__init__(w.mdiLine)
        self.line, self.anchor = w.mdiLine, w.gcodeEditor
        self.dispatch, self.message = dispatch, message
        self.path = Path(path).expanduser()
        self.sending = False
        self.entries = []
        self.readable = True
        try:
            self.entries = self.path.read_text(encoding="utf8").splitlines()[-self.limit :]
        except FileNotFoundError:
            pass
        except (UnicodeError, OSError) as exc:
            self.readable = False
            message(f"MDI history unavailable • session only • {exc}")
        self.index = len(self.entries)
        self.draft = ""
        self.list = W.QListWidget(w.gcodeFrame)
        self.list.setObjectName("mdiHistory")
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.addItems(self.entries)
        self.list.hide()
        self.list.itemClicked.connect(self.recall)
        self.line.textEdited.connect(self.edited)
        self.line.returnPressed.connect(self.submit)
        self.line.setPlaceholderText("MDI")
        self.line.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        w.mdiCaption.hide()
        for title, slot in (("HISTORY", self.toggle), ("EXECUTE", self.submit), ("?", help_page)):
            button = W.QPushButton(title)
            button.setFixedSize(32 if title == "?" else 65, 38)
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            w.mdiLayout.addWidget(button)
            if title == "EXECUTE":
                self.execute = button
            elif title == "?":
                button.setAccessibleName("MDI help")
        for obj in (self.line, self.list, self.anchor, self.execute):
            obj.installEventFilter(self)
        w.mainTabs.currentChanged.connect(self.list.hide)

    def edited(self, text):
        self.index, self.draft = len(self.entries), text

    def position(self):
        r = self.anchor.geometry()
        height = min(8 * max(36, self.list.fontMetrics().height() + 14) + 4, r.height())
        self.list.setGeometry(r.x(), r.bottom() + 1 - height, r.width(), height)

    def toggle(self):
        if self.list.isVisible():
            self.dismiss()
            return
        self.position()
        self.list.show()
        self.list.raise_()
        self.list.setCurrentRow(min(self.index, len(self.entries) - 1))
        if self.entries:
            self.list.scrollToItem(self.list.currentItem())
        self.list.setFocus()

    def dismiss(self):
        self.list.hide()
        self.line.setFocus()

    def recall(self, item):
        if item:
            self.browse(self.list.row(item))
        self.dismiss()

    def browse(self, index):
        if self.index == len(self.entries):
            self.draft = self.line.text()
        self.index = min(max(0, index), len(self.entries))
        self.line.setText(self.draft if self.index == len(self.entries) else self.entries[self.index])
        self.line.end(False)

    def eventFilter(self, obj, event):
        if obj == self.anchor and event.type() in (C.QEvent.Resize, C.QEvent.Move):
            self.position()
        if obj == self.anchor or event.type() not in (
            C.QEvent.ShortcutOverride,
            C.QEvent.KeyPress,
            C.QEvent.KeyRelease,
        ):
            return False
        key = event.key()
        enter = key in (Qt.Key_Enter, Qt.Key_Return)
        if not (enter or key == Qt.Key_Escape or obj == self.line and key in (Qt.Key_Up, Qt.Key_Down)):
            return False
        event.accept()
        if event.type() == C.QEvent.KeyPress and not event.isAutoRepeat():
            if key == Qt.Key_Escape:
                self.dismiss()
            elif obj == self.list:
                self.recall(self.list.currentItem())
            elif enter:
                self.submit()
            else:
                self.browse(self.index + (1 if key == Qt.Key_Down else -1))
        return True

    def submit(self):
        text = self.line.text()
        if self.sending or not text.strip():
            return
        if any(c in text for c in ("\n", "\r", "\x00")):
            self.message("MDI requires one line")
            return
        self.sending = True
        try:
            if not self.dispatch(text):
                return
            self.entries.append(text)
            self.list.addItem(text)
            if len(self.entries) > self.limit:
                self.entries.pop(0)
                self.list.takeItem(0)
            if self.line.text() == text:
                self.line.clear()
            self.edited(self.line.text())
            self.dismiss()
            put(self.line, "Sent • MDI", "hint")
            if self.readable:
                data = ("\n".join(self.entries) + "\n").encode("utf8")
                file = C.QSaveFile(str(self.path))
                if (
                    not file.open(C.QIODevice.WriteOnly)
                    or file.write(data) != len(data)
                    or not file.commit()
                ):
                    self.message("MDI sent • history not saved • " + file.errorString())
            else:
                self.message("MDI sent • history in memory only")
        finally:
            self.sending = False
