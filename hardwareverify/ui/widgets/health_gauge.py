"""Circular health score gauge widget (theme-aware, zero blue)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from hardwareverify.core.models import Status
from hardwareverify.ui.theme import ThemeManager


class HealthGauge(QWidget):
    """Visual circular gauge displaying a 0-100 score and status."""

    def __init__(
        self,
        score: int = 100,
        status: Status = Status.PASS,
        size: int = 110,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._score = max(0, min(100, score))
        self._status = status
        self._size = size
        self.setFixedSize(size, size)

    def set_score(self, score: int, status: Status = Status.PASS) -> None:
        self._score = max(0, min(100, score))
        self._status = status
        self.update()

    def paintEvent(self, event) -> None:
        colors = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        side = min(w, h)
        stroke_width = 8 if side >= 100 else 6

        rect = QRectF(
            (w - side) / 2 + stroke_width / 2 + 4,
            (h - side) / 2 + stroke_width / 2 + 4,
            side - stroke_width - 8,
            side - stroke_width - 8,
        )

        start_angle = 225 * 16
        span_angle = -270 * 16

        # Background track arc
        bg_pen = QPen(QColor(colors["gauge_bg"]), stroke_width)
        bg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(bg_pen)
        painter.drawArc(rect, start_angle, span_angle)

        # Score accent color
        if self._status == Status.NOT_TESTED:
            color = QColor(colors["text_muted"])
        elif self._score >= 80:
            color = QColor(colors["accent_success"])
        elif self._score >= 50:
            color = QColor(colors["accent_warning"])
        else:
            color = QColor(colors["accent_danger"])

        # Foreground score arc
        if self._status != Status.NOT_TESTED:
            val_span = int((-270 * 16) * (self._score / 100.0))
            fg_pen = QPen(color, stroke_width)
            fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(fg_pen)
            painter.drawArc(rect, start_angle, val_span)

        # Center score number
        painter.setPen(QColor(colors["text_primary"]))
        score_font_pt = 19 if side >= 100 else 14
        painter.setFont(QFont("Segoe UI", score_font_pt, QFont.Weight.Bold))

        score_rect = QRectF(0, h * 0.25, w, h * 0.34)
        score_text = "—" if self._status == Status.NOT_TESTED else str(self._score)
        painter.drawText(score_rect, Qt.AlignmentFlag.AlignCenter, score_text)

        # Status subtitle
        sub_pt = 8 if side >= 100 else 7
        painter.setFont(QFont("Segoe UI", sub_pt, QFont.Weight.DemiBold))
        painter.setPen(color)
        painter.drawText(
            QRectF(0, h * 0.59, w, h * 0.22),
            Qt.AlignmentFlag.AlignCenter,
            self._status.value.upper(),
        )
        painter.end()
