"""Clean detailed ModuleCard with solid semantic status bar and provenance footer (no rainbow stripes)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.core.models import Confidence, ModuleResult, Status
from hardwareverify.ui.theme import ThemeManager
from hardwareverify.ui.widgets.confidence_badge import ConfidenceBadge
from hardwareverify.ui.widgets.health_gauge import HealthGauge
from hardwareverify.ui.widgets.tooltip_label import TooltipLabel, ValueDisplayWidget


def _status_hex(score: int, status: Status, colors: dict[str, str]) -> str:
    if status == Status.NOT_TESTED:
        return colors["text_muted"]
    if status == Status.FAIL or score < 50:
        return colors["accent_danger"]
    if status == Status.WARNING or score < 80:
        return colors["accent_warning"]
    return colors["accent_success"]


class ModuleCard(QFrame):
    """Detailed hardware report card with uniform border, solid status bar, and provenance summary."""

    def __init__(self, result: ModuleResult, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("cardFrame")
        self._result = result
        self._badges: list[ConfidenceBadge] = []
        self._err_labels: list[QLabel] = []
        self._warn_labels: list[QLabel] = []

        self._apply_card_accent()
        self._setup_ui()

    def _apply_card_accent(self) -> None:
        c = ThemeManager.get_colors()
        self.setStyleSheet(
            f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; "
            f"border-radius: 14px; }}"
            f"QFrame#cardFrame:hover {{ border: 1px solid {c['border_strong']}; }}"
        )

    def _setup_ui(self) -> None:
        colors = ThemeManager.get_colors()
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(10)

        # Header: Accent pill + Title + Duration + Gauge
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)

        tag_row = QHBoxLayout()
        tag_row.setSpacing(8)
        mod_tag = QLabel(self._result.module_name.replace("_", " ").upper())
        mod_tag.setStyleSheet(
            f"color: {colors['text_secondary']}; background-color: {colors['bg_elevated']}; "
            f"border: 1px solid {colors['border_subtle']}; "
            f"padding: 2px 7px; border-radius: 6px; font-size: 9px; font-weight: 800; letter-spacing: 0.7px;"
        )
        self._mod_tag = mod_tag
        tag_row.addWidget(mod_tag)

        dur_txt = f"{round(self._result.test_duration, 2)}s" if self._result.test_duration > 0 else "snapshot"
        dur_lbl = QLabel(dur_txt)
        dur_lbl.setObjectName("textMuted")
        dur_lbl.setStyleSheet("font-size: 11px;")
        tag_row.addWidget(dur_lbl)
        tag_row.addStretch()
        title_col.addLayout(tag_row)

        title_label = QLabel(self._result.display_name)
        title_label.setStyleSheet("font-size: 15px; font-weight: 800;")
        title_label.setWordWrap(True)
        title_col.addWidget(title_label)
        header_layout.addLayout(title_col, 1)

        self.gauge = HealthGauge(
            score=self._result.health_score,
            status=self._result.status,
            size=68,
        )
        header_layout.addWidget(self.gauge)
        main_layout.addLayout(header_layout)

        # Inline solid semantic health bar (no rainbow gradient)
        score_bar = QProgressBar()
        score_bar.setRange(0, 100)
        score_bar.setValue(0 if self._result.status == Status.NOT_TESTED else self._result.health_score)
        score_bar.setTextVisible(False)
        score_bar.setFixedHeight(6)
        bar_col = _status_hex(self._result.health_score, self._result.status, colors)
        score_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {colors['gauge_bg']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background-color: {bar_col}; border-radius: 3px; }}"
        )
        self._score_bar = score_bar
        main_layout.addWidget(score_bar)

        # Warning / Error Box
        if self._result.warnings or self._result.errors:
            alert_box = QFrame()
            alert_box.setObjectName("dangerCard" if self._result.errors else "highlightCard")
            alert_layout = QVBoxLayout(alert_box)
            alert_layout.setContentsMargins(12, 8, 12, 8)
            alert_layout.setSpacing(4)

            for err in self._result.errors:
                lbl = QLabel(f"× {err}")
                lbl.setStyleSheet(f"color: {colors['accent_danger_text']}; font-weight: 600; font-size: 12px;")
                lbl.setWordWrap(True)
                self._err_labels.append(lbl)
                alert_layout.addWidget(lbl)

            for warn in self._result.warnings:
                lbl = QLabel(f"! {warn}")
                lbl.setStyleSheet(f"color: {colors['accent_warning_text']}; font-weight: 500; font-size: 12px;")
                lbl.setWordWrap(True)
                self._warn_labels.append(lbl)
                alert_layout.addWidget(lbl)

            main_layout.addWidget(alert_box)

        # Readings Grid
        if self._result.readings:
            grid_widget = QWidget()
            grid = QGridLayout(grid_widget)
            grid.setContentsMargins(0, 2, 0, 2)
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(7)
            grid.setColumnStretch(1, 1)

            for row, (key, verified) in enumerate(self._result.readings.items()):
                friendly_name = key.replace("_", " ").title()
                metric_lbl = TooltipLabel(key_name=key, display_title=friendly_name)
                grid.addWidget(metric_lbl, row, 0, Qt.AlignmentFlag.AlignTop)

                val_widget = ValueDisplayWidget(verified)
                grid.addWidget(val_widget, row, 1, Qt.AlignmentFlag.AlignTop)

                badge = ConfidenceBadge(verified.confidence)
                self._badges.append(badge)
                grid.addWidget(badge, row, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

            main_layout.addWidget(grid_widget)
        else:
            empty_msg = QLabel("Not tested or no readings returned.")
            empty_msg.setObjectName("textMuted")
            main_layout.addWidget(empty_msg)

        main_layout.addStretch()

        # Detailed Source Provenance Footer
        source_names: list[str] = []
        hi_c = med_c = lo_c = 0
        for vv in self._result.readings.values():
            if not vv.is_available:
                lo_c += 1
            elif vv.confidence == Confidence.HIGH:
                hi_c += 1
            elif vv.confidence == Confidence.MEDIUM:
                med_c += 1
            else:
                lo_c += 1
            for s in vv.sources:
                short = s.name.split(":")[0].strip()
                if short and short not in source_names:
                    source_names.append(short)

        prov_frame = QFrame()
        prov_frame.setStyleSheet(
            f"QFrame {{ border-top: 1px solid {colors['border_subtle']}; padding-top: 6px; background: transparent; }}"
        )
        self._prov_frame = prov_frame
        prov_row = QHBoxLayout(prov_frame)
        prov_row.setContentsMargins(0, 6, 0, 0)
        prov_row.setSpacing(8)

        src_txt = ", ".join(source_names[:4]) if source_names else "None"
        if len(source_names) > 4:
            src_txt += f" +{len(source_names) - 4}"
        src_lbl = QLabel(f"Sources: {src_txt}")
        src_lbl.setObjectName("textMuted")
        src_lbl.setStyleSheet("font-size: 10px;")
        src_lbl.setToolTip("Consulted sources:\n" + "\n".join(f"• {n}" for n in source_names))
        prov_row.addWidget(src_lbl, 1)

        conf_lbl = QLabel(
            f"<span style='color:#10B981;font-weight:700;'>{hi_c}H</span> · "
            f"<span style='color:#F59E0B;font-weight:700;'>{med_c}M</span> · "
            f"<span style='color:#F43F5E;font-weight:700;'>{lo_c}L</span>"
        )
        conf_lbl.setStyleSheet("font-size: 10px;")
        conf_lbl.setToolTip(f"Readings confidence: {hi_c} High, {med_c} Medium, {lo_c} Low/Unavailable")
        prov_row.addWidget(conf_lbl)
        main_layout.addWidget(prov_frame)

    def matches_query(self, query: str) -> bool:
        q = query.strip().lower()
        if not q:
            return True
        if q in self._result.display_name.lower() or q in self._result.module_name.lower():
            return True
        for k, v in self._result.readings.items():
            if q in k.lower() or q in k.replace("_", " ").lower():
                return True
            if v.value is not None and q in str(v.value).lower():
                return True
            for s in v.sources:
                if q in s.name.lower():
                    return True
        for w in self._result.warnings:
            if q in w.lower():
                return True
        for e in self._result.errors:
            if q in e.lower():
                return True
        return False

    def refresh_theme(self) -> None:
        colors = ThemeManager.get_colors()
        self._apply_card_accent()
        self._mod_tag.setStyleSheet(
            f"color: {colors['text_secondary']}; background-color: {colors['bg_elevated']}; "
            f"border: 1px solid {colors['border_subtle']}; "
            f"padding: 2px 7px; border-radius: 6px; font-size: 9px; font-weight: 800; letter-spacing: 0.7px;"
        )
        bar_col = _status_hex(self._result.health_score, self._result.status, colors)
        self._score_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {colors['gauge_bg']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background-color: {bar_col}; border-radius: 3px; }}"
        )
        self._prov_frame.setStyleSheet(
            f"QFrame {{ border-top: 1px solid {colors['border_subtle']}; padding-top: 6px; background: transparent; }}"
        )
        self.gauge.update()
        for b in self._badges:
            b.refresh_theme()
        for lbl in self._err_labels:
            lbl.setStyleSheet(f"color: {colors['accent_danger_text']}; font-weight: 600; font-size: 12px;")
        for lbl in self._warn_labels:
            lbl.setStyleSheet(f"color: {colors['accent_warning_text']}; font-weight: 500; font-size: 12px;")
