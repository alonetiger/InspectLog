"""Home landing page — asymmetric Bento layout (left Check PC hero, right 2x2 grid)."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.constants import APP_DISPLAY_NAME, APP_VERSION, LOGO_PATH
from hardwareverify.infra.admin import is_admin
from hardwareverify.ui.theme import ThemeManager


class HomePage(QWidget):
    """Bento dashboard matching the requested wireframe: tall left Check PC panel + 2x2 right grid."""

    check_pc_requested = Signal()
    quick_scan_requested = Signal()
    full_test_requested = Signal()
    seller_claims_requested = Signal()
    interactive_diagnostics_requested = Signal()
    live_monitor_requested = Signal()
    history_requested = Signal()
    theme_toggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._bento_cards: list[tuple[QFrame, str, QLabel, QPushButton]] = []
        self._setup_ui()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(36, 26, 36, 22)
        main_layout.setSpacing(20)

        # -------------------------------------------------------------
        # 1. Full-Width Top Header Bar
        # -------------------------------------------------------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        if os.path.exists(LOGO_PATH):
            logo_lbl = QLabel()
            pixmap = QPixmap(LOGO_PATH).scaledToHeight(38, Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pixmap)
            top_bar.addWidget(logo_lbl)
            top_bar.addSpacing(4)

        title_lbl = QLabel(APP_DISPLAY_NAME)
        title_lbl.setObjectName("pageTitle")
        top_bar.addWidget(title_lbl)

        elevated = is_admin()
        priv_dot = QLabel("● Elevated" if elevated else "● Standard")
        priv_dot.setObjectName("adminBadgeOk" if elevated else "adminBadgeWarn")
        priv_dot.setStyleSheet("padding: 3px 10px; font-size: 11px; border-radius: 10px;")
        priv_dot.setToolTip(
            "Running with elevated hardware access (full SMART & WMI telemetry)."
            if elevated
            else "Standard mode — some SMART/ACPI metrics may be unavailable."
        )
        top_bar.addWidget(priv_dot, alignment=Qt.AlignmentFlag.AlignVCenter)
        top_bar.addStretch()

        self.history_btn = QPushButton("History")
        self.history_btn.setObjectName("subtleButton")
        self.history_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.history_btn.clicked.connect(self.history_requested.emit)
        top_bar.addWidget(self.history_btn)

        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("secondaryButton")
        self.theme_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.theme_btn.clicked.connect(self.theme_toggled.emit)
        self._update_theme_button()
        top_bar.addWidget(self.theme_btn)

        main_layout.addLayout(top_bar)

        # Divider line matching wireframe header rule
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("max-height: 1px; background-color: #2A2A26; border: none;")
        self._divider = divider
        main_layout.addWidget(divider)

        # -------------------------------------------------------------
        # 2. Main Wireframe Body: Left Tall "Check PC" Panel + Right 2x2 Grid
        # -------------------------------------------------------------
        body_layout = QHBoxLayout()
        body_layout.setSpacing(20)

        # LEFT PANEL — Tall Check PC Action Card (~36% width)
        hero_card = QFrame()
        hero_card.setObjectName("heroCard")
        hero_layout = QVBoxLayout(hero_card)
        hero_layout.setContentsMargins(30, 32, 30, 28)
        hero_layout.setSpacing(14)

        hero_eyebrow = QLabel("INSTANT AUDIT")
        hero_eyebrow.setObjectName("accentText")
        hero_eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_eyebrow.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 1.5px;")
        hero_layout.addStretch(1)
        hero_layout.addWidget(hero_eyebrow)

        hero_title = QLabel("Inspect This PC")
        hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_title.setStyleSheet("font-size: 26px; font-weight: 800;")
        hero_layout.addWidget(hero_title)

        hero_desc = QLabel(
            "Verify CPU authenticity, battery wear, drive SMART health, RAM channels, "
            "GPU VRAM, and serial integrity with strict technical grading."
        )
        hero_desc.setObjectName("textSecondary")
        hero_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_desc.setWordWrap(True)
        hero_layout.addWidget(hero_desc)

        hero_layout.addSpacing(12)

        self.check_pc_btn = QPushButton("Check PC")
        self.check_pc_btn.setObjectName("heroButton")
        self.check_pc_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.check_pc_btn.setFixedHeight(62)
        self.check_pc_btn.setMinimumWidth(200)
        self.check_pc_btn.clicked.connect(self._on_check_pc_clicked)
        hero_layout.addWidget(self.check_pc_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        hero_layout.addSpacing(6)
        eta_lbl = QLabel("Read-only  ·  ~15s  ·  Detailed In-App Report")
        eta_lbl.setObjectName("textMuted")
        eta_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_layout.addWidget(eta_lbl)
        hero_layout.addStretch(2)

        self.history_count_lbl = QLabel("")
        self.history_count_lbl.setObjectName("textMuted")
        self.history_count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_layout.addWidget(self.history_count_lbl)

        body_layout.addWidget(hero_card, 36)

        # RIGHT 2x2 BENTO GRID (~64% width)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(18)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)

        card_full, self.full_btn = self._build_bento_card(
            tag="STRESS & BENCHMARK",
            title="Full Test",
            description=(
                "Complete hardware scan plus active CPU throttling stress, "
                "RAM bit-pattern integrity test, and disk read/write speed benchmark."
            ),
            btn_text="Run Full Test",
            slot=self.full_test_requested.emit,
        )
        grid.addWidget(card_full, 0, 0)

        card_claims, self.claims_btn = self._build_bento_card(
            tag="LISTING COMPARE",
            title="Seller Claims",
            description=(
                "Enter the CPU, RAM, storage, GPU, display, and battery health the seller "
                "advertised to automatically catch shortfalls or downgraded parts."
            ),
            btn_text="Set Claims",
            slot=self.seller_claims_requested.emit,
        )
        grid.addWidget(card_claims, 0, 1)

        card_tests, self.interactive_btn = self._build_bento_card(
            tag="MANUAL CHECKS",
            title="Hardware Tests",
            description=(
                "Guided interactive checks for dead pixels & backlight bleed, keyboard keys, "
                "touchpad, stereo speakers, microphone, webcam, and USB ports."
            ),
            btn_text="Open Tests",
            slot=self.interactive_diagnostics_requested.emit,
        )
        grid.addWidget(card_tests, 1, 0)

        card_monitor, self.monitor_btn = self._build_bento_card(
            tag="REAL-TIME",
            title="Live Monitor",
            description=(
                "Watch live CPU per-core load & clock, memory usage, disk MB/s, "
                "network KB/s, battery state, and NVIDIA GPU telemetry."
            ),
            btn_text="Open Monitor",
            slot=self.live_monitor_requested.emit,
        )
        grid.addWidget(card_monitor, 1, 1)

        body_layout.addLayout(grid, 64)
        main_layout.addLayout(body_layout, 1)

        # Minimal footer
        bot_bar = QHBoxLayout()
        ver_lbl = QLabel(f"{APP_DISPLAY_NAME} v{APP_VERSION}  ·  Strict Hardware Audit Engine")
        ver_lbl.setObjectName("textMuted")
        bot_bar.addWidget(ver_lbl)
        bot_bar.addStretch()
        main_layout.addLayout(bot_bar)

        self.quick_btn = self.check_pc_btn
        self._apply_accent_styles()

    def _build_bento_card(
        self,
        tag: str,
        title: str,
        description: str,
        btn_text: str,
        slot,
    ) -> tuple[QFrame, QPushButton]:
        card = QFrame()
        card.setObjectName("cardFrame")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)

        tag_lbl = QLabel(tag)
        tag_lbl.setObjectName("textMuted")
        tag_lbl.setStyleSheet("font-size: 10px; font-weight: 800; letter-spacing: 1.1px;")
        layout.addWidget(tag_lbl)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 20px; font-weight: 800;")
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("textSecondary")
        desc_lbl.setStyleSheet("font-size: 12.5px;")
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)
        layout.addStretch()

        btn = QPushButton(btn_text)
        btn.setObjectName("secondaryButton")
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setFixedHeight(40)
        btn.clicked.connect(slot)
        layout.addWidget(btn)

        self._bento_cards.append((card, "", tag_lbl, btn))
        return card, btn

    def _apply_accent_styles(self) -> None:
        c = ThemeManager.get_colors()
        self._divider.setStyleSheet(f"max-height: 1px; background-color: {c['border_subtle']}; border: none;")
        for card, _accent, tag_lbl, btn in self._bento_cards:
            card.setStyleSheet(
                f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; "
                f"border-radius: 14px; }}"
                f"QFrame#cardFrame:hover {{ border: 1px solid {c['accent_primary_border']}; }}"
            )
            tag_lbl.setStyleSheet(
                f"color: {c['text_muted']}; font-size: 10px; font-weight: 800; letter-spacing: 1.1px;"
            )
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {c['bg_card_alt']}; color: {c['text_primary']}; "
                f"border: 1px solid {c['border_subtle']}; border-radius: 9px; font-weight: 700; }}"
                f"QPushButton:hover {{ background-color: {c['accent_primary']}; color: #FFFFFF; border-color: {c['accent_primary']}; }}"
            )

    def _update_theme_button(self) -> None:
        self.theme_btn.setText("Light" if ThemeManager.is_dark() else "Dark")

    def set_history_count(self, count: int) -> None:
        if count > 0:
            self.history_count_lbl.setText(f"{count} saved scan{'s' if count != 1 else ''} in history")
        else:
            self.history_count_lbl.setText("")

    def refresh_theme(self) -> None:
        self._update_theme_button()
        self._apply_accent_styles()

    def _on_check_pc_clicked(self) -> None:
        self.check_pc_requested.emit()
