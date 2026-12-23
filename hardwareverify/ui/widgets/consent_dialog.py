"""Consent dialog displayed before executing intensive stress tests."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from hardwareverify.ui.theme import ThemeManager


class StressTestConsentDialog(QDialog):
    """Explains system load, heat, and fan noise before launching a Full Test."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Consent Required — Intensive Hardware Tests")
        self.setFixedSize(530, 380)
        self.setModal(True)

        self._setup_ui()

    def _setup_ui(self) -> None:
        c = ThemeManager.get_colors()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("⚠ System Stress Test Consent")
        title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {c['accent_warning']};")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("highlightCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)

        info = QLabel(
            "You are about to launch a Full Verification Test. "
            "This executes active stress & benchmark workloads to test real stability:\n\n"
            "• Multi-core CPU stress & thermal throttling check (30s, higher fan noise/heat)\n"
            "• RAM bit-pattern integrity test (checkerboard, walking 1s/0s, PRNG)\n"
            "• Drive sequential & random 4K speed benchmark (safe temp file)\n\n"
            "Safety safeguards:\n"
            "• Automatic thermal emergency cut-off if CPU reaches 95°C\n"
            "• Only safe temporary files are used; personal files are never touched\n"
            "• You can cancel at any point and all temp files are cleaned up"
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 12px; line-height: 145%;")
        card_layout.addWidget(info)
        layout.addWidget(card)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("secondaryButton")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        self.proceed_btn = QPushButton("I Understand, Start Full Test")
        self.proceed_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.proceed_btn)

        layout.addLayout(btn_layout)
