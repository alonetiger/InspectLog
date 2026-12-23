"""Clean, theme-aware, zero-blue QPainter chart widgets (semantic status colors, no rainbow bars)."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hardwareverify.core.models import Confidence, ModuleResult, Status
from hardwareverify.ui.theme import ThemeManager

# Unified, restrained non-rainbow, zero-blue accents (semantic emerald base)
CATEGORY_ACCENTS: dict[str, tuple[str, str]] = {
    "system_identity": ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "battery":         ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "storage":         ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "ram":             ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "cpu":             ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "gpu":             ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "display":         ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "thermals":        ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "security":        ("#10B981", "rgba(16, 185, 129, 0.12)"),
    "input_io":        ("#10B981", "rgba(16, 185, 129, 0.12)"),
}


def get_module_accent(module_name: str) -> tuple[str, str]:
    """Return (hex_accent, soft_bg_rgba) for any module name (handles storage_0, gpu_1, etc.)."""
    if module_name in CATEGORY_ACCENTS:
        return CATEGORY_ACCENTS[module_name]
    for prefix in ("storage", "gpu", "display"):
        if module_name.startswith(prefix):
            return CATEGORY_ACCENTS[prefix]
    return ("#10B981", "rgba(16, 185, 129, 0.14)")


def _score_color(score: int, status: Status, colors: dict[str, str]) -> QColor:
    if status == Status.NOT_TESTED:
        return QColor(colors["text_muted"])
    if score >= 80:
        return QColor("#10B981")
    if score >= 50:
        return QColor("#F59E0B")
    return QColor("#EF4444")


def _extract_number(val) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"([\d,]+(?:\.\d+)?)", str(val))
    if m:
        try:
            return float(m.group(1).replace(",", ""))
        except ValueError:
            return None
    return None


class ModuleScoresBarChart(QWidget):
    """Horizontal bar chart comparing health scores using solid semantic status colors."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: list[tuple[str, int, Status, str]] = []
        self.setMinimumHeight(210)

    def set_results(self, results: list[ModuleResult]) -> None:
        self._items = []
        for r in results:
            label = r.display_name
            if len(label) > 20:
                label = label[:18] + "…"
            accent, _bg = get_module_accent(r.module_name)
            self._items.append((label, r.health_score, r.status, accent))
        row_h = 26
        self.setMinimumHeight(max(190, 28 + len(self._items) * row_h))
        self.update()

    def paintEvent(self, event) -> None:
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if not self._items:
            painter.setPen(QColor(c["text_muted"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No scan data yet")
            painter.end()
            return

        w = self.width()
        left_pad = 152
        right_pad = 54
        top_pad = 8
        row_h = max(22, (self.height() - top_pad * 2) / max(1, len(self._items)))
        bar_h = min(14, max(9, row_h - 9))
        track_w = max(60, w - left_pad - right_pad)

        # Vertical reference gridlines (0, 25, 50, 75, 100%)
        grid_pen = QPen(QColor(c["border_subtle"]), 1, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for pct in (0, 25, 50, 75, 100):
            gx = left_pad + (track_w * pct / 100.0)
            painter.drawLine(int(gx), top_pad, int(gx), int(top_pad + row_h * len(self._items)))

        for i, (label, score, status, _accent_hex) in enumerate(self._items):
            y_center = top_pad + i * row_h + row_h / 2
            bar_y = y_center - bar_h / 2
            bar_col = _score_color(score, status, c)

            # Label + semantic status dot
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bar_col)
            painter.drawEllipse(QRectF(4, y_center - 3.5, 7, 7))

            painter.setPen(QColor(c["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            painter.drawText(
                QRectF(17, y_center - 10, left_pad - 24, 20),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                label,
            )

            # Track
            track_rect = QRectF(left_pad, bar_y, track_w, bar_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(c["gauge_bg"]))
            painter.drawRoundedRect(track_rect, bar_h / 2, bar_h / 2)

            # Solid semantic status bar (no rainbow gradient)
            if status != Status.NOT_TESTED and score > 0:
                fill_w = max(bar_h, track_w * (max(0, min(100, score)) / 100.0))
                fill_rect = QRectF(left_pad, bar_y, fill_w, bar_h)
                painter.setBrush(bar_col)
                painter.drawRoundedRect(fill_rect, bar_h / 2, bar_h / 2)

            # Value label
            painter.setPen(QColor(c["text_primary"] if status != Status.NOT_TESTED else c["text_muted"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            val_txt = "N/A" if status == Status.NOT_TESTED else f"{score}"
            painter.drawText(
                QRectF(left_pad + track_w + 8, y_center - 10, right_pad - 10, 20),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                val_txt,
            )

        painter.end()


class StatusDonutChart(QWidget):
    """Multi-segment donut chart breaking down Pass / Warning / Fail / Not Tested modules."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._counts = {"pass": 0, "warning": 0, "fail": 0, "na": 0}
        self.setMinimumSize(230, 175)

    def set_results(self, results: list[ModuleResult]) -> None:
        counts = {"pass": 0, "warning": 0, "fail": 0, "na": 0}
        for r in results:
            if r.status == Status.PASS:
                counts["pass"] += 1
            elif r.status == Status.WARNING:
                counts["warning"] += 1
            elif r.status == Status.FAIL:
                counts["fail"] += 1
            else:
                counts["na"] += 1
        self._counts = counts
        self.update()

    def paintEvent(self, event) -> None:
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        total = sum(self._counts.values())
        w = self.width()
        h = self.height()
        ring_size = min(h - 18, int(w * 0.48), 140)
        stroke = 18
        rect = QRectF(12, (h - ring_size) / 2, ring_size, ring_size)

        segments = [
            ("Passed", self._counts["pass"], "#10B981"),
            ("Warning", self._counts["warning"], "#F59E0B"),
            ("Failed", self._counts["fail"], "#EF4444"),
            ("Not Tested", self._counts["na"], c["text_muted"]),
        ]

        # Background ring
        bg_pen = QPen(QColor(c["gauge_bg"]), stroke)
        bg_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(bg_pen)
        painter.drawEllipse(rect)

        if total > 0:
            angle = 90 * 16
            for _label, cnt, hex_col in segments:
                if cnt <= 0:
                    continue
                span = int(-360 * 16 * (cnt / total))
                pen = QPen(QColor(hex_col), stroke)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(rect, angle, span)
                angle += span

        # Center total text
        painter.setPen(QColor(c["text_primary"]))
        painter.setFont(QFont("Segoe UI", 17, QFont.Weight.Bold))
        painter.drawText(
            QRectF(rect.x(), rect.y() + ring_size * 0.28, ring_size, 28),
            Qt.AlignmentFlag.AlignCenter,
            str(total),
        )
        painter.setPen(QColor(c["text_muted"]))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        painter.drawText(
            QRectF(rect.x(), rect.y() + ring_size * 0.56, ring_size, 18),
            Qt.AlignmentFlag.AlignCenter,
            "MODULES",
        )

        # Legend on right
        leg_x = rect.right() + 24
        leg_y = (h - len(segments) * 26) / 2
        for i, (label, cnt, hex_col) in enumerate(segments):
            ry = leg_y + i * 26
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(hex_col))
            painter.drawRoundedRect(QRectF(leg_x, ry + 5, 10, 10), 3, 3)

            painter.setPen(QColor(c["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
            pct = int(round((cnt / total) * 100)) if total > 0 else 0
            painter.drawText(
                QRectF(leg_x + 17, ry, w - leg_x - 20, 20),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"{label}: {cnt} ({pct}%)",
            )

        painter.end()


class ConfidenceBreakdownChart(QWidget):
    """Stacked segmented bar showing reading provenance confidence across all modules."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._high = 0
        self._medium = 0
        self._low = 0
        self.setMinimumHeight(88)

    def set_results(self, results: list[ModuleResult]) -> None:
        hi = med = lo = 0
        for r in results:
            for vv in r.readings.values():
                if not vv.is_available:
                    lo += 1
                elif vv.confidence == Confidence.HIGH:
                    hi += 1
                elif vv.confidence == Confidence.MEDIUM:
                    med += 1
                else:
                    lo += 1
        self._high, self._medium, self._low = hi, med, lo
        self.update()

    def paintEvent(self, event) -> None:
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        total = self._high + self._medium + self._low
        w = self.width()
        bar_y = 14
        bar_h = 22
        bar_w = max(80, w - 8)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(c["gauge_bg"]))
        painter.drawRoundedRect(QRectF(4, bar_y, bar_w, bar_h), 6, 6)

        if total > 0:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(4, bar_y, bar_w, bar_h), 6, 6)
            painter.setClipPath(clip)

            x = 4.0
            for cnt, hex_col in (
                (self._high, "#10B981"),
                (self._medium, "#F59E0B"),
                (self._low, "#EF4444"),
            ):
                if cnt <= 0:
                    continue
                sw = bar_w * (cnt / total)
                painter.fillRect(QRectF(x, bar_y, sw + 0.5, bar_h), QColor(hex_col))
                x += sw
            painter.setClipping(False)

        # Inline Legend row
        items = [
            ("High (Multi-Source)", self._high, "#10B981"),
            ("Medium (Single Source)", self._medium, "#F59E0B"),
            ("Low / Unavailable", self._low, "#EF4444"),
        ]
        ly = 48
        col_w = max(110, (w - 8) / 3)
        for idx, (lbl, cnt, hex_col) in enumerate(items):
            lx = 4 + idx * col_w
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(hex_col))
            painter.drawEllipse(QRectF(lx, ly + 4, 8, 8))
            pct = int(round((cnt / total) * 100)) if total > 0 else 0
            painter.setPen(QColor(c["text_primary"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            painter.drawText(
                QRectF(lx + 13, ly, col_w - 16, 16),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"{cnt} ({pct}%)",
            )
            painter.setPen(QColor(c["text_muted"]))
            painter.setFont(QFont("Segoe UI", 7))
            painter.drawText(
                QRectF(lx + 13, ly + 15, col_w - 16, 15),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                lbl,
            )

        painter.end()


class BatteryCapacityChart(QWidget):
    """Dual comparison bar showing Design Capacity vs Full-Charge Capacity & Wear %."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._applicable = False
        self._design = 0.0
        self._full = 0.0
        self._wear = 0.0
        self.setMinimumHeight(88)

    def set_results(self, results: list[ModuleResult]) -> None:
        bat = next((r for r in results if r.module_name == "battery"), None)
        if not bat or not bat.is_applicable:
            self._applicable = False
            self.update()
            return
        d_vv = bat.readings.get("design_capacity")
        f_vv = bat.readings.get("full_charge_capacity")
        w_vv = bat.readings.get("wear_percentage")
        d = _extract_number(d_vv.value) if d_vv and d_vv.is_available else None
        f = _extract_number(f_vv.value) if f_vv and f_vv.is_available else None
        w = _extract_number(w_vv.value) if w_vv and w_vv.is_available else None
        if d and d > 0 and f is not None:
            self._applicable = True
            self._design = d
            self._full = max(0.0, f)
            self._wear = max(0.0, min(100.0, w if w is not None else (1.0 - f / d) * 100.0))
        else:
            self._applicable = False
        self.update()

    def paintEvent(self, event) -> None:
        c = ThemeManager.get_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if not self._applicable:
            painter.setPen(QColor(c["text_muted"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "AC-only desktop or battery capacity unavailable")
            painter.end()
            return

        w = self.width()
        left_pad = 92
        right_pad = 80
        bar_w = max(80, w - left_pad - right_pad)
        max_val = max(self._design, self._full, 1.0)

        rows = [
            ("Design Cap.", self._design, c["text_secondary"], f"{int(self._design):,} mWh"),
            ("Current Full", self._full, "#EF4444" if self._wear >= 40 else ("#F59E0B" if self._wear > 20 else "#10B981"), f"{int(self._full):,} mWh"),
            ("Capacity Lost", max(0.0, self._design - self._full), "#EF4444" if self._wear >= 25 else "#F59E0B", f"{self._wear:.1f}% wear"),
        ]

        for i, (label, val, hex_col, val_txt) in enumerate(rows):
            y = 10 + i * 26
            painter.setPen(QColor(c["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            painter.drawText(QRectF(4, y, left_pad - 10, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(c["gauge_bg"]))
            painter.drawRoundedRect(QRectF(left_pad, y + 3, bar_w, 12), 6, 6)

            if val > 0:
                fw = max(10.0, bar_w * (val / max_val))
                painter.setBrush(QColor(hex_col))
                painter.drawRoundedRect(QRectF(left_pad, y + 3, fw, 12), 6, 6)

            painter.setPen(QColor(hex_col if i == 2 else c["text_primary"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            painter.drawText(
                QRectF(left_pad + bar_w + 8, y, right_pad - 10, 18),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                val_txt,
            )

        painter.end()


class AnalyticsChartPanel(QWidget):
    """Dashboard row bundling all 4 semantic report graphs with clean neutral card framing."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._chart_cards: list[QFrame] = []
        self._setup_ui()

    def _wrap_chart(self, title: str, subtitle: str, chart_widget: QWidget) -> QFrame:
        c = ThemeManager.get_colors()
        card = QFrame()
        card.setObjectName("cardFrame")
        card.setStyleSheet(
            f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; border-radius: 14px; }}"
        )
        self._chart_cards.append(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("font-size: 13px; font-weight: 700;")
        hdr.addWidget(t_lbl)
        hdr.addStretch()
        s_lbl = QLabel(subtitle)
        s_lbl.setObjectName("textMuted")
        s_lbl.setStyleSheet("font-size: 10px;")
        hdr.addWidget(s_lbl)
        layout.addLayout(hdr)
        layout.addWidget(chart_widget, 1)
        return card

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Row 1: Component Health Bars (wider) + Status Donut
        row1 = QHBoxLayout()
        row1.setSpacing(14)

        self.bar_chart = ModuleScoresBarChart()
        self.donut_chart = StatusDonutChart()
        row1.addWidget(self._wrap_chart("Component Health Scores", "0–100 scale", self.bar_chart), 3)
        row1.addWidget(self._wrap_chart("Status Breakdown", "By module", self.donut_chart), 2)
        root.addLayout(row1)

        # Row 2: Reading Confidence + Battery Capacity vs Wear
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        self.conf_chart = ConfidenceBreakdownChart()
        self.bat_chart = BatteryCapacityChart()
        row2.addWidget(self._wrap_chart("Data Provenance Confidence", "Verified sources", self.conf_chart), 1)
        row2.addWidget(self._wrap_chart("Battery Capacity vs. Wear", "Design vs. current", self.bat_chart), 1)
        root.addLayout(row2)

    def set_results(self, results: list[ModuleResult]) -> None:
        self.bar_chart.set_results(results)
        self.donut_chart.set_results(results)
        self.conf_chart.set_results(results)
        self.bat_chart.set_results(results)

    def refresh_theme(self) -> None:
        c = ThemeManager.get_colors()
        for card in self._chart_cards:
            card.setStyleSheet(
                f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; border-radius: 14px; }}"
            )
        self.bar_chart.update()
        self.donut_chart.update()
        self.conf_chart.update()
        self.bat_chart.update()
