"""Screen-local display strings. Data, controller calls and the process locale stay unchanged."""
import json
import re
from pathlib import Path

from PyQt5 import QtCore as C, QtWidgets as W

ROOT = Path(__file__).resolve().parent
ROLE = C.Qt.UserRole + 33

# Arguments in these messages are editor labels or validation messages themselves.
# Everywhere else arguments are opaque, including file names and material names.
NESTED = {"Feature {} • {}", "Part {} • {}", "Replace Linear. {}", "Replace Polar. {}",
          "Preview only • {} unsupported on Mesa V2", "Invalid {}",
          "{} plate • scrap {} mm • cyan pierce • yellow links • square exit"}


def catalog(path):
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(entries, dict):
            return {key: value for key, value in entries.items()
                    if key and isinstance(value, str) and value.strip()
                    and not re.search(r"[{}]", value.replace("{}", ""))
                    and key.count("{}") == value.count("{}")}
    except (OSError, ValueError):
        pass
    return {}


def language(widget):
    while isinstance(widget, W.QWidget):
        window = widget.window()
        if hasattr(window, "mesa_language"):
            return window.mesa_language
        widget = window.parentWidget()
    return None


def tr(widget, source):
    lang = language(widget)
    return lang.translate(source) if lang and lang.norwegian else source


def put(widget, source, kind="text", *, raw=False):
    """Remember the source of a changing caption for the next language change."""
    sources = getattr(widget, "_mesa_sources", None)
    if not isinstance(sources, dict):
        sources = widget._mesa_sources = {}
    sources[kind] = (source, raw)
    value = source if raw else tr(widget, source)
    if kind == "elided":
        widget.setToolTip(value)
        widget.setText(widget.fontMetrics().elidedText(value, C.Qt.ElideMiddle, widget.contentsRect().width()))
    elif kind == "report":
        widget.setPlainText(value)
    elif kind == "tip":
        widget.setToolTip(value)
    elif kind == "hint":
        widget.setPlaceholderText(value)
    else:
        widget.setText(value)


def options(box, names):
    """Preserve source values even if an option has the same label as another."""
    for name in names:
        box.addItem(tr(box, name))
        box.setItemData(box.count() - 1, name, ROLE)


def list_entry(view, source, item=None, tip=""):
    item = item or W.QListWidgetItem()
    item.setData(ROLE, source)
    item.setText(tr(view, source))
    if tip:
        item.setData(ROLE + 1, tip)
        item.setToolTip(tr(view, tip))
    view.addItem(item)


class Language(C.QObject):
    def __init__(self, handler, bar):
        self.w = handler.w
        super().__init__(self.w)
        self.w.mesa_language = self
        self.handler = handler
        self.settings = handler.feed_settings
        self.words = catalog(ROOT / "nb_NO.json")
        self.help = catalog(ROOT / "nb_help.json")
        self.patterns = [(k, re.compile(re.escape(k).replace(r"\{\}", "(.+?)")), v)
                         for k, v in self.words.items() if "{}" in k]
        self.combo = W.QComboBox(self.w)
        self.combo.setFocusPolicy(C.Qt.TabFocus)
        self.combo.setObjectName("languageSelector")
        self.combo.setFixedSize(158, 34)
        self.combo.setStyleSheet("QComboBox {font-size:10pt; padding:1px;}")
        self.combo.setAccessibleName("Language")
        self.combo.setToolTip("Language")
        self.combo.addItem("English", "en")
        self.combo.addItem("Norsk (bokmål)", "nb_NO")
        self.combo.setEnabled(bool(self.words))
        bar.insertWidget(1, self.combo)
        self.norwegian = bool(self.words and self.settings.value("language", "en") == "nb_NO")
        self.combo.setCurrentIndex(int(self.norwegian))
        self.combo.currentIndexChanged.connect(self.switch)
        self.refresh()

    def is_selector(self, w):
        # Qt hosts the drop-down list in a separate popup window.
        return w is self.combo or w.window().parentWidget() is self.combo

    def translate(self, source):
        if not self.norwegian or not source:
            return source
        text = source.strip()
        if not text:
            return source
        if text != source:
            return source.replace(text, self.translate(text), 1)
        if re.match(r"^-?\d+: ", text):  # Raw controller error channel
            return source
        if text in self.words:
            return self.words[text]
        if "\n" in text:
            return "\n".join(self.translate(x) for x in text.split("\n"))
        if text.startswith("OUT OF BOUNDS — "):
            details = text.split(" — ", 1)[1]
            issues = ", ".join(self.translate(issue) for issue in details.split(", "))
            return self.words.get("OUT OF BOUNDS — {}", "OUT OF BOUNDS — {}").format(issues)
        if "    /    " in text and not text.startswith(("Preset ", "MATERIAL = ", "Saved ", "Program loaded ")):
            return "    /    ".join(self.translate(x) for x in text.split("    /    "))
        if text.startswith("#") and " left)" in text:
            return re.sub(r"\((\d+) left\)", lambda m: "(" + self.translate(m[1] + " left") + ")", text)
        # Preserve drawing identifiers and dimensions, e.g. "01  Rectangle", "A Width mm".
        prefix = re.match(r"^(?:S?\d{2}  |[A-Z] |#\d+ (?! ))", text)
        if prefix:
            return prefix[0] + self.translate(text[prefix.end():])
        if re.fullmatch(r"(CycleStart|Interlock|Motion Ready|Error|Retract Complete): (ON|OFF)", text):
            name, state = text.rsplit(": ", 1)
            return self.translate(name) + ": " + self.translate(state)
        if text.startswith("Major ") and " · " in text:
            return " · ".join(self.translate(x) for x in text.split(" · "))
        for key, pattern, target in self.patterns:
            if ("•" in text and "•" not in key
                    and key.startswith(("Copy ", "Polar ", "Rows ", "Feature ", "Part ", "Invalid "))):
                continue
            match = pattern.fullmatch(text)
            if match:
                args = match.groups()
                if key in NESTED:
                    args = tuple(self.translate(x) for x in args)
                return target.format(*args)
        # Composite labels are built from the same captions as the editor.
        for sep in ("•", " + ", " ×   "):
            if sep in text:
                return sep.join(self.translate(x) for x in text.split(sep))
        for unit in (" mm", " °", " R"):
            if text.endswith(unit) and text[:-len(unit)] in self.words:
                return self.words[text[:-len(unit)]] + unit
        return text

    def switch(self, index):
        if not self.words:
            with C.QSignalBlocker(self.combo):
                self.combo.setCurrentIndex(0)
            return
        self.norwegian = index == 1
        put(self.combo, "Language", "tip")
        self.refresh()
        try:
            if self.settings.isWritable() and self.settings.status() == C.QSettings.NoError:
                self.settings.setValue("language", self.combo.currentData())
                self.settings.sync()
                if self.settings.status() == C.QSettings.NoError:
                    return
        except (OSError, RuntimeError):
            pass
        put(self.combo, "Language changed for this session only", "tip")

    def refresh(self):
        for widget in self.w.findChildren(W.QWidget):
            self.localize(widget)
        if hasattr(self.handler, "reference"):
            self.handler.reference.retranslate()
        if hasattr(self.handler, "_show_selected_profile"):
            self.handler._show_selected_profile()
        if hasattr(self.handler, "_diagnostic_messages"):
            log = self.w.errorLog
            pos = log.verticalScrollBar().value()
            log.setPlainText("\n".join(self.translate(s) for s in self.handler._diagnostic_messages))
            log.verticalScrollBar().setValue(pos)
        if hasattr(self.handler, "history"):
            scroll = self.handler.history.view.verticalScrollBar()
            position = scroll.value()
            self.handler.history.refresh()
            scroll.setValue(position)
        self.w.update()

    def localize(self, w):
        """Only relabel owned captions. Never write editor contents or table cells."""
        if getattr(w, "_mesa_nb", None) == self.norwegian:
            return
        w._mesa_nb = self.norwegian
        sources = getattr(w, "_mesa_sources", {})
        if isinstance(w, (W.QLabel, W.QAbstractButton)) and "text" not in sources and "elided" not in sources:
            # Named live readouts (DRO, speed, modal codes) are owned by QtVCP.
            if w.text() and (isinstance(w, W.QAbstractButton) or w.text().strip() in self.words
                             or w.objectName() in ("", "qt_msgbox_label", "simStatusText")):
                put(w, w.text())
        if w.toolTip() and "tip" not in sources and "elided" not in sources:
            put(w, w.toolTip(), "tip")
        if isinstance(w, W.QLineEdit) and w.placeholderText() and "hint" not in sources:
            put(w, w.placeholderText(), "hint")
        for kind, (text, raw) in sources.items():
            put(w, text, kind, raw=raw)
        if w.accessibleName():
            if not hasattr(w, "_mesa_name"):
                w._mesa_name = w.accessibleName()
            w.setAccessibleName(self.translate(w._mesa_name))
        if isinstance(w, W.QAbstractSpinBox) and w.specialValueText():
            if not hasattr(w, "_mesa_special"):
                w._mesa_special = w.specialValueText()
            with C.QSignalBlocker(w):
                w.setSpecialValueText(self.translate(w._mesa_special))
        if isinstance(w, W.QTabBar):
            if not hasattr(w, "_mesa_tabs"):
                w._mesa_tabs = [w.tabText(i) for i in range(w.count())]
            for i, title in enumerate(w._mesa_tabs):
                w.setTabText(i, self.translate(title))
        elif isinstance(w, W.QComboBox) and not w.isEditable():
            with C.QSignalBlocker(w):
                for i in range(w.count()):
                    name = w.itemData(i, ROLE)
                    if name:
                        w.setItemText(i, self.translate(name))
        elif isinstance(w, W.QListWidget) and w.objectName() != "mdiHistory":
            with C.QSignalBlocker(w):
                for i in range(w.count()):
                    item = w.item(i)
                    if item.data(ROLE):
                        item.setText(self.translate(item.data(ROLE)))
                    if item.data(ROLE + 1):
                        item.setToolTip(self.translate(item.data(ROLE + 1)))
        elif isinstance(w, W.QTableWidget):
            for i in range(w.columnCount()):
                item = w.horizontalHeaderItem(i)
                if item:
                    if not item.data(ROLE):
                        item.setData(ROLE, item.text())
                    item.setText(self.translate(item.data(ROLE)))
        elif isinstance(w, W.QDialog):
            if not hasattr(w, "_mesa_title"):
                w._mesa_title = w.windowTitle()
            w.setWindowTitle(self.translate(w._mesa_title))

