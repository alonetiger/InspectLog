"""Interactive Mouse and Touchpad diagnostic widget (zero-blue, theme-aware)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.infra.logging import get_logger
from hardwareverify.ui.theme import ThemeManager

logger = get_logger("mouse_test_widget")


class MouseGraphicWidget(QWidget):
    """Visual diagram of a mouse highlighting pressed buttons."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(140, 200)

        self.left_pressed = False
        self.right_pressed = False
        self.middle_pressed = False

    def paintEvent(self, event) -> None:
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        body_rect = QRectF(10, 10, 120, 180)
        painter.setPen(QPen(QColor(c["border_strong"]), 2))
        painter.setBrush(QColor(c["bg_elevated"]))
        painter.drawRoundedRect(body_rect, 60, 60)

        left_color = QColor(c["accent_primary"]) if self.left_pressed else QColor(c["bg_card_alt"])
        painter.setBrush(left_color)
        painter.drawRoundedRect(QRectF(15, 15, 50, 60), 20, 20)

        right_color = QColor(c["accent_primary"]) if self.right_pressed else QColor(c["bg_card_alt"])
        painter.setBrush(right_color)
        painter.drawRoundedRect(QRectF(75, 15, 50, 60), 20, 20)

        mid_color = QColor(c["accent_secondary"]) if self.middle_pressed else QColor(c["border_strong"])
        painter.setBrush(mid_color)
        painter.drawRoundedRect(QRectF(60, 25, 20, 40), 10, 10)

        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.setPen(QColor("#FFFFFF") if self.left_pressed else QColor(c["text_secondary"]))
        painter.drawText(QRectF(15, 30, 50, 30), Qt.AlignmentFlag.AlignCenter, "L")

        painter.setPen(QColor("#FFFFFF") if self.right_pressed else QColor(c["text_secondary"]))
        painter.drawText(QRectF(75, 30, 50, 30), Qt.AlignmentFlag.AlignCenter, "R")

        painter.setPen(QColor("#111110") if self.middle_pressed else QColor(c["text_primary"]))
        painter.drawText(QRectF(60, 32, 20, 25), Qt.AlignmentFlag.AlignCenter, "M")

        painter.end()


class MouseCanvas(QFrame):
    """Drawing and gesture testing area for tracking cursor smoothness and clicks."""

    def __init__(self, graphic: MouseGraphicWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.graphic = graphic
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumSize(450, 240)
        self.setMouseTracking(True)
        self._apply_canvas_style()

        self.paths: list[list[QPoint]] = []
        self.current_path: list[QPoint] = []

        self.left_clicks = 0
        self.right_clicks = 0
        self.middle_clicks = 0
        self.double_clicks = 0
        self.scroll_up_count = 0
        self.scroll_down_count = 0

        self._wheel_reset_timer = QTimer(self)
        self._wheel_reset_timer.setSingleShot(True)
        self._wheel_reset_timer.setInterval(250)
        self._wheel_reset_timer.timeout.connect(self._reset_middle_pulse)

    def _apply_canvas_style(self) -> None:
        c = ThemeManager.get_colors()
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {c["canvas_bg"]};
                border: 2px dashed {c["border_strong"]};
                border-radius: 10px;
            }}
        """)

    def _reset_middle_pulse(self) -> None:
        self.graphic.middle_pressed = False
        self.graphic.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.left_clicks += 1
            self.graphic.left_pressed = True
            self.current_path = [event.position().toPoint() if hasattr(event, "position") else event.pos()]
            self.paths.append(self.current_path)
        elif event.button() == Qt.MouseButton.RightButton:
            self.right_clicks += 1
            self.graphic.right_pressed = True
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.middle_clicks += 1
            self.graphic.middle_pressed = True

        self.graphic.update()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.graphic.left_pressed = False
        elif event.button() == Qt.MouseButton.RightButton:
            self.graphic.right_pressed = False
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.graphic.middle_pressed = False

        self.graphic.update()
        self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.double_clicks += 1
        self.update()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            if self.current_path:
                self.current_path.append(event.position().toPoint() if hasattr(event, "position") else event.pos())
                self.update()
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta > 0:
            self.scroll_up_count += 1
        elif delta < 0:
            self.scroll_down_count += 1
        self.graphic.middle_pressed = True
        self.graphic.update()
        self._wheel_reset_timer.start()
        self.update()
        event.accept()

    def clear_canvas(self) -> None:
        self.paths.clear()
        self.current_path.clear()
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pen = QPen(QColor(c["accent_primary"]), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)

        for path in self.paths:
            for i in range(len(path) - 1):
                painter.drawLine(path[i], path[i + 1])

        if not self.paths:
            painter.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
            painter.setPen(QColor(c["text_muted"]))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Click and drag here to verify cursor smoothness & gestures\nRight click, Middle click, and Scroll to verify buttons",
            )

        painter.end()


class MouseTestWidget(QWidget):
    """Complete Mouse and Touchpad test tab."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(16, 16, 16, 16)

        header_row = QHBoxLayout()
        lbl_title = QLabel("Mouse & Touchpad Diagnostic")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        header_row.addWidget(lbl_title)
        header_row.addStretch()
        layout.addLayout(header_row)

        desc = QLabel(
            "Test Left, Right, and Middle clicks, double-click responsiveness, scroll wheel, "
            "and drag the cursor across the canvas to verify touchpad tracking linearity."
        )
        desc.setObjectName("textSecondary")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        work_area = QHBoxLayout()
        self.graphic = MouseGraphicWidget(self)
        work_area.addWidget(self.graphic, alignment=Qt.AlignmentFlag.AlignTop)

        self.canvas = MouseCanvas(self.graphic, self)
        work_area.addWidget(self.canvas, 1)
        layout.addLayout(work_area)

        stats_frame = QFrame()
        stats_frame.setObjectName("vitalBadge")
        stats_layout = QHBoxLayout(stats_frame)
        stats_layout.setContentsMargins(14, 10, 14, 10)
        stats_layout.setSpacing(20)

        self.lbl_l_clicks = QLabel("Left: 0")
        self.lbl_r_clicks = QLabel("Right: 0")
        self.lbl_m_clicks = QLabel("Middle: 0")
        self.lbl_dbl_clicks = QLabel("Double: 0")
        self.lbl_scroll = QLabel("Scroll: 0")

        for lbl in (self.lbl_l_clicks, self.lbl_r_clicks, self.lbl_m_clicks, self.lbl_dbl_clicks, self.lbl_scroll):
            stats_layout.addWidget(lbl)
        stats_layout.addStretch()

        self.btn_clear = QPushButton("Clear Canvas")
        self.btn_clear.setObjectName("secondaryButton")
        self.btn_clear.clicked.connect(self.canvas.clear_canvas)
        stats_layout.addWidget(self.btn_clear)
        layout.addWidget(stats_frame)

        self.canvas.mousePressEvent = self._wrap_event(self.canvas.mousePressEvent)
        self.canvas.mouseDoubleClickEvent = self._wrap_event(self.canvas.mouseDoubleClickEvent)
        self.canvas.wheelEvent = self._wrap_event(self.canvas.wheelEvent)

    def _wrap_event(self, orig_func):
        def wrapper(event):
            orig_func(event)
            self._update_stats()
        return wrapper

    def _update_stats(self) -> None:
        accent = ThemeManager.get_colors()["accent_primary"]
        self.lbl_l_clicks.setText(f"Left: <b style='color:{accent};'>{self.canvas.left_clicks}</b>")
        self.lbl_r_clicks.setText(f"Right: <b style='color:{accent};'>{self.canvas.right_clicks}</b>")
        self.lbl_m_clicks.setText(f"Middle: <b style='color:{accent};'>{self.canvas.middle_clicks}</b>")
        self.lbl_dbl_clicks.setText(f"Double: <b style='color:{accent};'>{self.canvas.double_clicks}</b>")
        total_scroll = self.canvas.scroll_up_count + self.canvas.scroll_down_count
        self.lbl_scroll.setText(f"Scroll: <b style='color:{accent};'>{total_scroll}</b>")

    def get_test_summary(self) -> dict[str, Any]:
        has_left = self.canvas.left_clicks > 0
        has_right = self.canvas.right_clicks > 0
        return {
            "left_clicks": self.canvas.left_clicks,
            "right_clicks": self.canvas.right_clicks,
            "middle_clicks": self.canvas.middle_clicks,
            "scroll_events": self.canvas.scroll_up_count + self.canvas.scroll_down_count,
            "passed": has_left and has_right,
        }
