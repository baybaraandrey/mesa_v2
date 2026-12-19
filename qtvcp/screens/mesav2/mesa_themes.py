"""Screen-local palettes. Always compose from the untouched QtVCP stylesheet."""
from pathlib import Path
from string import Template
from typing import NamedTuple

from PyQt5 import QtCore as C, QtWidgets as W


class Palette(NamedTuple):
    name: str
    background: str
    panel: str
    header: str
    accent: str
    text: str
    border: str
    dro: str
    on_accent: str
    muted: str
    cut: str
    pierce: str


ORIGINAL = "original_yellow"
THEMES = {
    ORIGINAL: Palette("Original Yellow", "#16160e", "#16160e", "#ffee06", "#ffee06",
                      "#ffee06", "#ffee06", "#ffee06", "#16160e", "#b0b0b0", "#ffee06", "#63e2e1"),
    "industrial_yellow": Palette("Industrial Yellow", "#10100C", "#191910", "#302F22", "#FFEB00",
                                 "#F0F0E8", "#565644", "#FFEB00", "#10100C", "#a4a498", "#FFEB00", "#63e2e1"),
    "graphite_blue": Palette("Graphite Blue", "#11151B", "#1C232D", "#293545", "#399BFF",
                             "#E4EAF1", "#394657", "#64C5FF", "#071321", "#98a9ba", "#64C5FF", "#ffd17d"),
    "industrial_light": Palette("Industrial Light", "#DCE1E5", "#F1F3F5", "#BCC8D2", "#006D91",
                                "#17232D", "#929FA9", "#003B59", "#ffffff", "#586874", "#79dcff", "#ffd17d"),
    "titanium_orange": Palette("Titanium Orange", "#141414", "#222222", "#343434", "#FF8500",
                               "#ECECEC", "#484848", "#FFAA42", "#141414", "#ababab", "#FFAA42", "#63e2e1"),
    "midnight_cyan": Palette("Midnight Cyan", "#080F17", "#101D29", "#193044", "#00D4E8",
                             "#D9E7EF", "#284455", "#55F3FF", "#080F17", "#96a9bb", "#55F3FF", "#ffd17d"),
    "classic_green": Palette("Classic Green", "#080D09", "#101A12", "#1C3222", "#44DC77",
                             "#D1E8D7", "#34513B", "#72FF94", "#080D09", "#94aa97", "#72FF94", "#ffd17d"),
}
ROOT = Path(__file__).resolve().parent
RULES = Template((ROOT / "themes.qss").read_text(encoding="utf-8"))


def colors(widget):
    window = widget.window()
    while window is not None:
        if hasattr(window, "mesa_palette"):
            return window.mesa_palette
        owner = window.parentWidget()
        window = owner.window() if owner is not None else None
    return THEMES[ORIGINAL]


def stylesheet(base, touch, key):
    if key == ORIGINAL:
        return base, touch
    p = THEMES[key]
    # Keep touch target dimensions and keyboard behavior in the original rules.
    for old, new in (("#63e2e1", p.accent), ("#101610", p.on_accent),
                     ("color:black", "color:" + p.on_accent), ("#999999", p.muted),
                     ("#123933", p.header), ("color:white", "color:" + p.text),
                     ("#596452", p.accent)):
        touch = touch.replace(old, new)
    # Remap common fills and tracks. State colors are explicitly reserved in themes.qss.
    for old, new in (("#16160e", p.panel), ("#ffee06", p.accent),
                     ("#36362e", p.header), ("#b0b0b0", p.muted)):
        base = base.replace(old, new)
    return base + "\n" + RULES.substitute(p._asdict()), touch


def settings_page(window, prefs):
    """The left stack continues to show the existing MAIN preview."""
    page = W.QWidget()
    page.setObjectName("settingsPage")
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    group = W.QFrame()
    group.setObjectName("settingsGroup")
    box = W.QVBoxLayout(group)
    box.setContentsMargins(0, 0, 0, 0)
    title = W.QLabel("Settings")
    title.setObjectName("settingsTitle")
    title.setAlignment(C.Qt.AlignCenter)
    title.setFixedHeight(30)
    box.addWidget(title)
    form = W.QGridLayout()
    form.setContentsMargins(18, 14, 18, 18)
    form.setSpacing(12)
    box.addLayout(form)
    outer.addWidget(group)
    outer.addStretch()
    selectors = []
    for i, name in enumerate(("Language", "Theme")):
        label = W.QLabel(name)
        selector = W.QComboBox()
        selector.setView(W.QListView())
        selector.setItemDelegate(W.QStyledItemDelegate(selector))
        selector.setObjectName(name.lower() + "Selector")
        selector.setAccessibleName(name)
        selector.setToolTip(name)
        selector.setFixedHeight(44)
        selector.setFocusPolicy(C.Qt.StrongFocus)
        label.setBuddy(selector)
        form.addWidget(label, i, 0)
        form.addWidget(selector, i, 1)
        selectors.append(selector)
    form.setColumnMinimumWidth(0, 90)
    form.setColumnStretch(1, 1)
    language, theme = selectors
    for key, palette in THEMES.items():
        theme.addItem(palette.name, key)
    theme.setCurrentIndex(max(0, theme.findData(prefs.value("theme", ORIGINAL))))
    window.rightPages.addWidget(page)
    tab = window.mainTabs.addTab("Settings")
    return tab, language, theme

