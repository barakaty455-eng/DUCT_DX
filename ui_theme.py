"""
ui_theme.py
===========
Single source of truth for the Duct DX professional engineering interface.

Everything visual is defined here once and reused everywhere:

* design tokens        -> colour palette, typography, spacing, radius, control sizes
* ``build_stylesheet`` -> the application-wide Qt style sheet generated from tokens
* ``make_button``      -> the standard button factory (primary / secondary / …)
* ``apply_variant``    -> re-style an existing button onto the shared system
* ``ReasonButton``     -> push button whose disabled explanation tracks its state
* ``set_disabled_reason`` / ``clear_disabled_reason``
                       -> every disabled control explains *why* it is unavailable
* ``first_blocking_reason``
                       -> turn a condition map into one human readable reason
* ``StatusPill``       -> consistent current / stale / blocked status indicator

No widget may hard-code its own colours any more; the shell, the pages and the
dialogs all consume these tokens so the application keeps one identity.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy

# ═══════════════════════════════════════════════════════════════
#  COLOUR PALETTE
# ═══════════════════════════════════════════════════════════════
BG = "#0B1220"          # window / workspace background
BG_SOFT = "#111827"     # panel background
SURFACE = "#172033"     # cards, group boxes
SURFACE_HI = "#1F2937"  # inputs, inactive tabs
BORDER = "#26344D"
BORDER_STRONG = "#33466B"

TEXT = "#E5E7EB"
TEXT_STRONG = "#F8FAFC"
MUTED = "#94A3B8"
FAINT = "#64748B"

BRAND = "#2563EB"
BRAND_HOVER = "#3B82F6"
BRAND_PRESSED = "#1D4ED8"
BRAND_SOFT = "#1D4ED8"
ACCENT_TEXT = "#93C5FD"   # section headers

SUCCESS = "#10B981"
SUCCESS_HOVER = "#34D399"
SUCCESS_PRESSED = "#059669"
WARNING = "#F59E0B"
WARNING_HOVER = "#FBBF24"
WARNING_PRESSED = "#B45309"
DANGER = "#EF4444"
DANGER_HOVER = "#F87171"
DANGER_PRESSED = "#B91C1C"
INFO = "#38BDF8"

DISABLED_BG = "#1B2439"
DISABLED_FG = "#5B6B85"
FOCUS = "#60A5FA"

DANGER_BG = "#2A1A1F"
WARNING_BG = "#3A2F12"
SUCCESS_BG = "#0F2A22"
INFO_BG = "#122238"

# ═══════════════════════════════════════════════════════════════
#  TYPOGRAPHY / SPACING / RADIUS / SIZES
# ═══════════════════════════════════════════════════════════════
FONT_FAMILY = '"Inter","Noto Sans","DejaVu Sans","Segoe UI",sans-serif'
FONT_MONO = '"DejaVu Sans Mono","JetBrains Mono",monospace'

FS_BASE = 12
FS_SMALL = 11
FS_TITLE = 18
FS_APP = 20
FS_STAT = 22

# spacing scale (px)
SP_XS, SP_SM, SP_MD, SP_LG, SP_XL = 4, 8, 12, 16, 24

# border radius (px)
R_SM, R_MD, R_LG = 4, 6, 8

# control metrics (px)
BTN_H, BTN_H_SM, BTN_H_LG = 28, 24, 34
BTN_PAD_H = 14
INPUT_H = 26
ICON_SM, ICON_MD, ICON_LG = 16, 18, 24

# ═══════════════════════════════════════════════════════════════
#  BUTTON VARIANTS
# ═══════════════════════════════════════════════════════════════
# variant name -> objectName used by build_stylesheet()
VARIANTS = {
    "primary": "btnPrimary",
    "secondary": "btnSecondary",
    "tertiary": "btnTertiary",
    "destructive": "btnDestructive",
    "success": "btnSuccess",
    "warning": "btnWarning",
    "icon": "btnIcon",
    "toolbar": "btnToolbar",
    "bar": "btnBar",
}

# legacy object names (already used across the pages) mapped onto variants
LEGACY_ALIASES = {
    "secondary": "secondary",
    "success": "success",
    "danger": "destructive",
    "warning": "warning",
}

# legacy objectNames that must keep the *same* look as their shared variant so
# the existing page markup is not restyled page-by-page.
LEGACY_SELECTORS = {
    "primary": ("primary",),
    "secondary": ("secondary",),
    "destructive": ("danger",),
    "success": ("success",),
    "warning": ("warning",),
}


def _button_qss() -> str:
    """QSS for every button variant and interaction state."""
    blocks: list[str] = []

    def block(selector: str, bg: str, fg: str, border: str = "transparent") -> str:
        return f"{selector} {{ background:{bg}; color:{fg}; border:1px solid {border}; }}"

    def variant(name: str, bg: str, hover: str, pressed: str, fg: str = "#FFFFFF",
                border: str = "transparent", hover_border: str = "") -> str:
        hb = hover_border or (BRAND_HOVER if bg == BRAND else border)
        selectors = [VARIANTS[name], *LEGACY_SELECTORS.get(name, ())]
        out: list[str] = []
        for obj in selectors:
            out.extend([
                block(f"QPushButton#{obj}", bg, fg, border),
                block(f"QPushButton#{obj}:hover", hover, fg, hb),
                block(f"QPushButton#{obj}:pressed", pressed, fg, hb),
                block(f"QPushButton#{obj}:focus", bg, fg, FOCUS),
                block(f"QPushButton#{obj}:disabled", DISABLED_BG, DISABLED_FG, BORDER),
            ])
        return "\n".join(out)

    blocks.append(variant("primary", BRAND, BRAND_HOVER, BRAND_PRESSED))
    blocks.append(variant("secondary", SURFACE_HI, "#273449", "#1B2439", fg=TEXT,
                          border=BORDER, hover_border=BORDER_STRONG))
    blocks.append(variant("tertiary", "transparent", SURFACE, SURFACE_HI, fg=MUTED,
                          border="transparent", hover_border=BORDER))
    blocks.append(variant("destructive", DANGER_PRESSED, DANGER, "#7F1D1D"))
    blocks.append(variant("success", SUCCESS_PRESSED, SUCCESS, SUCCESS_PRESSED))
    blocks.append(variant("warning", WARNING_PRESSED, WARNING, WARNING_PRESSED))
    # full-width action bar button (CAD page and Reports banners)
    blocks.append(variant("bar", BRAND, BRAND_HOVER, BRAND_PRESSED))

    # icon-only + toolbar buttons: square-ish, quiet, with a clear focus ring
    for obj in (VARIANTS["icon"], VARIANTS["toolbar"]):
        blocks.append("\n".join([
            block(f"QPushButton#{obj}", "transparent", TEXT, "transparent"),
            block(f"QPushButton#{obj}:hover", SURFACE, TEXT_STRONG, BORDER),
            block(f"QPushButton#{obj}:pressed", SURFACE_HI, TEXT_STRONG, BORDER_STRONG),
            block(f"QPushButton#{obj}:focus", "transparent", TEXT, FOCUS),
            block(f"QPushButton#{obj}:disabled", "transparent", FAINT, "transparent"),
        ]))
    return "\n".join(blocks)


def build_stylesheet() -> str:
    """Generate the whole application style sheet from the tokens above."""
    return f"""
* {{ font-family: {FONT_FAMILY}; }}
QWidget {{ background:{BG_SOFT}; color:{TEXT}; font-size:{FS_BASE}px; }}
QMainWindow, QStackedWidget, QSplitter {{ background:{BG}; }}
QDialog {{ background:{BG}; }}
QLabel {{ background:transparent; }}
QWidget#plain {{ background:transparent; }}
QWidget#page {{ background:{BG}; }}
QToolTip {{ background:{SURFACE}; color:{TEXT}; border:1px solid {BORDER}; padding:4px; }}

/* ── header / title bar ───────────────────────────────── */
QFrame#header {{ background:{BG}; border-bottom:1px solid {BORDER}; }}
QFrame#header QLabel {{ background:transparent; }}
QToolButton#sidebarToggle {{ background:transparent; color:{TEXT}; border:1px solid transparent;
    border-radius:{R_MD}px; padding:5px; }}
QToolButton#sidebarToggle:hover {{ background:{SURFACE}; border:1px solid {BORDER}; }}
QToolButton#sidebarToggle:focus {{ border:1px solid {FOCUS}; }}
QToolButton#sidebarToggle:pressed, QToolButton#sidebarToggle:checked {{ background:{SURFACE_HI}; }}
QLabel#appTitle {{ font-size:{FS_APP}px; font-weight:700; color:{FOCUS}; }}
QLabel#appSub {{ color:{MUTED}; font-size:{FS_SMALL}px; }}
QLabel#pageTitle {{ font-size:{FS_TITLE}px; font-weight:700; color:{TEXT_STRONG}; background:transparent; }}
QLabel#pageSub {{ color:{MUTED}; font-size:{FS_BASE}px; background:transparent; }}
QLabel#muted {{ color:{MUTED}; background:transparent; }}
QLabel#section {{ color:{ACCENT_TEXT}; font-size:{FS_SMALL}px; font-weight:700;
    letter-spacing:1px; background:transparent; }}
QLabel#hint {{ color:{MUTED}; font-size:{FS_SMALL}px; background:transparent; }}
QLabel#warn {{ color:{WARNING}; font-size:{FS_SMALL}px; background:transparent; }}
QLabel#error {{ color:{DANGER}; font-size:{FS_SMALL}px; background:transparent; }}

/* ── page scaffold: header + action bar + body ─────────── */
QFrame#pageHeader {{ background:transparent; border-bottom:1px solid {BORDER}; }}
QFrame#actionBar {{ background:{BG_SOFT}; border:1px solid {BORDER}; border-radius:{R_MD}px; }}
QFrame#emptyState {{ background:{SURFACE}; border:1px dashed {BORDER_STRONG}; border-radius:{R_LG}px; }}
QLabel#emptyTitle {{ color:{TEXT_STRONG}; font-size:{FS_BASE + 1}px; font-weight:700; background:transparent; }}
QLabel#emptyHint {{ color:{MUTED}; font-size:{FS_SMALL}px; background:transparent; }}

/* ── workflow bar ─────────────────────────────────────── */
QFrame#workflow {{ background:{BG_SOFT}; border-bottom:1px solid {BORDER}; }}
QPushButton#step {{ background:transparent; color:{MUTED}; border:0;
    border-bottom:3px solid transparent; border-radius:0; padding:9px 16px; font-weight:600; }}
QPushButton#step:hover {{ color:{TEXT}; background:{SURFACE}; }}
QPushButton#step:focus {{ color:{TEXT}; border-bottom:3px solid {FOCUS}; }}
QPushButton#step[state="done"] {{ color:{SUCCESS}; }}
QPushButton#step[state="error"] {{ color:{DANGER}; }}
QPushButton#step[current="true"] {{ color:white; border-bottom:3px solid {BRAND}; background:{SURFACE}; }}
QLabel#arrow {{ color:{BORDER_STRONG}; background:transparent; }}

/* ── sidebar / cards / stats ──────────────────────────── */
QFrame#sidebar {{ background:{BG_SOFT}; border-right:1px solid {BORDER}; }}
QFrame#card, QFrame#bestCard {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:{R_LG}px; }}
QFrame#card QLabel, QFrame#bestCard QLabel {{ background:transparent; }}
QFrame#bestCard {{ border:1px solid {WARNING}; }}
QLabel#statValue {{ font-size:{FS_STAT}px; font-weight:700; color:{TEXT_STRONG}; }}
QLabel#statCap {{ font-size:{FS_SMALL}px; color:{MUTED}; }}

/* ── status pills ─────────────────────────────────────── */
QFrame#pill {{ border-radius:{R_LG}px; padding:1px; }}
QLabel#pillText {{ font-size:{FS_SMALL}px; font-weight:700; letter-spacing:0.4px; background:transparent; }}
QFrame#pill[level="ok"] {{ background:{SUCCESS_BG}; border:1px solid {SUCCESS}; }}
QFrame#pill[level="stale"] {{ background:{WARNING_BG}; border:1px solid {WARNING}; }}
QFrame#pill[level="error"] {{ background:{DANGER_BG}; border:1px solid {DANGER}; }}
QFrame#pill[level="info"] {{ background:{INFO_BG}; border:1px solid {INFO}; }}
QFrame#pill[level="muted"] {{ background:{SURFACE_HI}; border:1px solid {BORDER_STRONG}; }}
QFrame#pill[level="ok"] QLabel#pillText {{ color:{SUCCESS}; }}
QFrame#pill[level="stale"] QLabel#pillText {{ color:{WARNING}; }}
QFrame#pill[level="error"] QLabel#pillText {{ color:{DANGER}; }}
QFrame#pill[level="info"] QLabel#pillText {{ color:{INFO}; }}
QFrame#pill[level="muted"] QLabel#pillText {{ color:{MUTED}; }}

/* ── group boxes ──────────────────────────────────────── */
QGroupBox {{ background:transparent; border:1px solid {BORDER}; border-radius:{R_LG}px;
    margin-top:14px; padding:12px 10px 8px 10px; color:{ACCENT_TEXT}; font-weight:700; }}
QGroupBox::title {{ subcontrol-origin:margin; left:12px; padding:0 6px; background:{BG}; }}

/* ── buttons ──────────────────────────────────────────── */
QPushButton {{ background:{BRAND}; color:white; border:1px solid transparent;
    border-radius:{R_SM}px; padding:6px {BTN_PAD_H}px; font-weight:600; min-height:{BTN_H - 14}px; }}
QPushButton:hover {{ background:{BRAND_HOVER}; }}
QPushButton:pressed {{ background:{BRAND_PRESSED}; }}
QPushButton:focus {{ border:1px solid {FOCUS}; }}
QPushButton:disabled {{ background:{DISABLED_BG}; color:{DISABLED_FG}; border:1px solid {BORDER}; }}
QPushButton:flat {{ border:0; background:transparent; }}
{_button_qss()}

/* ── inputs ───────────────────────────────────────────── */
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{ background:{SURFACE_HI}; color:#F9FAFB;
    border:1px solid {BORDER_STRONG}; border-radius:{R_SM}px; padding:4px 8px; min-height:18px; }}
QLineEdit:hover, QDoubleSpinBox:hover, QSpinBox:hover, QComboBox:hover {{ border:1px solid {BORDER_STRONG}; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {{ border:1px solid {FOCUS}; }}
QLineEdit:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled, QComboBox:disabled {{
    background:{DISABLED_BG}; color:{DISABLED_FG}; }}
QLineEdit[invalid="true"] {{ border:1px solid {DANGER}; background:{DANGER_BG}; }}
QComboBox::drop-down {{ border:0; width:18px; }}
QComboBox QAbstractItemView {{ background:{SURFACE_HI}; color:{TEXT};
    selection-background-color:{BRAND}; border:1px solid {BORDER_STRONG}; }}

/* ── tables ───────────────────────────────────────────── */
QTableWidget {{ background:{BG}; alternate-background-color:#0F1A2E; color:{TEXT};
    gridline-color:{BORDER}; border:1px solid {BORDER}; font-size:{FS_SMALL}px;
    selection-background-color:{BRAND_SOFT}; selection-color:white; }}
QHeaderView {{ background:{SURFACE}; }}
QHeaderView::section {{ background:{SURFACE}; color:{ACCENT_TEXT}; padding:5px 6px; border:0;
    border-right:1px solid {BORDER}; border-bottom:1px solid {BORDER}; font-weight:700;
    font-size:{FS_SMALL}px; }}
QHeaderView::section:last {{ border-right:0; }}
QTableCornerButton::section {{ background:{SURFACE}; border:0; }}
QTableWidget::item {{ padding:3px 6px; }}

/* ── text / lists ─────────────────────────────────────── */
QTextEdit {{ background:{BG}; color:#86EFAC; border:1px solid {BORDER}; font-family:{FONT_MONO}; }}
QListWidget {{ background:transparent; border:0; outline:0; }}
QListWidget::item {{ padding:7px 8px; border-radius:{R_SM}px; margin:1px 0; }}
QListWidget::item:selected {{ background:{BRAND}; color:white; }}
QListWidget::item:hover:!selected {{ background:{SURFACE_HI}; }}
QListWidget::item:focus {{ border:1px solid {FOCUS}; }}

/* ── tabs: one visual language (underline), matching the workflow bar ── */
QTabWidget::pane {{ border:1px solid {BORDER}; border-radius:{R_SM}px; top:-1px; }}
QTabBar {{ background:transparent; }}
QTabBar::tab {{ background:transparent; color:{MUTED}; padding:7px 14px;
    border:0; border-bottom:2px solid transparent; font-weight:600; }}
QTabBar::tab:hover {{ color:{TEXT}; }}
QTabBar::tab:selected {{ color:{TEXT_STRONG}; border-bottom:2px solid {BRAND}; background:{SURFACE}; }}

QCheckBox, QRadioButton {{ background:transparent; color:{TEXT}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color:{DISABLED_FG}; }}

/* ── status bar / menus / scrollbars ──────────────────── */
QStatusBar {{ background:{BG}; border-top:1px solid {BORDER}; color:{MUTED}; }}
QStatusBar QLabel {{ background:transparent; }}
QStatusBar::item {{ border:0; }}
QToolButton#collapse {{ background:transparent; color:{ACCENT_TEXT}; border:0; font-weight:700; }}
QSplitter::handle {{ background:{BORDER}; }}
QSplitter::handle:hover {{ background:{BRAND}; }}
QFrame#staleBanner {{ background:{WARNING_BG}; border:1px solid {WARNING}; border-radius:{R_MD}px; }}
QFrame#staleBanner QLabel {{ color:{WARNING}; font-weight:600; background:transparent; }}
QScrollArea {{ background:transparent; border:0; }}
QScrollBar:vertical {{ background:{BG}; width:12px; margin:0; }}
QScrollBar:horizontal {{ background:{BG}; height:12px; margin:0; }}
QScrollBar::handle:vertical {{ background:{BORDER_STRONG}; border-radius:5px; min-height:28px; margin:2px; }}
QScrollBar::handle:horizontal {{ background:{BORDER_STRONG}; border-radius:5px; min-width:28px; margin:2px; }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background:{BRAND}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
QMenuBar {{ background:{BG}; color:{TEXT}; }}
QMenuBar::item {{ background:transparent; padding:5px 10px; }}
QMenuBar::item:selected {{ background:{SURFACE}; }}
QMenu {{ background:{SURFACE}; color:{TEXT}; border:1px solid {BORDER}; padding:4px; }}
QMenu::item {{ padding:5px 24px 5px 18px; background:transparent; }}
QMenu::item:selected {{ background:{BRAND}; color:#FFFFFF; }}
QMenu::item:disabled {{ color:{MUTED}; }}
QMenu::separator {{ height:1px; background:{BORDER}; margin:4px 8px; }}

/* ── progress / busy feedback ─────────────────────────── */
QProgressBar {{ background:{SURFACE_HI}; border:1px solid {BORDER}; border-radius:{R_SM}px;
    text-align:center; color:{TEXT}; min-height:16px; }}
QProgressBar::chunk {{ background:{BRAND}; border-radius:{R_SM}px; }}
"""


STYLESHEET = build_stylesheet()


# ═══════════════════════════════════════════════════════════════
#  BUTTON FACTORY
# ═══════════════════════════════════════════════════════════════
def variant_object_name(variant: str | None) -> str:
    """Map a variant name (or legacy objectName) to the shared objectName."""
    if not variant:
        return VARIANTS["primary"]
    if variant in VARIANTS:
        return VARIANTS[variant]
    if variant in LEGACY_ALIASES:
        return VARIANTS[LEGACY_ALIASES[variant]]
    # allow raw object names ("step", "collapse", custom names)
    return variant


def apply_variant(button: QPushButton, variant: str | None) -> None:
    """Re-style an existing button onto the shared button system."""
    button.setObjectName(variant_object_name(variant))
    # re-polish so the new objectName selector takes effect immediately
    style = button.style()
    if style is not None:
        style.unpolish(button)
        style.polish(button)


def make_button(
    text: str = "",
    variant: str | None = "primary",
    *,
    slot=None,
    tip: str | None = None,
    icon=None,
    icon_size: int = ICON_MD,
    object_name: str | None = None,
    full_width: bool = False,
    small: bool = False,
) -> QPushButton:
    """Create a button that already belongs to the shared button system."""
    button = QPushButton(text)
    button.setObjectName(object_name or variant_object_name(variant))
    button.setCursor(Qt.PointingHandCursor)
    button.setMinimumHeight(BTN_H_SM if small else BTN_H)
    if full_width:
        button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    if icon is not None:
        button.setIcon(icon)
        button.setIconSize(QSizeArg(icon_size))
    if tip:
        button.setToolTip(tip)
    if slot is not None:
        button.clicked.connect(lambda _=False: slot())
    return button


class QSizeArg:
    """Tiny helper so ``make_button`` does not need to import QSize lazily."""

    def __new__(cls, value: int):
        from PySide6.QtCore import QSize

        return QSize(value, value)


# ═══════════════════════════════════════════════════════════════
#  DISABLED-STATE EXPLANATIONS
# ═══════════════════════════════════════════════════════════════
def set_disabled_reason(widget, reason: str | None) -> None:
    """Attach *why* a control is unavailable (tooltip + accessible description)."""
    text = (reason or "").strip()
    widget.setAccessibleDescription(text)
    widget.setProperty("unavailableReason", text)
    widget.setToolTip(f"Unavailable — {text}" if text else "")


def clear_disabled_reason(widget) -> None:
    widget.setAccessibleDescription("")
    widget.setProperty("unavailableReason", "")
    widget.setToolTip("")


class ReasonButton(QPushButton):
    """Button that keeps its "why is this unavailable" explanation in step.

    ``changeEvent`` is one of Qt's own virtual methods, so Qt dispatches it
    directly to this Python subclass: no event filter and no second ``QObject``
    is ever created. That matters because installing a Python event filter on
    ordinary application buttons puts extra objects into the reference graph and
    changes garbage-collection timing (it reproduced a native crash in the
    background DXF reader tests). A subclass keeps widget construction and
    lifetime exactly as before.

    ``reason`` is shown while the button is disabled, ``enabled_tooltip`` is
    restored as soon as the button becomes usable again. A gate that computes a
    more precise explanation can still call :func:`set_disabled_reason` right
    after its own ``setEnabled(False)`` and it will win, because the enabled
    state change is delivered first.
    """

    def __init__(self, text: str = "", reason: str = "",
                 enabled_tooltip: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self._unavailable_reason = (reason or "").strip()
        self._enabled_tooltip = enabled_tooltip
        self._sync_disabled_reason()

    def changeEvent(self, event) -> None:  # noqa: N802 (Qt virtual)
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._sync_disabled_reason()

    def set_unavailable_reason(self, reason: str) -> None:
        """Replace the explanation used the next time this button is disabled."""
        self._unavailable_reason = (reason or "").strip()
        self._sync_disabled_reason()

    def _sync_disabled_reason(self) -> None:
        if self.isEnabled():
            self.setAccessibleDescription("")
            self.setProperty("unavailableReason", "")
            self.setToolTip(self._enabled_tooltip)
        else:
            set_disabled_reason(self, self._unavailable_reason)


def explain_enabled_state(widget, conditions: dict, messages: dict, order, *,
                          enabled: bool | None = None) -> str:
    """Enable/disable *widget* and explain a disabled state.

    ``conditions`` maps a gate name to a boolean, ``messages`` maps the same
    names to a human readable reason, and ``order`` defines which failing gate is
    reported first (the most important / most upstream one).
    """
    if enabled is None:
        enabled = all(conditions.values())
    widget.setEnabled(bool(enabled))
    if enabled:
        clear_disabled_reason(widget)
        return ""
    reason = first_blocking_reason(conditions, messages, order)
    set_disabled_reason(widget, reason)
    return reason


def first_blocking_reason(conditions: dict, messages: dict, order) -> str:
    """Return the reason for the first failing gate, in priority order."""
    for name in order:
        if not conditions.get(name, True):
            return messages.get(name, f"{name} is not satisfied.")
    for name, ok in conditions.items():
        if not ok:
            return messages.get(name, f"{name} is not satisfied.")
    return ""


# ═══════════════════════════════════════════════════════════════
#  SHARED WIDGETS
# ═══════════════════════════════════════════════════════════════
LEVEL_ALIASES = {
    "ok": "ok", "success": "ok", "current": "ok", "ready": "ok",
    "stale": "stale", "warning": "stale", "warn": "stale",
    "error": "error", "danger": "error", "blocked": "error",
    "info": "info", "muted": "muted", "unknown": "muted", "": "muted",
}


class StatusPill(QFrame):
    """Consistent status chip: ok / stale / error / info / muted."""

    def __init__(self, text: str = "", level: str = "muted"):
        super().__init__()
        self.setObjectName("pill")
        self.setProperty("level", LEVEL_ALIASES.get(str(level).lower(), "muted"))
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 2, 8, 2)
        row.setSpacing(4)
        self._label = QLabel(text)
        self._label.setObjectName("pillText")
        row.addWidget(self._label)

    def set_status(self, text: str, level: str | None = None) -> None:
        self._label.setText(text)
        if level is not None:
            self.setProperty("level", LEVEL_ALIASES.get(str(level).lower(), "muted"))
            style = self.style()
            if style is not None:
                style.unpolish(self)
                style.polish(self)

    def text(self) -> str:
        return self._label.text()


def make_status_pill(text: str = "", level: str = "muted") -> StatusPill:
    return StatusPill(text, level)
