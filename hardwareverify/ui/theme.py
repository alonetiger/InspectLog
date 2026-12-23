"""UI Theme definitions and manager — modern zero-blue Obsidian Carbon & Warm Stone themes."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

# Zero-blue modern dark theme: Obsidian Carbon + Emerald + Warm Amber
COLORS_DARK: dict[str, str] = {
    "name": "dark",
    "bg_main": "#0D0D0C",
    "bg_elevated": "#141413",
    "bg_card": "#1A1A18",
    "bg_card_alt": "#242421",
    "bg_card_hover": "#2E2E2A",
    "bg_input": "#141413",
    "accent_primary": "#10B981",
    "accent_primary_hover": "#059669",
    "accent_primary_pressed": "#047857",
    "accent_primary_soft": "rgba(16, 185, 129, 0.14)",
    "accent_primary_border": "rgba(16, 185, 129, 0.45)",
    "accent_secondary": "#F59E0B",
    "accent_secondary_soft": "rgba(245, 158, 11, 0.14)",
    "accent_secondary_border": "rgba(245, 158, 11, 0.42)",
    "accent_copper": "#F97316",
    "accent_success": "#10B981",
    "accent_success_text": "#34D399",
    "accent_success_bg": "#064E3B",
    "accent_warning": "#F59E0B",
    "accent_warning_text": "#FBBF24",
    "accent_warning_bg": "#451A03",
    "accent_danger": "#EF4444",
    "accent_danger_text": "#F87171",
    "accent_danger_bg": "#450A0A",
    "accent_info": "#F59E0B",
    "text_primary": "#F5F5F4",
    "text_secondary": "#A8A29E",
    "text_muted": "#78716C",
    "text_on_accent": "#FFFFFF",
    "border_subtle": "#2A2A26",
    "border_strong": "#3F3F39",
    "gauge_bg": "#282824",
    "hero_grad_start": "#1D1D1A",
    "hero_grad_end": "#121210",
    "table_grid": "#242421",
    "canvas_bg": "#111110",
}

# Zero-blue modern light theme: Warm Stone + Deep Emerald + Amber
COLORS_LIGHT: dict[str, str] = {
    "name": "light",
    "bg_main": "#F4F2ED",
    "bg_elevated": "#ECE9E1",
    "bg_card": "#FFFFFF",
    "bg_card_alt": "#EFECE5",
    "bg_card_hover": "#E4E0D6",
    "bg_input": "#FAF9F6",
    "accent_primary": "#059669",
    "accent_primary_hover": "#047857",
    "accent_primary_pressed": "#065F46",
    "accent_primary_soft": "rgba(5, 150, 105, 0.10)",
    "accent_primary_border": "rgba(5, 150, 105, 0.40)",
    "accent_secondary": "#D97706",
    "accent_secondary_soft": "rgba(217, 119, 6, 0.10)",
    "accent_secondary_border": "rgba(217, 119, 6, 0.40)",
    "accent_copper": "#EA580C",
    "accent_success": "#059669",
    "accent_success_text": "#065F46",
    "accent_success_bg": "#D1FAE5",
    "accent_warning": "#D97706",
    "accent_warning_text": "#92400E",
    "accent_warning_bg": "#FEF3C7",
    "accent_danger": "#DC2626",
    "accent_danger_text": "#991B1B",
    "accent_danger_bg": "#FEE2E2",
    "accent_info": "#D97706",
    "text_primary": "#1C1917",
    "text_secondary": "#57534E",
    "text_muted": "#78716C",
    "text_on_accent": "#FFFFFF",
    "border_subtle": "#E2DED4",
    "border_strong": "#CBC5B8",
    "gauge_bg": "#E5E2DA",
    "hero_grad_start": "#FFFFFF",
    "hero_grad_end": "#F2EFE8",
    "table_grid": "#EAE6DD",
    "canvas_bg": "#FAF9F6",
}


def build_stylesheet(c: dict[str, str]) -> str:
    """Generate a cohesive Qt stylesheet for the given zero-blue color palette."""
    return f"""
    QMainWindow, QWidget#centralWidget, QDialog {{
        background-color: {c["bg_main"]};
        color: {c["text_primary"]};
        font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {c["text_primary"]};
        font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    }}

    QWidget#scrollContent {{
        background-color: transparent;
    }}

    /* Cards & Surfaces */
    QFrame#cardFrame {{
        background-color: {c["bg_card"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 14px;
    }}

    QFrame#cardFrame:hover {{
        border: 1px solid {c["border_strong"]};
    }}

    QFrame#heroCard {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {c["hero_grad_start"]}, stop:1 {c["hero_grad_end"]});
        border: 1px solid {c["accent_primary_border"]};
        border-radius: 16px;
    }}

    QFrame#vitalBadge {{
        background-color: {c["bg_elevated"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 10px;
    }}

    QFrame#identityBanner {{
        background-color: {c["bg_elevated"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
    }}

    QFrame#highlightCard {{
        background-color: {c["accent_secondary_soft"]};
        border: 1px solid {c["accent_secondary_border"]};
        border-radius: 10px;
    }}

    QFrame#dangerCard {{
        background-color: rgba(239, 68, 68, 0.11);
        border: 1px solid rgba(239, 68, 68, 0.42);
        border-radius: 10px;
    }}

    QFrame#successCard {{
        background-color: {c["accent_primary_soft"]};
        border: 1px solid {c["accent_primary_border"]};
        border-radius: 10px;
    }}

    /* Buttons */
    QPushButton {{
        background-color: {c["accent_primary"]};
        color: {c["text_on_accent"]};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 9px 18px;
        font-weight: 700;
        font-size: 13px;
    }}

    QPushButton:hover {{
        background-color: {c["accent_primary_hover"]};
    }}

    QPushButton:pressed {{
        background-color: {c["accent_primary_pressed"]};
    }}

    QPushButton:disabled {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_muted"]};
        border: 1px solid {c["border_subtle"]};
    }}

    QPushButton#heroButton {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c["accent_primary"]}, stop:1 {c["accent_primary_hover"]});
        color: {c["text_on_accent"]};
        font-size: 17px;
        font-weight: 800;
        border-radius: 12px;
        padding: 12px 36px;
        border: 1px solid {c["accent_primary_border"]};
    }}

    QPushButton#heroButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c["accent_primary_hover"]}, stop:1 {c["accent_primary_pressed"]});
    }}

    QPushButton#secondaryButton {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_subtle"]};
        font-weight: 600;
        padding: 8px 14px;
        border-radius: 8px;
    }}

    QPushButton#secondaryButton:hover {{
        background-color: {c["bg_card_hover"]};
        border-color: {c["border_strong"]};
    }}

    QPushButton#subtleButton {{
        background-color: transparent;
        color: {c["text_secondary"]};
        border: 1px solid {c["border_subtle"]};
        font-weight: 600;
        font-size: 12px;
        padding: 6px 12px;
        border-radius: 8px;
    }}

    QPushButton#subtleButton:hover {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_primary"]};
        border-color: {c["border_strong"]};
    }}

    QPushButton#dangerButton {{
        background-color: {c["accent_danger"]};
        color: #FFFFFF;
        border: 1px solid transparent;
    }}

    QPushButton#dangerButton:hover {{
        background-color: #B91C1C;
    }}

    QPushButton#softPassButton {{
        background-color: {c["accent_success_bg"]};
        color: {c["accent_success_text"]};
        border: 1px solid {c["accent_primary_border"]};
        font-weight: 700;
        padding: 7px 14px;
        border-radius: 8px;
    }}

    QPushButton#softPassButton:hover {{
        background-color: {c["accent_primary"]};
        color: #FFFFFF;
    }}

    QPushButton#softDangerButton {{
        background-color: {c["accent_danger_bg"]};
        color: {c["accent_danger_text"]};
        border: 1px solid rgba(239, 68, 68, 0.45);
        font-weight: 700;
        padding: 7px 14px;
        border-radius: 8px;
    }}

    QPushButton#softDangerButton:hover {{
        background-color: {c["accent_danger"]};
        color: #FFFFFF;
    }}

    /* Filter Pills */
    QPushButton#filterPill {{
        background-color: {c["bg_card"]};
        color: {c["text_secondary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 16px;
        padding: 5px 14px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton#filterPill:hover:!checked {{
        background-color: {c["bg_card_hover"]};
        color: {c["text_primary"]};
        border-color: {c["border_strong"]};
    }}

    QPushButton#filterPill:checked {{
        background-color: {c["accent_primary"]};
        color: #FFFFFF;
        border: 1px solid {c["accent_primary"]};
    }}

    /* Status filter pills */
    QPushButton#statusPill {{
        background-color: {c["bg_elevated"]};
        color: {c["text_secondary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 700;
    }}

    QPushButton#statusPill:hover:!checked {{
        background-color: {c["bg_card_hover"]};
        color: {c["text_primary"]};
    }}

    QPushButton#statusPill:checked {{
        background-color: {c["accent_secondary_soft"]};
        color: {c["accent_secondary"]};
        border: 1px solid {c["accent_secondary_border"]};
    }}

    /* Labels */
    QLabel {{
        color: {c["text_primary"]};
        background-color: transparent;
    }}

    QLabel#textMuted {{
        color: {c["text_muted"]};
        font-size: 12px;
    }}

    QLabel#textSecondary {{
        color: {c["text_secondary"]};
    }}

    QLabel#accentText {{
        color: {c["accent_primary"]};
        font-weight: 700;
    }}

    QLabel#warmAccentText {{
        color: {c["accent_secondary"]};
        font-weight: 700;
    }}

    QLabel#pageTitle {{
        font-size: 24px;
        font-weight: 800;
        color: {c["text_primary"]};
    }}

    QLabel#pageSubtitle {{
        font-size: 13px;
        color: {c["text_secondary"]};
    }}

    QLabel#featurePill {{
        background-color: {c["accent_primary_soft"]};
        color: {c["accent_primary"]};
        border: 1px solid {c["accent_primary_border"]};
        padding: 4px 11px;
        border-radius: 12px;
        font-size: 11px;
        font-weight: 700;
    }}

    QLabel#adminBadgeOk {{
        background-color: {c["accent_success_bg"]};
        color: {c["accent_success_text"]};
        border: 1px solid {c["accent_primary_border"]};
        padding: 6px 12px;
        border-radius: 8px;
        font-size: 12px;
        font-weight: 700;
    }}

    QLabel#adminBadgeWarn {{
        background-color: {c["accent_warning_bg"]};
        color: {c["accent_warning_text"]};
        border: 1px solid {c["accent_secondary_border"]};
        padding: 6px 12px;
        border-radius: 8px;
        font-size: 12px;
        font-weight: 700;
    }}

    QLabel#counterBadge {{
        background-color: {c["bg_card_alt"]};
        color: {c["accent_secondary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 700;
    }}

    QLabel#counterBadgeOk {{
        background-color: {c["accent_success_bg"]};
        color: {c["accent_success_text"]};
        border: 1px solid {c["accent_primary_border"]};
        border-radius: 8px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 700;
    }}

    /* Inputs */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {c["bg_input"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
        padding: 7px 12px;
        font-size: 13px;
        selection-background-color: {c["accent_primary"]};
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1px solid {c["accent_primary"]};
    }}

    QComboBox::drop-down {{
        border: none;
        padding-right: 8px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {c["bg_card"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_strong"]};
        selection-background-color: {c["accent_primary_soft"]};
        selection-color: {c["accent_primary"]};
    }}

    /* Tables */
    QTableWidget {{
        background-color: {c["bg_elevated"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
        gridline-color: {c["table_grid"]};
        font-size: 12px;
        selection-background-color: {c["accent_primary_soft"]};
        selection-color: {c["text_primary"]};
    }}

    QTableWidget::item {{
        padding: 6px 8px;
    }}

    QHeaderView::section {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_secondary"]};
        font-weight: 700;
        padding: 7px 8px;
        border: none;
        border-bottom: 1px solid {c["border_subtle"]};
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid {c["border_subtle"]};
        background-color: {c["bg_card"]};
        border-radius: 10px;
    }}

    QTabBar::tab {{
        background-color: {c["bg_elevated"]};
        color: {c["text_secondary"]};
        padding: 9px 16px;
        font-size: 12px;
        font-weight: 700;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        margin-right: 4px;
        border: 1px solid transparent;
    }}

    QTabBar::tab:selected {{
        background-color: {c["bg_card"]};
        color: {c["accent_primary"]};
        border: 1px solid {c["border_subtle"]};
        border-bottom: none;
    }}

    QTabBar::tab:hover:!selected {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_primary"]};
    }}

    QTabBar QToolButton {{
        background-color: {c["bg_card_alt"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 4px;
    }}

    QTabBar QToolButton:hover {{
        background-color: {c["bg_card_hover"]};
    }}

    /* Menus */
    QMenu {{
        background-color: {c["bg_card"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_strong"]};
        border-radius: 8px;
        padding: 4px;
    }}

    QMenu::item {{
        padding: 7px 18px;
        border-radius: 6px;
    }}

    QMenu::item:selected {{
        background-color: {c["accent_primary_soft"]};
        color: {c["accent_primary"]};
    }}

    /* Progress Bar */
    QProgressBar {{
        background-color: {c["bg_card_alt"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 7px;
        text-align: center;
        color: {c["text_primary"]};
        font-weight: 700;
        font-size: 11px;
        min-height: 16px;
    }}

    QProgressBar::chunk {{
        background-color: {c["accent_primary"]};
        border-radius: 6px;
    }}

    /* Scroll Areas & Bars */
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {c["border_strong"]};
        min-height: 28px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {c["text_muted"]};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {c["border_strong"]};
        min-width: 28px;
        border-radius: 4px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* Tooltips */
    QToolTip {{
        background-color: {c["bg_card"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_strong"]};
        border-radius: 8px;
        padding: 7px 11px;
        font-size: 12px;
    }}

    /* Checkboxes, GroupBox, Log Text Viewer */
    QCheckBox {{
        spacing: 8px;
        color: {c["text_primary"]};
        font-size: 13px;
    }}

    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1px solid {c["border_strong"]};
        background-color: {c["bg_input"]};
    }}

    QCheckBox::indicator:checked {{
        background-color: {c["accent_primary"]};
        border: 1px solid {c["accent_primary"]};
    }}

    QCheckBox::indicator:hover {{
        border: 1px solid {c["accent_primary"]};
    }}

    QGroupBox {{
        border: 1px solid {c["border_subtle"]};
        border-radius: 10px;
        margin-top: 10px;
        padding-top: 12px;
        font-weight: 700;
        color: {c["text_primary"]};
        background-color: {c["bg_elevated"]};
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 6px;
        color: {c["accent_secondary"]};
        font-size: 12px;
    }}

    QPlainTextEdit, QTextEdit {{
        background-color: {c["bg_elevated"]};
        color: {c["text_primary"]};
        border: 1px solid {c["border_subtle"]};
        border-radius: 8px;
        padding: 8px;
        font-family: 'Consolas', 'Cascadia Mono', monospace;
        font-size: 11px;
    }}

    /* MessageBox */
    QMessageBox {{
        background-color: {c["bg_card"]};
        color: {c["text_primary"]};
    }}
    """


class ThemeManager:
    """Manages active theme application across the app."""

    _current_theme: str = "dark"

    @classmethod
    def current_theme(cls) -> str:
        return cls._current_theme

    @classmethod
    def is_dark(cls) -> bool:
        return cls._current_theme == "dark"

    @classmethod
    def get_colors(cls) -> dict[str, str]:
        return COLORS_DARK if cls._current_theme == "dark" else COLORS_LIGHT

    @classmethod
    def apply_theme(cls, app: QApplication, theme_name: str = "dark") -> None:
        if theme_name not in ("dark", "light"):
            theme_name = "dark"
        cls._current_theme = theme_name
        colors = cls.get_colors()
        qss = build_stylesheet(colors)
        app.setStyleSheet(qss)
