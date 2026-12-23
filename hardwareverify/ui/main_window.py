"""Main application window managing navigation, scan lifecycle, history, and theme."""

from __future__ import annotations

import os
import time

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.constants import APP_DISPLAY_NAME, ICON_PATH
from hardwareverify.core.models import ModuleResult
from hardwareverify.infra.config import AppConfig, ScanConfig, save_theme_preference
from hardwareverify.infra.history import ScanHistoryStore
from hardwareverify.infra.logging import get_logger
from hardwareverify.report.json_exporter import JSONReportExporter
from hardwareverify.report.pdf_generator import PDFReportGenerator
from hardwareverify.report.scoring import ScoringEngine
from hardwareverify.tests_engine.orchestrator import ScanOrchestrator
from hardwareverify.ui.pages.home_page import HomePage
from hardwareverify.ui.pages.results_page import ResultsPage
from hardwareverify.ui.pages.scan_page import ScanPage
from hardwareverify.ui.theme import ThemeManager
from hardwareverify.ui.widgets.claims_dialog import SellerClaimsDialog
from hardwareverify.ui.widgets.consent_dialog import StressTestConsentDialog
from hardwareverify.ui.widgets.history_dialog import ScanHistoryDialog
from hardwareverify.ui.widgets.live_monitor_dialog import LiveMonitorDialog

logger = get_logger("main_window")


class MainWindow(QMainWindow):
    """Main desktop application window."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(APP_DISPLAY_NAME)
        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))
        self.setMinimumSize(960, 680)
        self.resize(1120, 790)

        self._config = AppConfig.load()
        self._history_store = ScanHistoryStore()
        self._orchestrator = ScanOrchestrator(self)
        self._current_results: list[ModuleResult] = []
        self._current_scan_type: str = "Quick Scan"

        self._setup_ui()
        self._apply_scoring_engine()
        self._connect_signals()
        self._update_history_badge()

    def _setup_ui(self) -> None:
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("centralWidget")
        self.setCentralWidget(self.central_widget)

        layout = QVBoxLayout(self.central_widget)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stacked_widget = QStackedWidget(self)
        layout.addWidget(self.stacked_widget)

        # Page 0: Home Page
        self.home_page = HomePage(self)
        self.stacked_widget.addWidget(self.home_page)

        # Page 1: Scan In-Progress Page
        self.scan_page = ScanPage(self)
        self.stacked_widget.addWidget(self.scan_page)

        # Page 2: Results Page
        self.results_page = ResultsPage(self)
        self.stacked_widget.addWidget(self.results_page)

        self.stacked_widget.setCurrentIndex(0)

    def _connect_signals(self) -> None:
        # Home Page actions (no duplicate double-emit connections)
        self.home_page.check_pc_requested.connect(self._on_launch_quick_scan)
        self.home_page.quick_scan_requested.connect(self._on_launch_quick_scan)
        self.home_page.full_test_requested.connect(self._on_launch_full_test)
        self.home_page.seller_claims_requested.connect(self._on_seller_claims_requested)
        self.home_page.interactive_diagnostics_requested.connect(self._on_launch_interactive_diagnostics)
        self.home_page.live_monitor_requested.connect(self._on_open_live_monitor)
        self.home_page.history_requested.connect(self._on_open_history)
        self.home_page.theme_toggled.connect(self._on_toggle_theme)

        # Scan Page actions
        self.scan_page.scan_cancelled.connect(self._on_cancel_scan)
        self.scan_page.view_results_requested.connect(self._on_view_results)

        # Results Page actions
        self.results_page.check_pc_again_requested.connect(self._on_launch_quick_scan)
        self.results_page.new_scan_requested.connect(self._on_new_scan)
        self.results_page.export_pdf_requested.connect(self._on_export_pdf)
        self.results_page.export_json_requested.connect(self._on_export_json)
        self.results_page.guided_diagnostics_requested.connect(self._on_launch_interactive_diagnostics)
        self.results_page.claims_edit_requested.connect(self._on_seller_claims_requested)
        self.results_page.live_monitor_requested.connect(self._on_open_live_monitor)
        self.results_page.history_requested.connect(self._on_open_history)
        self.results_page.theme_toggled.connect(self._on_toggle_theme)

        # Orchestrator background worker signals
        self._orchestrator.module_started.connect(self._on_module_started)
        self._orchestrator.module_completed.connect(self._on_module_completed)
        self._orchestrator.status_message.connect(self._on_status_message)
        self._orchestrator.scan_progress.connect(self._on_scan_progress)
        self._orchestrator.scan_completed.connect(self._on_scan_completed)
        self._orchestrator.scan_cancelled.connect(self._on_scan_cancelled)

    def _update_history_badge(self) -> None:
        try:
            self.home_page.set_history_count(len(self._history_store.list_snapshots()))
        except Exception:
            pass

    def _apply_scoring_engine(self) -> None:
        engine = ScoringEngine(
            weights=self._config.normalized_weights(),
            battery_good_pct=self._config.battery_good_pct,
            battery_replace_pct=self._config.battery_replace_pct,
        )
        self.results_page.set_scoring_engine(engine)

    def _on_launch_quick_scan(self) -> None:
        if not self._config.scan.quick_scan:
            self._on_launch_full_test()
            return
        self._current_scan_type = "Check PC (Quick)"
        cfg = ScanConfig(
            quick_scan=True,
            enabled_modules=list(self._config.scan.enabled_modules),
            thermal_emergency_stop_c=self._config.scan.thermal_emergency_stop_c,
        )
        self._start_scan(cfg)

    def _on_launch_full_test(self) -> None:
        dialog = StressTestConsentDialog(self)
        if dialog.exec() == StressTestConsentDialog.DialogCode.Accepted:
            self._current_scan_type = "Full Verification Test"
            cfg = ScanConfig(
                quick_scan=False,
                cpu_stress_duration_s=self._config.scan.cpu_stress_duration_s,
                memory_test_mb=self._config.scan.memory_test_mb,
                disk_benchmark_size_mb=self._config.scan.disk_benchmark_size_mb,
                discharge_sample_duration_s=self._config.scan.discharge_sample_duration_s,
                fake_capacity_test_external_only=self._config.scan.fake_capacity_test_external_only,
                thermal_emergency_stop_c=self._config.scan.thermal_emergency_stop_c,
                enabled_modules=list(self._config.scan.enabled_modules),
            )
            self._start_scan(cfg)

    def _start_scan(self, config: ScanConfig) -> None:
        if self._orchestrator.is_running:
            return
        all_defs = [
            ("system_identity", "System Identity", "🖥"),
            ("battery", "Battery", "🔋"),
            ("storage", "Storage", "💾"),
            ("ram", "RAM", "🧠"),
            ("cpu", "CPU", "⚡"),
            ("gpu", "GPU", "🎮"),
            ("display", "Display", "🖥"),
            ("thermals", "Thermals & Fans", "🌡"),
            ("security", "Security & Locks", "🔒"),
            ("input_io", "Input & Peripherals", "⌨"),
        ]
        enabled = set(config.enabled_modules)
        modules_list = [m for m in all_defs if m[0] in enabled]
        if not config.quick_scan:
            modules_list.extend([
                ("bench_disk", "Disk Speed Benchmark", "⏱"),
                ("bench_ram", "Memory Bit-Pattern Test", "🧪"),
                ("bench_cpu", "CPU Stress & Throttling", "🔥"),
            ])
        self._current_results = []
        title = "Hardware Verification in Progress" if config.quick_scan else "Full Verification & Stress Test"
        self.scan_page.prepare_scan(modules_list, title=title)
        self.stacked_widget.setCurrentIndex(1)
        self._orchestrator.start_scan(config)

    def _on_launch_interactive_diagnostics(self) -> None:
        from hardwareverify.ui.interactive.interactive_suite_dialog import InteractiveSuiteDialog
        dialog = InteractiveSuiteDialog(self)
        if dialog.exec() == InteractiveSuiteDialog.DialogCode.Accepted:
            if self._current_results:
                displays = [r for r in self._current_results if r.module_name.startswith("display")]
                inputs = [r for r in self._current_results if r.module_name == "input_io"]
                if inputs:
                    dialog.apply_results_to_modules(displays, inputs[0])
                    self.results_page.display_results(self._current_results, claims=self._config.seller_claims)

    def _on_open_live_monitor(self) -> None:
        dlg = LiveMonitorDialog(self)
        dlg.exec()

    def _on_open_history(self) -> None:
        dlg = ScanHistoryDialog(self._history_store, self)
        dlg.snapshot_selected.connect(self._on_snapshot_loaded)
        dlg.exec()
        self._update_history_badge()

    def _on_snapshot_loaded(self, modules: list[ModuleResult], meta: dict) -> None:
        self._current_results = modules
        ts = meta.get("timestamp", "Saved Scan")
        stype = meta.get("scan_type", "Snapshot")
        self.results_page.display_results(
            modules,
            claims=self._config.seller_claims,
            source_label=f"Loaded from history: {stype} ({ts})",
        )
        self.stacked_widget.setCurrentIndex(2)

    def _on_module_started(self, module_name: str, display_name: str) -> None:
        self.scan_page.update_module_started(module_name, display_name)

    def _on_module_completed(self, module_name: str, result: ModuleResult | None) -> None:
        if result is None:
            self.scan_page.update_module_completed(module_name, False, False)
            return
        has_warnings = bool(result.warnings)
        has_errors = bool(result.errors)
        self.scan_page.update_module_completed(module_name, has_warnings, has_errors)

    def _on_status_message(self, msg: str) -> None:
        self.scan_page.update_status_message(msg)

    def _on_scan_progress(self, pct: int) -> None:
        self.scan_page.update_progress(pct)

    def _apply_theme(self, theme_name: str) -> None:
        app = QApplication.instance()
        if not app:
            return
        self._config.theme = theme_name
        save_theme_preference(theme_name)
        ThemeManager.apply_theme(app, theme_name)
        self.home_page.refresh_theme()
        self.scan_page.refresh_theme()
        self.results_page.refresh_theme()

    def _on_scan_completed(self, results: list[ModuleResult]) -> None:
        self._current_results = results
        self.scan_page.mark_scan_finished()
        if self._config.auto_save_history:
            self._history_store.save_snapshot(results, scan_type=self._current_scan_type)
        self._update_history_badge()
        self.results_page.display_results(results, claims=self._config.seller_claims)
        self.stacked_widget.setCurrentIndex(2)

    def _on_scan_cancelled(self) -> None:
        self.scan_page.mark_scan_cancelled()
        QMessageBox.information(self, "Scan Cancelled", "The hardware verification scan was cancelled.")
        self.stacked_widget.setCurrentIndex(0)

    def _on_cancel_scan(self) -> None:
        self._orchestrator.cancel_scan()
        self.scan_page.update_status_message("Cancelling scan safely...")

    def _on_view_results(self) -> None:
        self.results_page.display_results(self._current_results, claims=self._config.seller_claims)
        self.stacked_widget.setCurrentIndex(2)

    def _on_new_scan(self) -> None:
        self._update_history_badge()
        self.stacked_widget.setCurrentIndex(0)

    def _on_seller_claims_requested(self) -> None:
        dialog = SellerClaimsDialog(self._config.seller_claims, self)
        if dialog.exec() == SellerClaimsDialog.DialogCode.Accepted:
            if self._current_results:
                self.results_page.display_results(self._current_results, claims=self._config.seller_claims)

    def _on_export_pdf(self) -> None:
        if not self._current_results:
            QMessageBox.warning(self, "No Results", "No scan results available to export. Run a scan first.")
            return
        default_name = f"InspectLog_Report_{time.strftime('%Y%m%d_%H%M%S')}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export PDF Inspection Report", default_name, "PDF Documents (*.pdf)"
        )
        if file_path:
            try:
                gen = PDFReportGenerator()
                gen.generate_pdf(self._current_results, claims=self._config.seller_claims, output_path=file_path)
                QMessageBox.information(self, "Report Exported", f"Saved PDF report to:\n{file_path}")
            except Exception as e:
                logger.exception("Failed to export PDF: %s", e)
                QMessageBox.critical(self, "Export Failed", f"Could not generate PDF report:\n{e}")

    def _on_export_json(self) -> None:
        if not self._current_results:
            QMessageBox.warning(self, "No Results", "No scan results available to export. Run a scan first.")
            return
        default_name = f"InspectLog_Audit_{time.strftime('%Y%m%d_%H%M%S')}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export JSON Hardware Audit", default_name, "JSON Files (*.json)"
        )
        if file_path:
            try:
                exporter = JSONReportExporter()
                exporter.export_json(self._current_results, claims=self._config.seller_claims, output_path=file_path)
                QMessageBox.information(self, "Audit Data Exported", f"Saved JSON audit data to:\n{file_path}")
            except Exception as e:
                logger.exception("Failed to export JSON: %s", e)
                QMessageBox.critical(self, "Export Failed", f"Could not export JSON data:\n{e}")

    def _on_toggle_theme(self) -> None:
        new_theme = "light" if ThemeManager.current_theme() == "dark" else "dark"
        self._apply_theme(new_theme)

    def closeEvent(self, event) -> None:
        if self._orchestrator.is_running and self._orchestrator._worker is not None:
            self._orchestrator.cancel_scan()
            self._orchestrator._worker.wait(2000)
        super().closeEvent(event)
