"""Screen-local touch routing, owned by the QtVCP handler."""

from pathlib import Path
from weakref import WeakKeyDictionary
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from language import Language, put, tr
from mesa_themes import ORIGINAL, THEMES, ROOT, settings_page, stylesheet
from touch_keyboard import Keypad, Multi, Spin, alive, editor

Qt, E = C.Qt, C.QEvent
TOUCH = (E.TouchBegin, E.TouchUpdate, E.TouchEnd, E.TouchCancel)
MOUSE = (E.MouseButtonPress, E.MouseButtonDblClick, E.MouseMove, E.MouseButtonRelease)


def parent_of(w, kind):
    while w is not None:
        if isinstance(w, kind):
            return w
        if w.isWindow():
            break
        w = w.parentWidget()


def file_name(parent, title, path, filters, save=False):
    """Use Qt's own chooser, including its filters and overwrite confirmation."""
    title = tr(parent, title)
    filters = ";;".join(tr(parent, item) for item in filters.split(";;"))
    if not parent.window().property("touchMode"):
        method = W.QFileDialog.getSaveFileName if save else W.QFileDialog.getOpenFileName
        return method(parent, title, path, filters)
    d = W.QFileDialog(parent, title)
    d.setOption(d.DontUseNativeDialog)
    d.setAcceptMode(d.AcceptSave if save else d.AcceptOpen)
    d.setFileMode(d.AnyFile if save else d.ExistingFile)
    d.setNameFilters(filters.split(";;"))
    d.setViewMode(d.List)
    d.setDirectory(str(Path(path) if Path(path).is_dir() else Path(path).parent))
    if not Path(path).is_dir():
        d.selectFile(Path(path).name)
    side = d.findChild(W.QListView, "sidebar")
    if side:
        side.hide()
    field = d.findChild(W.QLineEdit, "fileNameEdit")
    if field:
        field.setCompleter(None)

    # The Open/Save action remains separate from selection. Directories need only one tap.
    def enter(index):
        model = index.model()
        if hasattr(model, "isDir") and model.isDir(index):
            d.setDirectory(model.filePath(index))

    for view in d.findChildren(W.QAbstractItemView):
        if view.objectName() in ("listView", "treeView"):
            view.clicked.connect(enter)
            view.setEditTriggers(view.NoEditTriggers)
    d.resize(580, 495)
    ok = d.exec_()
    paths = d.selectedFiles()
    result = (paths[0], d.selectedNameFilter()) if ok and paths else ("", "")
    d.deleteLater()
    return result


class TouchMode(C.QObject):
    def __init__(self, handler):
        self.w = w = handler.w
        super().__init__(w)
        self.handler = handler
        self.settings = handler.feed_settings
        self.enabled = False
        self.sending = False
        self.contact = None
        self.source = None
        self.jog = None
        self.moved = False
        self.distance = 0
        self.rail = None
        self.recent = None
        self.last_stop = None
        self.scroll_modes = WeakKeyDictionary()
        self.jogs = (w.jogXMinus, w.jogXPlus, w.jogYMinus, w.jogYPlus)
        for b in self.jogs:
            b.destroyed.connect(self.jog_destroyed)
        self.stops = (w.btn_estop, w.btn_abort)
        self.plot = handler.conversation.plot
        self.parts = handler.conversation.parts
        self.values = {
            w.feedOverrideValue: w.feedOverride,
            w.rapidOverrideValue: w.rapidOverride,
            w.jogRateValue: w.jogRate,
        }
        self.toggle = W.QPushButton(w)
        self.toggle.setObjectName("inputMode")
        self.toggle.setCheckable(True)
        self.toggle.setFocusPolicy(Qt.NoFocus)
        self.toggle.setFixedSize(144, 34)
        self.toggle.clicked.connect(self.switch)
        w.rootLayout.removeWidget(w.mainTabs)
        bar = W.QHBoxLayout()
        bar.setSpacing(3)
        bar.addWidget(w.mainTabs, 1)
        bar.addWidget(self.toggle)
        w.rootLayout.insertLayout(1, bar)
        self.pad = Keypad(self)
        self.base = w.styleSheet() or (ROOT / "mesav2.qss").read_text()
        self.touch_rules = (ROOT / "touch.qss").read_text()
        self.multi = W.QPushButton("Multi")
        self.multi.setCheckable(True)
        self.multi.setMinimumHeight(36)
        row = handler.conversation.edit_buttons[0].parentWidget().layout()
        row.itemAt(row.count() - 1).layout().addWidget(self.multi)
        self.multi.toggled.connect(
            lambda active: self.parts.setSelectionMode(
                W.QAbstractItemView.MultiSelection if active else W.QAbstractItemView.ExtendedSelection
            )
        )
        self.table_height = w.materialsTable.verticalHeader().defaultSectionSize()
        self.tabs = w.mainTabs
        self.tabs.currentChanged.connect(self.interrupt)
        self.app = W.QApplication.instance()
        self.app.applicationStateChanged.connect(self.app_state)
        self.settings_tab, combo, self.theme = settings_page(w, self.settings)
        self.tabs.currentChanged.connect(self.show_left_page)
        self.language = Language(handler, combo)
        self.theme.currentIndexChanged.connect(self.change_theme)
        self.app.installEventFilter(self)
        self.switch(self.settings.value("input_mode", "Desktop") == "Touch", False)

    def show_left_page(self, index):
        self.w.leftPages.setCurrentIndex(0 if index == self.settings_tab else index)

    def change_theme(self):
        self.restyle()
        self.language.save_choice("theme", self.theme)

    def switch(self, on, save=True):
        self.interrupt()
        # A native Desktop hold can predate the Touch contact tracker.
        if on and getattr(self.handler, "jogging", None):
            self.handler._stop_all_jogs()
            for b in self.jogs:
                if alive(b):
                    b.setDown(False)
        self.enabled = bool(on)
        self.toggle.setChecked(self.enabled)
        put(self.toggle, "TOUCH  ›  Desktop" if on else "DESKTOP  ›  Touch")
        self.multi.setVisible(self.enabled)
        if not on:
            self.multi.setChecked(False)
            for view, (x, y) in self.scroll_modes.items():
                if alive(view):
                    view.setHorizontalScrollMode(x)
                    view.setVerticalScrollMode(y)
            self.scroll_modes.clear()
        w = self.w
        w.setProperty("touchMode", self.enabled)
        w.setAttribute(Qt.WA_AcceptTouchEvents, self.enabled)
        self.toggle.setAttribute(Qt.WA_AcceptTouchEvents, True)
        self.restyle()
        w.materialsTable.verticalHeader().setDefaultSectionSize(48 if on else self.table_height)
        for field in w.findChildren((W.QLineEdit, *Multi)):
            self.input_method(field)
        self.update_rail()
        if save:
            self.settings.setValue("input_mode", "Touch" if on else "Desktop")
            self.settings.sync()

    def restyle(self):
        if not alive(self.w):
            return
        key = self.theme.currentData()
        palette = THEMES[key]
        changed = getattr(self.w, "mesa_palette", THEMES[ORIGINAL]) != palette
        self.w.mesa_palette = palette
        style, self.rules = stylesheet(self.base, self.touch_rules, key)
        css = style + ("\n" + self.rules if self.enabled else "")
        if css != self.w.styleSheet():
            self.w.setStyleSheet(css)
        if changed:
            if hasattr(self.handler, "_set_jog_icons"):
                self.handler._set_jog_icons(palette.dro)
            self.handler.conversation.recolor()
            if hasattr(self.handler, "reference"):
                self.handler.reference.recolor()
            self.w.update()

    def input_method(self, w):
        key = "mesaInputMethod"
        if self.enabled:
            if w.property(key) is None:
                w.setProperty(key, w.testAttribute(Qt.WA_InputMethodEnabled))
            w.setAttribute(Qt.WA_InputMethodEnabled, False)
        elif w.property(key) is not None:
            w.setAttribute(Qt.WA_InputMethodEnabled, w.property(key))
            w.setProperty(key, None)

    def close(self):
        self.enabled = False
        self.app.removeEventFilter(self)
        self.app.applicationStateChanged.disconnect(self.app_state)
        self.interrupt()

    def app_state(self, state):
        if state != Qt.ApplicationActive:
            self.interrupt()

    def highlight(self, w, on):
        w.setProperty("editingTouch", on)
        w.setProperty("pendingTouch", w.property("touchDraft") is not None and not on)
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()

    def interrupt(self, *_):
        self.release()
        self.pad.fold()

    def release(self):
        w, self.source = self.source, None
        self.contact = None
        self.distance = 0
        self.pad.repeat.stop()
        if self.jog is not None:
            jog, self.jog = self.jog, None
            if alive(jog):
                jog.released.emit()
                self.jog_feedback(jog, False)
            else:
                self.handler._stop_all_jogs()
        if alive(w) and isinstance(w, W.QAbstractButton):
            w.setDown(False)

    def is_stop(self, w):
        return w in self.stops or (
            alive(self.rail) and w.parentWidget() is self.rail and self.rail.layout().indexOf(w) in (0, 1)
        )

    def jog_destroyed(self):
        if self.jog is not None and not alive(self.jog):
            self.release()

    def jog_feedback(self, b, held):
        # Native setDown also emits a release on focus loss or disable. One owner per hold.
        b.setProperty("touchHeld", held)
        b.style().unpolish(b)
        b.style().polish(b)
        b.update()

    def start_jog(self, b):
        if self.jog is not None or not b.isEnabled():
            return
        self.pad.fold()
        self.jog = b
        self.jog_feedback(b, True)
        b.pressed.emit()

    def navigate(self, w, forward):
        dest = w
        seen = set()
        while True:
            dest = dest.nextInFocusChain() if forward else dest.previousInFocusChain()
            if dest in seen:
                return
            seen.add(dest)
            if dest.window() is not w.window():
                continue
            item = editor(dest)
            if item is not None and item is not w and not isinstance(item, W.QSlider):
                self.pad.start(item)
                return

    def dialog(self, d):
        self.interrupt()
        if alive(self.rail):
            self.rail.hide()
            self.rail.deleteLater()
        d.setAttribute(Qt.WA_AcceptTouchEvents)
        if not d.property("touchDialog"):
            d.setProperty("touchDialog", True)
            d.setStyleSheet(d.styleSheet() + "\n" + self.rules)
        # A non-activating, owned tool is allowed by the dialog's own modal loop.
        tool = W.QWidget(d, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        tool.setAttribute(Qt.WA_ShowWithoutActivating)
        tool.setAttribute(Qt.WA_AcceptTouchEvents)
        self.rail = tool
        buttons = W.QHBoxLayout(tool)
        buttons.setContentsMargins(4, 3, 4, 3)
        for source in (*self.stops, self.toggle):
            b = W.QPushButton(tool)
            b.setFocusPolicy(Qt.NoFocus)
            b.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Expanding)
            b.clicked.connect(lambda _, button=source: button.click() if button.isEnabled() else None)
            buttons.addWidget(b)
        tool.timer = C.QTimer(tool, interval=80)
        tool.timer.timeout.connect(self.update_rail)
        tool.timer.start()
        self.update_rail()
        C.QTimer.singleShot(0, lambda: self.place_dialog(d, tool))

    def restore_rail(self):
        d = self.app.activeModalWidget()
        if (
            self.enabled
            and alive(self.w)
            and isinstance(d, W.QDialog)
            and self.owned(d)
            and self.rail is None
        ):
            self.dialog(d)

    def place_dialog(self, d, tool):
        if not alive(d) or not d.isVisible() or self.rail is not tool:
            return
        left = self.w.leftPages
        d.resize(min(d.width(), left.width() - 12), min(d.height(), left.height() - 32))
        d.move(
            left.mapToGlobal(
                C.QPoint(
                    max(2, (left.width() - d.width()) // 2), max(2, (left.height() - d.height()) // 2)
                )
            )
        )
        right = self.w.rightPages
        tool.setGeometry(C.QRect(right.mapToGlobal(C.QPoint(2, 2)), C.QSize(right.width() - 4, 58)))
        tool.show()

    def update_rail(self):
        if not alive(self.rail):
            return
        for i, src in enumerate((*self.stops, self.toggle)):
            b = self.rail.layout().itemAt(i).widget()
            b.setEnabled(src.isEnabled())
            b.setText(src.text())

    def modal_panel(self, panel, owner):
        side = self.w.rightPages
        if panel.parentWidget() is not owner:
            panel.setParent(owner, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
            panel.setAttribute(Qt.WA_ShowWithoutActivating)
            panel.setAttribute(Qt.WA_AcceptTouchEvents)
        panel.setGeometry(
            C.QRect(side.mapToGlobal(C.QPoint(2, side.height() - 360)), C.QSize(side.width() - 4, 356))
        )

    def target_at(self, w, global_pos):
        window = w.window()
        return window.childAt(window.mapFromGlobal(global_pos)) or w

    def send_mouse(self, w, kind, pos):
        if not alive(w):
            return
        button = Qt.NoButton if kind == E.MouseMove else Qt.LeftButton
        held = Qt.NoButton if kind == E.MouseButtonRelease else Qt.LeftButton
        e = G.QMouseEvent(
            kind, C.QPointF(w.mapFromGlobal(pos)), C.QPointF(pos), button, held, Qt.NoModifier
        )
        self.sending = True
        try:
            W.QApplication.sendEvent(w, e)
        finally:
            self.sending = False

    def tap(self, w, pos):
        if not alive(w) or not w.isEnabled():
            return
        if w is self.pad:
            return
        if self.pad.isAncestorOf(w):
            if w is self.pad.echo:
                self.pad.position(w.cursorPositionAt(w.mapFromGlobal(pos)))
            elif isinstance(w, W.QAbstractButton):
                w.click()
            return
        if w is self.toggle:
            w.click()
            return
        field = editor(self.values.get(w, w))
        if field is None:
            if not self.language.is_selector(w):
                self.pad.fold()
            if isinstance(w, W.QLabel) and w.toolTip():
                # Elided file names, job values and hints otherwise depend on hover.
                info = W.QMessageBox(self.w)
                info.setAttribute(Qt.WA_DeleteOnClose)
                info.setWindowTitle("Details at time of tap")
                info.setTextFormat(Qt.PlainText)
                info.setText(w.toolTip())
                info.setStandardButtons(W.QMessageBox.Close)
                info.open()
                return
        if isinstance(field, (Spin, W.QSlider)):
            self.pad.start(field)
            return
        if isinstance(w, W.QAbstractButton):
            w.click()
            return
        self.send_mouse(w, E.MouseButtonPress, pos)
        self.send_mouse(w, E.MouseButtonRelease, pos)
        if field is not None and alive(field) and field.isVisible():
            self.pad.start(field)
        view = parent_of(w, W.QTableView)
        if view and view.editTriggers() != view.NoEditTriggers:
            idx = view.indexAt(view.viewport().mapFromGlobal(pos))
            if idx.isValid() and idx.flags() & Qt.ItemIsEditable:
                view.edit(idx)
                new = editor(self.app.focusWidget())
                if new:
                    self.pad.start(new)

    def scroll(self, w, delta):
        area = parent_of(w, W.QAbstractScrollArea)
        if not area:
            return
        bar = area.verticalScrollBar() if abs(delta.y()) >= abs(delta.x()) else area.horizontalScrollBar()
        value = delta.y() if bar.orientation() == Qt.Vertical else delta.x()
        if isinstance(area, W.QAbstractItemView):
            if area not in self.scroll_modes:
                self.scroll_modes[area] = (area.horizontalScrollMode(), area.verticalScrollMode())
            area.setVerticalScrollMode(area.ScrollPerPixel)
            area.setHorizontalScrollMode(area.ScrollPerPixel)
        bar.setValue(bar.value() - value)

    def touch(self, w, e):
        e.accept()
        points = e.touchPoints()
        if e.type() == E.TouchCancel or not points:
            self.release()
            return True
        point = points[0]
        pos = point.screenPos().toPoint()
        self.recent = (pos, C.QDateTime.currentMSecsSinceEpoch())
        if e.type() == E.TouchBegin:
            self.last_stop = None
        if len(points) > 1 or self.contact is not None and point.id() != self.contact:
            # Stop and E-stop never wait for the other contact to be released.
            for other in points:
                if other.state() == Qt.TouchPointPressed:
                    obj = self.target_at(w, other.screenPos().toPoint())
                    if self.is_stop(obj):
                        self.release()
                        self.pad.fold()
                        self.last_stop = obj
                        obj.click()
                        return True
            if e.type() == E.TouchEnd:
                self.release()
                return True
            if self.source is self.plot and len(points) == 2:
                self.moved = True
                span = G.QVector2D(point.screenPos() - points[1].screenPos()).length()
                if self.distance and span:
                    mid = self.plot.mapFromGlobal(
                        ((point.screenPos() + points[1].screenPos()) / 2).toPoint()
                    )
                    self.plot.zoom(span / self.distance, complex(mid.x(), mid.y()))
                self.distance = span
            else:
                self.release()
            return True
        if e.type() == E.TouchBegin:
            if self.source is not None or self.jog is not None:
                self.release()
                return True
            source = self.target_at(w, pos)
            if not source.isEnabled():
                return True
            self.contact = point.id()
            self.source = source
            self.start = self.last = pos
            self.moved = False
            if source in self.jogs:
                self.start_jog(source)
            elif self.is_stop(source):
                self.release()
                self.pad.fold()
                self.last_stop = source
                source.click()
            elif isinstance(source, W.QAbstractButton):
                source.setDown(True)
                if self.pad.isAncestorOf(source) and source.property("character") in ("⌫", "←", "→"):
                    self.pad.held = source.property("character")
                    self.pad.repeat.start(420)
            return True
        source = self.source
        if not alive(source) or not source.isVisible() or not source.isEnabled():
            self.release()
            return True
        inside = source.rect().contains(source.mapFromGlobal(pos))
        if self.jog is not None:
            if not inside or e.type() == E.TouchEnd:
                self.release()
            return True
        delta = pos - self.last
        self.last = pos
        if (pos - self.start).manhattanLength() > 12:
            self.moved = True
            self.pad.repeat.stop()
            if isinstance(source, W.QAbstractButton):
                source.setDown(False)
        if self.moved and e.type() == E.TouchUpdate and not self.distance:
            if source is self.plot:
                self.plot.pan += complex(delta.x(), delta.y())
                self.plot.update()
            elif isinstance(source, (W.QSlider, W.QScrollBar)):
                local = source.mapFromGlobal(pos)
                vert = source.orientation() == Qt.Vertical
                length = source.height() if vert else source.width()
                x = local.y() if vert else local.x()
                inverted = source.invertedAppearance() ^ (vert and isinstance(source, W.QSlider))
                source.setValue(
                    W.QStyle.sliderValueFromPosition(
                        source.minimum(), source.maximum(), x, length, inverted
                    )
                )
            else:
                self.scroll(source, delta)
        if e.type() == E.TouchEnd:
            click = inside and not self.moved
            self.release()
            if click:
                self.tap(source, pos)
        return True

    def mouse(self, w, e):
        kind = e.type()
        pos = e.globalPos()
        if self.jog is not None:
            if kind == E.MouseButtonRelease or not self.jog.rect().contains(self.jog.mapFromGlobal(pos)):
                self.release()
            if not self.is_stop(w):
                return True
        if kind in (E.MouseButtonPress, E.MouseButtonDblClick) and e.button() == Qt.LeftButton:
            if w in self.jogs:
                self.start_jog(w)
                return True
            if self.pad.isAncestorOf(w):
                if w is self.pad.echo:
                    self.pad.position(w.cursorPositionAt(e.pos()))
                    return True
                return False
            if w is self.toggle or self.language.is_selector(w):
                return False
            field = editor(self.values.get(w, w))
            if isinstance(field, (Spin, W.QSlider)) and (w is not field or isinstance(field, Spin)):
                self.pad.start(field)
                return True
            if field is None and w is not self.pad:
                self.pad.fold()
        if kind == E.MouseButtonRelease and e.button() == Qt.LeftButton:
            field = editor(w)
            if (
                field is not None
                and not self.pad.isAncestorOf(w)
                and not isinstance(field, (Spin, W.QSlider))
            ):
                if w.rect().contains(e.pos()):
                    self.pad.start(field)
        return False

    def eventFilter(self, w, e):
        t = e.type()
        if self.sending or not isinstance(w, W.QWidget) or not alive(self.w):
            return False
        if t not in (
            *TOUCH,
            *MOUSE,
            E.Leave,
            E.WindowBlocked,
            E.Show,
            E.Hide,
            E.Close,
            E.WindowDeactivate,
            E.UngrabMouse,
            E.EnabledChange,
            E.KeyPress,
            E.ShortcutOverride,
            E.Resize,
            E.FocusIn,
            E.DeferredDelete,
        ):
            return False
        if w is not self.w and not self.w.isAncestorOf(w) and not self.owned(w):
            return False
        if (
            t in MOUSE
            and self.recent
            and e.source() != Qt.MouseEventNotSynthesized
            and (not self.is_stop(w) or w is self.last_stop)
        ):
            last, stamp = self.recent
            if (
                e.globalPos() - last
            ).manhattanLength() < 48 and C.QDateTime.currentMSecsSinceEpoch() - stamp < 500:
                return True
        if t == E.Show:
            self.language.localize(w)
        if t in TOUCH and (self.enabled or w is self.toggle or self.source is self.toggle):
            return self.touch(w, e)
        if t in (E.Hide, E.Close, E.DeferredDelete) and isinstance(w, W.QDialog):
            if alive(self.rail) and self.rail.parentWidget() is w:
                self.rail.hide()
                self.rail.deleteLater()
                self.rail = None
                C.QTimer.singleShot(0, self.restore_rail)
            if self.pad.target is not None and self.pad.owner is w:
                self.pad.fold()
        if not self.enabled:
            return False
        if self.jog is not None and (
            t in (E.WindowBlocked, E.UngrabMouse)
            or (t == E.Leave and w is self.jog and self.contact is None)
        ):
            self.release()
        if t in MOUSE:
            return self.mouse(w, e)
        if (
            w is self.w.mdiLine
            and t in (E.KeyPress, E.ShortcutOverride)
            and e.key() in (Qt.Key_Return, Qt.Key_Enter)
        ):
            e.accept()
            if t == E.KeyPress:
                self.pad.fold()
            return True
        if t == E.Show:
            if isinstance(w, W.QDialog):
                self.dialog(w)
            if isinstance(w, W.QAbstractItemView) and isinstance(w.window(), W.QFrame):
                w.viewport().setAttribute(Qt.WA_AcceptTouchEvents)
            if isinstance(w, (W.QLineEdit, *Multi)):
                self.input_method(w)
        if t == E.Hide and w is self.w:
            self.interrupt()
        if t in (E.Hide, E.Close, E.DeferredDelete, E.EnabledChange, E.UngrabMouse):
            if w is self.jog or w is self.source:
                self.release()
            if w is self.pad.target and t != E.UngrabMouse:
                self.pad.fold()
        if t == E.WindowDeactivate and (w is self.w or isinstance(w, W.QDialog)):
            self.release()
            if w is self.w and self.pad.target is not None and self.pad.owner is w:
                self.pad.fold()
        if t == E.Resize and w is self.w and self.pad.target is not None and alive(self.pad.target):
            self.pad.place()
        if self.language.is_selector(w):
            return False
        if t == E.FocusIn and self.pad.target is not None and not self.pad.isAncestorOf(w):
            if editor(w) is not self.pad.target and w is not self.pad.target:
                self.pad.fold()
        if t in (E.KeyPress, E.ShortcutOverride) and self.pad.target is not None:
            if e.key() == Qt.Key_Escape:
                e.accept()
                if t == E.KeyPress:
                    self.pad.fold()
                return True
            if self.pad.numeric:
                key = {
                    Qt.Key_Backspace: "⌫",
                    Qt.Key_Left: "←",
                    Qt.Key_Right: "→",
                    Qt.Key_Delete: "Clear",
                    Qt.Key_Return: "Done",
                    Qt.Key_Enter: "Done",
                    Qt.Key_Tab: "Next",
                    Qt.Key_Backtab: "Prev",
                }.get(e.key())
                if e.matches(G.QKeySequence.SelectAll):
                    key = "All"
                if e.text() and e.text() in "0123456789" + self.pad.dot + "-":
                    key = e.text()
                e.accept()
                if t == E.KeyPress and key:
                    self.pad.type_key(key)
                return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not isinstance(self.pad.target, Multi):
                e.accept()
                if t == E.KeyPress:
                    self.pad.type_key("Done")
                return True
        return False

    def owned(self, w):
        while w is not None:
            if w is self.w:
                return True
            w = w.parentWidget()
        return False
