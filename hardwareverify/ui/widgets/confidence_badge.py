"""Confidence level badge widget (theme-aware)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from hardwareverify.core.models import Confidence
from hardwareverify.ui.theme import ThemeManager


class ConfidenceBadge(QLabel):
    """Pill-shaped badge indicating data confidence level."""

    def __init__(self, confidence: Confidence = Confidence.MEDIUM, parent=None) -> None:
        super().__init__(parent)
        self._confidence = confidence
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_confidence(confidence)

    def set_confidence(self, confidence: Confidence) -> None:
        self._confidence = confidence
        c = ThemeManager.get_colors()
        text = confidence.value.upper()
        if confidence == Confidence.HIGH:
            bg_color = c["accent_success_bg"]
            text_color = c["accent_success_text"]
            border_color = c["accent_success"]
        elif confidence == Confidence.MEDIUM:
            bg_color = c["accent_warning_bg"]
            text_color = c["accent_warning_text"]
            border_color = c["accent_warning"]
        else:
            bg_color = c["accent_danger_bg"]
            text_color = c["accent_danger_text"]
            border_color = c["accent_danger"]

        self.setText(f" {text} ")
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: {text_color};
                border: 1px solid {border_color};
                border-radius: 5px;
                font-size: 10px;
                font-weight: 700;
                padding: 2px 7px;
                min-width: 52px;
            }}
        """)

    def refresh_theme(self) -> None:
        self.set_confidence(self._confidence)
