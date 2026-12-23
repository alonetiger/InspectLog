"""Detailed In-App Hardware Inspection Report dashboard with semantic QPainter graphs and strict grading."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.core.models import ModuleResult, Status
from hardwareverify.infra.config import SellerClaims
from hardwareverify.report.claims_matcher import ClaimsMatcher
from hardwareverify.report.scoring import ScoringEngine, ScoringSummary
from hardwareverify.ui.theme import ThemeManager
from hardwareverify.ui.widgets.health_gauge import HealthGauge
from hardwareverify.ui.widgets.module_card import ModuleCard
from hardwareverify.ui.widgets.report_charts import AnalyticsChartPanel


class ResultsPage(QWidget):
    """Colorful detailed post-scan in-app hardware report with visual analytics graphs."""

    check_pc_again_requested = Signal()
    new_scan_requested = Signal()
    export_pdf_requested = Signal()
    export_json_requested = Signal()
    guided_diagnostics_requested = Signal()
    claims_edit_requested = Signal()
    live_monitor_requested = Signal()
    history_requested = Signal()
    theme_toggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._results: list[ModuleResult] = []
        self._claims: SellerClaims | None = None
        self._summary: ScoringSummary | None = None
        self._scoring_engine = ScoringEngine()
        self._claims_matcher = ClaimsMatcher()
        self._module_cards: list[tuple[str, Status, ModuleCard]] = []
        self._active_category = "all"
        self._active_status = "all"
        self._search_query = ""
        self._timestamp_label = ""

        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.setInterval(1800)
        self._copy_reset_timer.timeout.connect(self._reset_copy_btn_label)

        self._setup_ui()

    def set_scoring_engine(self, engine: ScoringEngine) -> None:
        self._scoring_engine = engine
        if self._results:
            self.display_results(self._results, claims=self._claims, source_label=self._timestamp_label)

    def _setup_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(28, 18, 28, 16)
        root_layout.setSpacing(12)

        # 1. Clean Top Header Bar
        top_header = QHBoxLayout()
        top_header.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        page_title = QLabel("Inspection Report")
        page_title.setObjectName("pageTitle")
        title_col.addWidget(page_title)

        self.report_meta_lbl = QLabel("Detailed hardware analytics verified in software")
        self.report_meta_lbl.setObjectName("textMuted")
        title_col.addWidget(self.report_meta_lbl)
        top_header.addLayout(title_col, 1)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        self.recheck_btn = QPushButton("Check Again")
        self.recheck_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.recheck_btn.clicked.connect(self._on_check_again)
        actions_row.addWidget(self.recheck_btn)

        self.home_btn = QPushButton("Home")
        self.home_btn.setObjectName("secondaryButton")
        self.home_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.home_btn.clicked.connect(self.new_scan_requested.emit)
        actions_row.addWidget(self.home_btn)

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setObjectName("secondaryButton")
        self.copy_btn.setToolTip("Copy detailed text summary to clipboard")
        self.copy_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.copy_btn.clicked.connect(self._copy_summary_to_clipboard)
        actions_row.addWidget(self.copy_btn)

        self.guided_btn = QPushButton("Tests")
        self.guided_btn.setVisible(False)
        self.guided_btn.clicked.connect(self.guided_diagnostics_requested.emit)
        self.claims_btn = QPushButton("Claims")
        self.claims_btn.setVisible(False)
        self.claims_btn.clicked.connect(self.claims_edit_requested.emit)

        self.more_btn = QPushButton("More ▾")
        self.more_btn.setObjectName("subtleButton")
        self.more_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.export_menu = QMenu(self)
        self.export_menu.addAction("Seller Claims...", self.claims_edit_requested.emit)
        self.export_menu.addAction("Hardware Tests...", self.guided_diagnostics_requested.emit)
        self.export_menu.addSeparator()
        self.export_menu.addAction("Live Monitor", self.live_monitor_requested.emit)
        self.export_menu.addAction("Scan History", self.history_requested.emit)
        self.export_menu.addAction("Switch Theme", self.theme_toggled.emit)
        self.export_menu.addSeparator()
        self.export_menu.addAction("Export PDF...", self.export_pdf_requested.emit)
        self.export_menu.addAction("Export JSON...", self.export_json_requested.emit)
        self.more_btn.setMenu(self.export_menu)
        actions_row.addWidget(self.more_btn)
        top_header.addLayout(actions_row)
        root_layout.addLayout(top_header)

        # 2. Scrollable Body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root_layout.addWidget(scroll, 1)

        self.content_widget = QWidget()
        self.content_widget.setObjectName("scrollContent")
        scroll.setWidget(self.content_widget)

        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(2, 2, 14, 18)
        self.content_layout.setSpacing(16)

        # 3. Executive Summary Card (Colorful top accent + Gauge + 4 Colored Vital Tiles)
        self.summary_card = QFrame()
        self.summary_card.setObjectName("heroCard")
        summary_layout = QVBoxLayout(self.summary_card)
        summary_layout.setContentsMargins(22, 18, 22, 18)
        summary_layout.setSpacing(14)

        top_summary_row = QHBoxLayout()
        top_summary_row.setSpacing(20)

        self.overall_gauge = HealthGauge(score=100, status=Status.PASS, size=118)
        top_summary_row.addWidget(self.overall_gauge)

        verdict_col = QVBoxLayout()
        verdict_col.setSpacing(6)

        self.verdict_title = QLabel("Hardware Verification Summary")
        self.verdict_title.setStyleSheet("font-size: 20px; font-weight: 800;")
        self.verdict_title.setWordWrap(True)
        verdict_col.addWidget(self.verdict_title)

        self.verdict_subtitle = QLabel("All scanned components evaluated.")
        self.verdict_subtitle.setObjectName("textSecondary")
        self.verdict_subtitle.setWordWrap(True)
        verdict_col.addWidget(self.verdict_subtitle)

        banner_frame = QFrame()
        banner_frame.setObjectName("identityBanner")
        banner_layout = QHBoxLayout(banner_frame)
        banner_layout.setContentsMargins(12, 6, 12, 6)
        self.device_identity_banner = QLabel("System: Scanning...")
        self.device_identity_banner.setObjectName("accentText")
        self.device_identity_banner.setStyleSheet("font-size: 12px; font-weight: 700;")
        self.device_identity_banner.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        banner_layout.addWidget(self.device_identity_banner)
        banner_layout.addStretch()
        verdict_col.addWidget(banner_frame)
        top_summary_row.addLayout(verdict_col, 1)
        summary_layout.addLayout(top_summary_row)

        # 4 Clean Vital Tiles (no rainbow side bars)
        self.vitals_layout = QHBoxLayout()
        self.vitals_layout.setSpacing(10)

        self.vital_authenticity = self._create_vital_badge("Authenticity", "Evaluating...")
        self.vital_battery = self._create_vital_badge("Battery", "Evaluating...")
        self.vital_storage = self._create_vital_badge("Storage", "Evaluating...")
        self.vital_cpu = self._create_vital_badge("Processor", "Evaluating...")

        self.vitals_layout.addWidget(self.vital_authenticity)
        self.vitals_layout.addWidget(self.vital_battery)
        self.vitals_layout.addWidget(self.vital_storage)
        self.vitals_layout.addWidget(self.vital_cpu)
        summary_layout.addLayout(self.vitals_layout)
        self.content_layout.addWidget(self.summary_card)

        # 4. Visual Analytics Graphs Dashboard
        sec_graphs = QLabel("VISUAL ANALYTICS & GRAPHS")
        sec_graphs.setObjectName("textMuted")
        sec_graphs.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 1.2px; padding-top: 2px;")
        self.content_layout.addWidget(sec_graphs)

        self.charts_panel = AnalyticsChartPanel()
        self.content_layout.addWidget(self.charts_panel)

        # 4b. Strict Technical Evaluation & Deduction Ledger
        self.tech_ledger_container = QVBoxLayout()
        self.tech_ledger_container.setSpacing(8)
        self.content_layout.addLayout(self.tech_ledger_container)

        # 5. Red Flags & Actionable Buyer Advice
        self.red_flags_container = QVBoxLayout()
        self.red_flags_container.setSpacing(8)
        self.content_layout.addLayout(self.red_flags_container)

        # 6. Seller Claims Comparison Table
        self.claims_container = QVBoxLayout()
        self.claims_container.setSpacing(8)
        self.content_layout.addLayout(self.claims_container)

        # 7. Detailed Component Breakdown Header + Filters
        sec_details = QLabel("DETAILED COMPONENT REPORT")
        sec_details.setObjectName("textMuted")
        sec_details.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 1.2px; padding-top: 4px;")
        self.content_layout.addWidget(sec_details)

        toolbar_layout = QVBoxLayout()
        toolbar_layout.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search models, serials, metrics, sources, warnings...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search_changed)
        search_row.addWidget(self.search_input, 1)

        self.status_group = QButtonGroup(self)
        self.status_group.setExclusive(True)
        for idx, (sid, stitle) in enumerate([
            ("all", "All"),
            ("pass", "Pass"),
            ("warning", "Warn"),
            ("fail", "Fail"),
        ]):
            btn = QPushButton(stitle)
            btn.setObjectName("statusPill")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.clicked.connect(lambda _c=False, s=sid: self._filter_status(s))
            self.status_group.addButton(btn, idx)
            search_row.addWidget(btn)
        toolbar_layout.addLayout(search_row)

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(7)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        for idx, (cat_id, cat_title) in enumerate([
            ("all", "All"),
            ("processor_memory", "CPU & RAM"),
            ("storage", "Storage"),
            ("battery", "Battery"),
            ("graphics_display", "Display & GPU"),
            ("system_security", "Security"),
            ("thermals_io", "I/O & Thermals"),
        ]):
            btn = QPushButton(cat_title)
            btn.setObjectName("filterPill")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.clicked.connect(lambda _c=False, cid=cat_id: self._filter_category(cid))
            self.filter_group.addButton(btn, idx)
            filter_bar.addWidget(btn)

        filter_bar.addStretch()
        self.match_count_lbl = QLabel("")
        self.match_count_lbl.setObjectName("textMuted")
        filter_bar.addWidget(self.match_count_lbl)
        toolbar_layout.addLayout(filter_bar)
        self.content_layout.addLayout(toolbar_layout)

        # 8. Colorful Detailed Module Cards Grid
        self.grid_container = QWidget()
        self.grid_container.setObjectName("scrollContent")
        self.cards_grid = QGridLayout(self.grid_container)
        self.cards_grid.setContentsMargins(0, 0, 0, 0)
        self.cards_grid.setHorizontalSpacing(14)
        self.cards_grid.setVerticalSpacing(14)
        self.content_layout.addWidget(self.grid_container)

        self.empty_filter_lbl = QLabel("No components match your current search or filter.")
        self.empty_filter_lbl.setObjectName("textMuted")
        self.empty_filter_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_filter_lbl.setVisible(False)
        self.empty_filter_lbl.setStyleSheet("padding: 28px; font-size: 13px;")
        self.content_layout.addWidget(self.empty_filter_lbl)

        self.content_layout.addStretch()

        self.export_btn = self.more_btn
        self.pdf_btn = self.more_btn
        self.json_btn = self.more_btn
        self.interactive_btn = self.guided_btn
        self.new_scan_btn = self.home_btn

    def _create_vital_badge(self, title: str, default_val: str) -> QFrame:
        c = ThemeManager.get_colors()
        box = QFrame()
        box.setObjectName("vitalBadge")
        box.setStyleSheet(
            f"QFrame#vitalBadge {{ background-color: {c['bg_elevated']}; "
            f"border: 1px solid {c['border_subtle']}; border-radius: 10px; }}"
        )
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(3)

        lbl_title = QLabel(title.upper())
        lbl_title.setStyleSheet(f"color: {c['text_muted']}; font-size: 10px; font-weight: 800; letter-spacing: 0.7px;")
        layout.addWidget(lbl_title)

        lbl_val = QLabel(default_val)
        lbl_val.setStyleSheet("font-size: 13px; font-weight: 700;")
        lbl_val.setWordWrap(True)
        layout.addWidget(lbl_val)

        box.title_label = lbl_title  # type: ignore[attr-defined]
        box.value_label = lbl_val  # type: ignore[attr-defined]
        return box

    def display_results(
        self,
        results: list[ModuleResult],
        claims: SellerClaims | None = None,
        source_label: str | None = None,
    ) -> None:
        self._results = results
        if claims is not None:
            self._claims = claims

        summary = self._scoring_engine.evaluate(results)
        self._summary = summary

        if summary.verdict == "HIGH":
            gauge_status = Status.PASS
        elif summary.verdict == "MODERATE":
            gauge_status = Status.WARNING
        else:
            gauge_status = Status.FAIL

        self.overall_gauge.set_score(summary.overall_score, gauge_status)
        self.verdict_title.setText(summary.verdict_title)
        self.verdict_subtitle.setText(summary.verdict_explanation)

        self._timestamp_label = source_label or f"Scanned {time.strftime('%Y-%m-%d %H:%M:%S')}"
        total_readings = sum(len(r.readings) for r in results)
        cap_note = f"  ·  Capped at {summary.applied_cap}" if summary.applied_cap is not None else ""
        self.report_meta_lbl.setText(
            f"{self._timestamp_label}  ·  {len(results)} modules  ·  {total_readings} readings  ·  "
            f"Base {summary.base_weighted_score} → Final {summary.overall_score} (Grade {summary.grade}){cap_note}"
        )

        self._update_system_vitals(results)
        self.charts_panel.set_results(results)
        self._render_technical_ledger(summary)
        self._render_red_flags(summary)
        self._render_seller_claims()
        self._populate_module_cards(results)

    def _update_system_vitals(self, results: list[ModuleResult]) -> None:
        c = ThemeManager.get_colors()
        sys_res = next((r for r in results if r.module_name == "system_identity"), None)
        cpu_res = next((r for r in results if r.module_name == "cpu"), None)
        bat_res = next((r for r in results if r.module_name == "battery"), None)
        storage_res = [r for r in results if r.module_name.startswith("storage")]

        if sys_res:
            mfg = sys_res.readings.get("manufacturer")
            model = sys_res.readings.get("model")
            serial = sys_res.readings.get("serial_number")
            bios = sys_res.readings.get("bios_version")
            mfg_str = mfg.value if mfg and mfg.is_available else "Unknown Mfg"
            model_str = model.value if model and model.is_available else "System"
            serial_str = serial.value if serial and serial.is_available else "Unavailable"
            bios_str = f"  ·  BIOS {bios.value}" if bios and bios.is_available else ""
            self.device_identity_banner.setText(f"{mfg_str} {model_str}  ·  Serial: {serial_str}{bios_str}")

        # Refresh clean vital card borders for theme
        for box in (self.vital_authenticity, self.vital_battery, self.vital_storage, self.vital_cpu):
            box.setStyleSheet(
                f"QFrame#vitalBadge {{ background-color: {c['bg_elevated']}; "
                f"border: 1px solid {c['border_subtle']}; border-radius: 10px; }}"
            )
            box.title_label.setStyleSheet(f"color: {c['text_muted']}; font-size: 10px; font-weight: 800; letter-spacing: 0.7px;")  # type: ignore[attr-defined]

        cpu_spoof_fail = any(
            r.module_name == "cpu" and any("spoof" in e.lower() for e in r.errors)
            for r in results
        )
        if cpu_spoof_fail:
            txt, col = "Spoofed CPU Detected", "#EF4444"
        elif sys_res and any("serial" in w.lower() for w in sys_res.warnings):
            txt, col = "Generic / Blank Serial", "#F59E0B"
        else:
            txt, col = "Verified Genuine", "#10B981"
        self.vital_authenticity.value_label.setText(txt)  # type: ignore[attr-defined]
        self.vital_authenticity.value_label.setStyleSheet(f"color: {col}; font-size: 13px; font-weight: 700;")  # type: ignore[attr-defined]

        if bat_res:
            if not bat_res.is_applicable:
                txt, col = "AC Desktop", c["text_secondary"]
            else:
                wear = bat_res.readings.get("wear_percentage")
                if wear and wear.is_available:
                    try:
                        w_num = float(wear.value)
                        if w_num > 40:
                            txt, col = f"{w_num:.1f}% Wear (Replace)", "#EF4444"
                        elif w_num > 25:
                            txt, col = f"{w_num:.1f}% Wear (Fair)", "#F59E0B"
                        else:
                            txt, col = f"{w_num:.1f}% Wear (Good)", "#84CC16"
                    except (ValueError, TypeError):
                        txt, col = str(wear.value), c["text_primary"]
                else:
                    txt, col = "Unavailable", c["text_muted"]
        else:
            txt, col = "Not Scanned", c["text_muted"]
        self.vital_battery.value_label.setText(txt)  # type: ignore[attr-defined]
        self.vital_battery.value_label.setStyleSheet(f"color: {col}; font-size: 13px; font-weight: 700;")  # type: ignore[attr-defined]

        if storage_res:
            all_smart_pass = all(
                r.readings.get("smart_health") and str(r.readings["smart_health"].value).lower() == "passed"
                for r in storage_res
            )
            any_smart_fail = any(
                r.readings.get("smart_health") and "fail" in str(r.readings["smart_health"].value).lower()
                for r in storage_res
            )
            dc = len(storage_res)
            if any_smart_fail:
                txt, col = f"SMART Failing ({dc})", "#EF4444"
            elif all_smart_pass:
                txt, col = f"SMART OK ({dc} drive{'s' if dc > 1 else ''})", "#10B981"
            else:
                txt, col = f"Partial ({dc} drive{'s' if dc > 1 else ''})", "#F59E0B"
        else:
            txt, col = "Not Scanned", c["text_muted"]
        self.vital_storage.value_label.setText(txt)  # type: ignore[attr-defined]
        self.vital_storage.value_label.setStyleSheet(f"color: {col}; font-size: 13px; font-weight: 700;")  # type: ignore[attr-defined]

        if cpu_res:
            model = cpu_res.readings.get("cpu_model")
            cores = cpu_res.readings.get("cpu_cores") or cpu_res.readings.get("physical_cores")
            threads = cpu_res.readings.get("cpu_threads") or cpu_res.readings.get("logical_processors")
            model_str = str(model.value) if model and model.is_available else "Processor"
            c_str = (
                f" ({cores.value}C/{threads.value}T)"
                if cores and threads and cores.is_available and threads.is_available
                else ""
            )
            self.vital_cpu.value_label.setText(f"{model_str}{c_str}")  # type: ignore[attr-defined]
            self.vital_cpu.value_label.setStyleSheet(f"color: {c['text_primary']}; font-size: 13px; font-weight: 700;")  # type: ignore[attr-defined]
        else:
            self.vital_cpu.value_label.setText("Not Scanned")  # type: ignore[attr-defined]
            self.vital_cpu.value_label.setStyleSheet(f"color: {c['text_muted']}; font-size: 13px; font-weight: 700;")  # type: ignore[attr-defined]

    def _render_seller_claims(self) -> None:
        while self.claims_container.count():
            item = self.claims_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._claims or not self._claims.has_claims:
            return

        c = ThemeManager.get_colors()
        report = self._claims_matcher.compare(self._claims, self._results)
        card = QFrame()
        card.setObjectName("cardFrame")
        card.setStyleSheet(
            f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; border-radius: 14px; }}"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel(f"Seller Claims Verification ({report.matches_count}/{len(report.items)} Matched)")
        title.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {c['text_primary']};")
        header.addWidget(title)
        header.addStretch()

        badge = QLabel("ALL MATCH" if report.all_matched else f"{report.mismatches_count} MISMATCH")
        badge.setObjectName("adminBadgeOk" if report.all_matched else "adminBadgeWarn")
        header.addWidget(badge)
        layout.addLayout(header)

        table = QTableWidget(len(report.items), 4)
        table.setHorizontalHeaderLabels(["Component", "Claimed", "Detected Hardware", "Verdict"])
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        for row, it in enumerate(report.items):
            table.setItem(row, 0, QTableWidgetItem(it.component))
            table.setItem(row, 1, QTableWidgetItem(it.claimed_value))
            table.setItem(row, 2, QTableWidgetItem(f"{it.actual_value} — {it.details}"))
            v_item = QTableWidgetItem("Match" if it.is_match else "Mismatch")
            v_item.setForeground(QColor(c["accent_success"] if it.is_match else c["accent_danger"]))
            table.setItem(row, 3, v_item)

        table.setFixedHeight(min(220, 38 + len(report.items) * 32))
        layout.addWidget(table)
        self.claims_container.addWidget(card)

    def _render_technical_ledger(self, summary: ScoringSummary) -> None:
        while self.tech_ledger_container.count():
            item = self.tech_ledger_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not summary.deductions and not summary.passed_checks and summary.applied_cap is None:
            return

        c = ThemeManager.get_colors()
        card = QFrame()
        card.setObjectName("cardFrame")
        card.setStyleSheet(
            f"QFrame#cardFrame {{ background-color: {c['bg_card']}; border: 1px solid {c['border_subtle']}; border-radius: 14px; }}"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("STRICT TECHNICAL EVALUATION BREAKDOWN")
        title.setStyleSheet(f"color: {c['text_muted']}; font-size: 11px; font-weight: 800; letter-spacing: 1.0px;")
        hdr.addWidget(title)
        hdr.addStretch()

        score_meta = QLabel(
            f"Base: {summary.base_weighted_score}  ·  Deductions: {len(summary.deductions)}  ·  "
            f"Verified Checks: {len(summary.passed_checks)}  ·  Final: {summary.overall_score}/100 ({summary.grade})"
        )
        score_meta.setObjectName("textSecondary")
        score_meta.setStyleSheet("font-size: 11.5px; font-weight: 700;")
        hdr.addWidget(score_meta)
        layout.addLayout(hdr)

        if summary.applied_cap is not None:
            cap_lbl = QLabel(
                f"<b>Hard Score Cap Applied ({summary.applied_cap}/100):</b> {summary.cap_reason}"
            )
            cap_lbl.setWordWrap(True)
            cap_lbl.setStyleSheet(f"color: {c['accent_danger_text']}; font-size: 12px;")
            layout.addWidget(cap_lbl)

        if summary.deductions:
            table = QTableWidget(len(summary.deductions), 3)
            table.setHorizontalHeaderLabels(["Technical Area", "Penalty", "Evaluation Finding"])
            table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            table.setColumnWidth(0, 150)
            table.setColumnWidth(1, 80)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.verticalHeader().setVisible(False)
            for row, d in enumerate(summary.deductions):
                table.setItem(row, 0, QTableWidgetItem(str(d["category"])))
                pts_item = QTableWidgetItem(f"-{d['points']} pts")
                sev = d.get("severity", "medium")
                pts_col = c["accent_danger"] if sev in ("critical", "high") else c["accent_warning"]
                pts_item.setForeground(QColor(pts_col))
                pts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, 1, pts_item)
                table.setItem(row, 2, QTableWidgetItem(str(d["reason"])))
            table.setFixedHeight(min(240, 34 + len(summary.deductions) * 29))
            layout.addWidget(table)

        if summary.passed_checks:
            passed_txt = "  ·  ".join(f"✓ {p}" for p in summary.passed_checks[:12])
            if len(summary.passed_checks) > 12:
                passed_txt += f"  (+{len(summary.passed_checks) - 12} more)"
            p_lbl = QLabel(passed_txt)
            p_lbl.setWordWrap(True)
            p_lbl.setStyleSheet(f"color: {c['accent_success_text']}; font-size: 11.5px; font-weight: 600;")
            layout.addWidget(p_lbl)

        self.tech_ledger_container.addWidget(card)

    def _render_red_flags(self, summary: ScoringSummary) -> None:
        while self.red_flags_container.count():
            item = self.red_flags_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        c = ThemeManager.get_colors()
        if not summary.red_flags and not summary.recommendations:
            clean_box = QFrame()
            clean_box.setObjectName("successCard")
            clayout = QHBoxLayout(clean_box)
            clayout.setContentsMargins(16, 12, 16, 12)
            cl_txt = QLabel("<b>Healthy System:</b> No counterfeit components, failing SMART sectors, or severe wear detected.")
            cl_txt.setStyleSheet(f"color: {c['accent_success_text']}; font-size: 13px;")
            clayout.addWidget(cl_txt)
            clayout.addStretch()
            self.red_flags_container.addWidget(clean_box)
            return

        has_fail = summary.verdict == "LOW"
        rf_box = QFrame()
        rf_box.setObjectName("dangerCard" if has_fail else "highlightCard")
        rf_box_layout = QVBoxLayout(rf_box)
        rf_box_layout.setContentsMargins(16, 14, 16, 14)
        rf_box_layout.setSpacing(6)

        rf_title = QLabel("ISSUES & BUYER NOTES")
        rf_title.setStyleSheet(
            f"font-size: 12px; font-weight: 800; letter-spacing: 0.8px; "
            f"color: {c['accent_danger_text'] if has_fail else c['accent_warning_text']};"
        )
        rf_box_layout.addWidget(rf_title)

        for flag in summary.red_flags:
            lbl = QLabel(f"• <b>Issue:</b> {flag}")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("font-size: 12.5px;")
            rf_box_layout.addWidget(lbl)

        for rec in summary.recommendations:
            lbl = QLabel(f"• <b>Tip:</b> {rec}")
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"color: {c['accent_warning_text']}; font-size: 12.5px;")
            rf_box_layout.addWidget(lbl)

        self.red_flags_container.addWidget(rf_box)

    def _populate_module_cards(self, results: list[ModuleResult]) -> None:
        while self.cards_grid.count():
            self.cards_grid.takeAt(0)
        for _cat, _status, old_card in self._module_cards:
            old_card.setParent(None)
            old_card.deleteLater()
        self._module_cards.clear()

        for mod_res in results:
            card = ModuleCard(mod_res, parent=self.grid_container)
            category = self._classify_category(mod_res.module_name)
            self._module_cards.append((category, mod_res.status, card))

        self._relayout_cards()

    def _classify_category(self, module_name: str) -> str:
        if module_name in ("cpu", "ram"):
            return "processor_memory"
        if module_name.startswith("storage"):
            return "storage"
        if module_name == "battery":
            return "battery"
        if module_name.startswith("gpu") or module_name.startswith("display"):
            return "graphics_display"
        if module_name in ("system_identity", "security"):
            return "system_security"
        return "thermals_io"

    def _filter_category(self, category_id: str) -> None:
        self._active_category = category_id
        self._relayout_cards()

    def _filter_status(self, status_id: str) -> None:
        self._active_status = status_id
        self._relayout_cards()

    def _on_search_changed(self, text: str) -> None:
        self._search_query = text
        self._relayout_cards()

    def _relayout_cards(self) -> None:
        while self.cards_grid.count():
            self.cards_grid.takeAt(0)

        filtered: list[ModuleCard] = []
        for cat, st, card in self._module_cards:
            if self._active_category != "all" and cat != self._active_category:
                card.hide()
                continue
            if self._active_status == "pass" and st != Status.PASS:
                card.hide()
                continue
            if self._active_status == "warning" and st != Status.WARNING:
                card.hide()
                continue
            if self._active_status == "fail" and st != Status.FAIL:
                card.hide()
                continue
            if self._search_query and not card.matches_query(self._search_query):
                card.hide()
                continue
            filtered.append(card)

        col_count = 2
        for idx, card in enumerate(filtered):
            self.cards_grid.addWidget(card, idx // col_count, idx % col_count)
            card.show()

        total = len(self._module_cards)
        self.match_count_lbl.setText(f"{len(filtered)} / {total}")
        self.empty_filter_lbl.setVisible(total > 0 and len(filtered) == 0)

    def _copy_summary_to_clipboard(self) -> None:
        if not self._results:
            return
        summary = self._summary or self._scoring_engine.evaluate(self._results)
        lines = [
            f"Inspect Log — Strict Hardware Inspection Report ({self._timestamp_label})",
            f"Overall Health Score: {summary.overall_score}/100 (Base: {summary.base_weighted_score}, Grade: {summary.grade})  |  {summary.verdict_title}",
            self.device_identity_banner.text(),
            "",
        ]
        if summary.applied_cap is not None:
            lines.append(f"HARD CAP APPLIED: {summary.applied_cap}/100 ({summary.cap_reason})")
            lines.append("")
        if summary.deductions:
            lines.append("Technical Deductions:")
            for d in summary.deductions:
                lines.append(f"  - [{d['category']}] -{d['points']} pts: {d['reason']}")
            lines.append("")
        for r in self._results:
            lines.append(f"[{r.status.value.upper():10}] {r.display_name}: {r.health_score}/100")
            for k, vv in r.readings.items():
                val = str(vv.value) if vv.is_available else f"Unavailable ({vv.unavailable_reason})"
                lines.append(f"    {k.replace('_', ' ').title()}: {val} [{vv.confidence.value}]")
        if summary.red_flags:
            lines.append("\nRed Flags:")
            for rf in summary.red_flags:
                lines.append(f"  - {rf}")
        if summary.recommendations:
            lines.append("\nBuyer Notes:")
            for rec in summary.recommendations:
                lines.append(f"  - {rec}")

        cb = QApplication.clipboard()
        if cb:
            cb.setText("\n".join(lines))
        self.copy_btn.setText("Copied")
        self._copy_reset_timer.start()

    def _reset_copy_btn_label(self) -> None:
        self.copy_btn.setText("Copy")

    def refresh_theme(self) -> None:
        if not self._results:
            return
        summary = self._summary or self._scoring_engine.evaluate(self._results)
        self.overall_gauge.update()
        self._update_system_vitals(self._results)
        self.charts_panel.refresh_theme()
        self._render_technical_ledger(summary)
        self._render_seller_claims()
        self._render_red_flags(summary)
        for _cat, _st, card in self._module_cards:
            card.refresh_theme()

    def _on_check_again(self) -> None:
        self.check_pc_again_requested.emit()
