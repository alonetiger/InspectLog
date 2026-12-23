"""Tests for new features (history, comparison, search/filters, live monitor) and bug fixes."""

import os
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication

from hardwareverify.core.models import Confidence, ModuleResult, Status, VerifiedValue
from hardwareverify.infra.config import SellerClaims
from hardwareverify.infra.history import ScanHistoryStore
from hardwareverify.report.claims_matcher import ClaimsMatcher
from hardwareverify.report.scoring import ScoringEngine
from hardwareverify.ui.main_window import MainWindow
from hardwareverify.ui.theme import COLORS_DARK, COLORS_LIGHT, ThemeManager
from hardwareverify.ui.widgets.history_dialog import ScanHistoryDialog
from hardwareverify.ui.widgets.live_monitor_dialog import LiveMonitorDialog


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        app = QApplication([])
    return app


def _make_sample_scan(serial: str = "SN-001", wear: float = 15.0, poh: str = "1200 hours (50.0 days)"):
    sys_r = ModuleResult("system_identity", "System Identity", Status.PASS, health_score=100, icon="🖥")
    sys_r.add_reading("manufacturer", VerifiedValue.from_single("Lenovo", "WMI"))
    sys_r.add_reading("model", VerifiedValue.from_single("ThinkPad X1", "WMI"))
    sys_r.add_reading("serial_number", VerifiedValue.from_single(serial, "WMI"))
    sys_r.finalize(0.1)

    bat_r = ModuleResult("battery", "Battery", Status.PASS if wear < 25 else Status.WARNING, health_score=int(100 - wear), icon="🔋")
    bat_r.add_reading("wear_percentage", VerifiedValue.from_single(wear, "powercfg"))
    bat_r.add_reading("design_capacity", VerifiedValue.from_single(50000, "powercfg"))
    bat_r.add_reading("full_charge_capacity", VerifiedValue.from_single(int(50000 * (1 - wear / 100)), "powercfg"))
    bat_r.finalize(0.1)

    cpu_r = ModuleResult("cpu", "Processor (CPU)", Status.PASS, health_score=100, icon="⚡")
    cpu_r.add_reading("cpu_model", VerifiedValue.from_single("Intel(R) Core(TM) i5-1240P", "WMI"))
    cpu_r.add_reading("cpu_cores", VerifiedValue.from_single(12, "psutil"))
    cpu_r.add_reading("cpu_threads", VerifiedValue.from_single(16, "psutil"))
    cpu_r.finalize(0.1)

    stor_r = ModuleResult("storage_0", "Storage: Samsung NVMe", Status.PASS, health_score=100, icon="💾")
    stor_r.add_reading("disk_model", VerifiedValue.from_single("Samsung PM9A1 NVMe 512GB", "smartctl"))
    stor_r.add_reading("disk_serial", VerifiedValue.from_single("S64GNF0R123", "smartctl"))
    stor_r.add_reading("smart_health", VerifiedValue.from_single("Passed", "smartctl"))
    stor_r.add_reading("power_on_hours", VerifiedValue.from_single(poh, "smartctl"))
    stor_r.add_reading("reallocated_sectors", VerifiedValue.from_single(0, "smartctl"))
    stor_r.finalize(0.1)

    return [sys_r, bat_r, cpu_r, stor_r]


def test_theme_palettes_contain_no_blue():
    """Ensure neither Obsidian Carbon nor Warm Stone theme uses blue hex colors."""
    def _is_blue_dominant(hex_color: str) -> bool:
        h = hex_color.lstrip("#")
        if len(h) != 6:
            return False
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return b > r + 15 and b > g + 15

    for palette_name, palette in (("dark", COLORS_DARK), ("light", COLORS_LIGHT)):
        for key, val in palette.items():
            if isinstance(val, str) and val.startswith("#"):
                assert not _is_blue_dominant(val), f"{palette_name}.{key}={val} is blue-dominant!"


def test_history_store_save_list_load_compare_delete(tmp_path: Path):
    store = ScanHistoryStore(history_dir=tmp_path)
    scan1 = _make_sample_scan(serial="SN-AAA", wear=12.0, poh="1000 hours (41.7 days)")
    scan2 = _make_sample_scan(serial="SN-BBB", wear=35.0, poh="2400 hours (100.0 days)")

    meta1 = store.save_snapshot(scan1, scan_type="Quick Scan")
    meta2 = store.save_snapshot(scan2, scan_type="Full Test")
    assert meta1 is not None and meta2 is not None

    listed = store.list_snapshots()
    assert len(listed) == 2

    loaded = store.load_snapshot(meta1.snapshot_id)
    assert loaded is not None
    raw_meta, modules = loaded
    assert raw_meta["serial_number"] == "SN-AAA"
    assert len(modules) == 4

    diffs = store.compare_snapshots(scan1, scan2)
    changed_metrics = {d.metric for d in diffs if d.changed}
    assert "System Serial" in changed_metrics
    assert "Battery Wear %" in changed_metrics
    assert "Health Score" in changed_metrics

    assert store.delete_snapshot(meta1.snapshot_id) is True
    assert len(store.list_snapshots()) == 1


def test_scoring_storage_and_display_and_cpu_spoof_red_flags():
    stor = ModuleResult("storage_0", "Storage: Old HDD", Status.FAIL, health_score=0, icon="💾")
    stor.add_reading("disk_model", VerifiedValue.from_single("WD Blue 1TB", "WMI"))
    stor.add_reading("smart_health", VerifiedValue.from_single("Failing", "smartctl"))
    stor.add_reading("power_on_hours", VerifiedValue.from_single("25,000 hours (1041.7 days)", "smartctl"))
    stor.add_reading("reallocated_sectors", VerifiedValue.from_single(12, "smartctl"))

    cpu = ModuleResult("cpu", "Processor (CPU)", Status.FAIL, health_score=40, icon="⚡")
    cpu.add_reading("cpu_spoof_check", VerifiedValue.from_single("FAILED: Possible Fake / Spoofed CPU", "SpoofCheck"))

    disp = ModuleResult("display_0", "Display 1", Status.WARNING, health_score=75, icon="🖥")
    disp.add_reading("pixel_defect_test", VerifiedValue.from_single("Defects Flagged (1): Pure Black", "DisplayTestWindow"))

    summary = ScoringEngine().evaluate([stor, cpu, disp])
    flags_joined = " | ".join(summary.red_flags).lower()
    assert summary.verdict == "LOW"
    assert "failing smart" in flags_joined
    assert "25,000 power-on hours" in flags_joined
    assert "12 reallocated bad sectors" in flags_joined
    assert "spoofed" in flags_joined
    assert "display panel defect" in flags_joined


def test_claims_matcher_strict_cpu_and_resolution_aliases():
    matcher = ClaimsMatcher()
    cpu = ModuleResult("cpu", "CPU", Status.PASS, 100)
    cpu.add_reading("cpu_model", VerifiedValue.from_single("Intel(R) Core(TM) i7-6500U CPU @ 2.50GHz", "WMI"))

    disp = ModuleResult("display_0", "Display", Status.PASS, 100)
    disp.add_reading("resolution", VerifiedValue.from_single("1920x1080", "WMI"))

    # Wrong generation i7 MUST NOT falsely match i7-6500U
    rep_wrong = matcher.compare(SellerClaims(cpu_model="Intel Core i7-12700H"), [cpu, disp])
    assert rep_wrong.items[0].is_match is False

    # Full HD alias MUST match 1920x1080
    rep_alias = matcher.compare(SellerClaims(screen_resolution="Full HD"), [cpu, disp])
    assert rep_alias.items[0].is_match is True

    # Empty GPU list MUST NOT match
    rep_gpu = matcher.compare(SellerClaims(gpu_model="RTX 4060"), [cpu, disp])
    assert rep_gpu.items[0].is_match is False


def test_ui_no_double_emit_and_search_status_filter_and_clipboard(qapp):
    from hardwareverify.ui.pages.home_page import HomePage
    from hardwareverify.ui.pages.results_page import ResultsPage

    ThemeManager.apply_theme(qapp, "dark")

    # HomePage Check PC emits exactly once (isolated so no real background WMI scan starts)
    home = HomePage()
    calls = []
    home.check_pc_requested.connect(lambda: calls.append("check"))
    home.quick_scan_requested.connect(lambda: calls.append("quick"))
    home._on_check_pc_clicked()
    assert calls == ["check"]

    # ResultsPage Check PC Again does NOT emit new_scan_requested
    results_page = ResultsPage()
    r_calls = []
    results_page.check_pc_again_requested.connect(lambda: r_calls.append("again"))
    results_page.new_scan_requested.connect(lambda: r_calls.append("home"))
    results_page._on_check_again()
    assert r_calls == ["again"]

    # Display sample results & verify cpu_cores/cpu_threads vital badge
    sample = _make_sample_scan()
    results_page.display_results(sample)
    assert "(12C/16T)" in results_page.vital_cpu.value_label.text()

    # Search filter
    results_page._on_search_changed("Samsung")
    visible = [c for _cat, _st, c in results_page._module_cards if not c.isHidden()]
    assert len(visible) == 1

    # Status filter
    results_page._on_search_changed("")
    results_page._filter_status("fail")
    visible_fail = [c for _cat, _st, c in results_page._module_cards if not c.isHidden()]
    assert len(visible_fail) == 0

    # Copy Summary
    results_page._filter_status("all")
    results_page._copy_summary_to_clipboard()
    assert "Inspect Log" in QApplication.clipboard().text()
    assert "ThinkPad X1" in QApplication.clipboard().text()


def test_live_monitor_and_history_dialogs(qapp, tmp_path: Path):
    store = ScanHistoryStore(history_dir=tmp_path)
    store.save_snapshot(_make_sample_scan(serial="SN-HIST"))

    hist_dlg = ScanHistoryDialog(store=store)
    assert hist_dlg.table.rowCount() == 1
    hist_dlg.close()

    mon_dlg = LiveMonitorDialog()
    assert mon_dlg._timer.isActive()
    mon_dlg.done(0)
    assert not mon_dlg._timer.isActive()


def test_no_admin_panel_exposed_in_ui(qapp):
    """Ensure the Admin Panel has been completely removed from user-facing UI."""
    import importlib.util
    assert importlib.util.find_spec("hardwareverify.ui.widgets.admin_panel_dialog") is None

    win = MainWindow()
    assert not hasattr(win.home_page, "admin_btn")
    assert not hasattr(win.home_page, "admin_panel_requested")
    assert not hasattr(win.results_page, "admin_panel_requested")
    assert not hasattr(win, "_on_open_admin_panel")

    menu_texts = [a.text().lower() for a in win.results_page.export_menu.actions()]
    assert not any("admin" in t for t in menu_texts)
    win.close()


def test_strict_scoring_caps_disagreements_and_technical_deductions():
    """Verify strict buyer-protective scoring caps, LOW-confidence penalties, and technical ledger."""
    # Cross-validation disagreement + old BIOS + high cycles + NVMe endurance wear + media error
    sys_r = ModuleResult("system_identity", "System Identity", Status.PASS, health_score=100)
    sys_r.add_reading("serial_number", VerifiedValue("SN123", confidence=Confidence.LOW))
    sys_r.add_reading("bios_date", VerifiedValue.from_single("2017-01-15", "WMI"))
    sys_r.add_reading("windows_activation", VerifiedValue.from_single("Not Activated", "WMI"))

    bat_r = ModuleResult("battery", "Battery", Status.WARNING, health_score=60)
    bat_r.add_reading("wear_percentage", VerifiedValue.from_single(42.0, "powercfg"))
    bat_r.add_reading("cycle_count", VerifiedValue.from_single(850, "WMI"))

    stor_r = ModuleResult("storage_0", "Storage: NVMe", Status.PASS, health_score=90)
    stor_r.add_reading("smart_health", VerifiedValue.from_single("Passed", "smartctl"))
    stor_r.add_reading("ssd_percentage_used", VerifiedValue.from_single("82%", "smartctl"))
    stor_r.add_reading("media_errors", VerifiedValue.from_single(3, "smartctl"))
    stor_r.add_reading("power_on_hours", VerifiedValue.from_single("22,000 hours", "smartctl"))
    stor_r.add_reading("disk_temperature", VerifiedValue.from_single("65 °C", "smartctl"))

    ram_r = ModuleResult("ram", "Memory (RAM)", Status.WARNING, health_score=85)
    ram_r.add_reading("total_ram", VerifiedValue.from_single("4 GB", "WMI"))
    ram_r.add_reading("dual_channel", VerifiedValue.from_single("Single-Channel (Only 1 module installed)", "WMI"))

    summary = ScoringEngine().evaluate([sys_r, bat_r, stor_r, ram_r])
    assert summary.overall_score <= 30
    assert summary.grade == "F"
    assert summary.verdict == "LOW"
    assert summary.confidence_disagreements == 1
    assert not any("Serial verified" in p for p in summary.passed_checks)
    cats = {d["category"] for d in summary.deductions}
    assert {"Cross-Validation", "BIOS Age", "OS Licensing", "Battery Wear", "Battery Cycles", "SSD Endurance", "NVMe Media Errors", "RAM Channel", "RAM Capacity"}.issubset(cats)

    # Verify hard cap clamps an otherwise spotless PC when a critical dealbreaker is found
    clean_cpu = ModuleResult("cpu", "CPU", Status.PASS, 100)
    clean_ram = ModuleResult("ram", "RAM", Status.PASS, 100)
    bad_nvme = ModuleResult("storage_0", "Storage: NVMe", Status.PASS, 100)
    bad_nvme.add_reading("media_errors", VerifiedValue.from_single(2, "smartctl"))
    cap_summary = ScoringEngine().evaluate([clean_cpu, clean_ram, bad_nvme])
    assert cap_summary.overall_score == 30
    assert cap_summary.applied_cap == 30
    assert cap_summary.verdict == "LOW"

    # Custom weights still influence base_weighted_score
    s_clean = ModuleResult("system_identity", "System", Status.PASS, 100)
    b_worn = ModuleResult("battery", "Battery", Status.WARNING, 40)
    default_score = ScoringEngine().evaluate([s_clean, b_worn]).base_weighted_score
    custom_score = ScoringEngine(weights={"system_identity": 0.1, "battery": 0.9}).evaluate([s_clean, b_worn]).base_weighted_score
    assert custom_score < default_score


def test_no_rainbow_category_accents_and_bar_chart_rendering(qapp):
    """Ensure category accents are unified non-rainbow and zero-blue, and charts render cleanly."""
    from hardwareverify.ui.widgets.report_charts import AnalyticsChartPanel, CATEGORY_ACCENTS

    unique_colors = {hex_col for hex_col, _bg in CATEGORY_ACCENTS.values()}
    assert len(unique_colors) == 1, f"Expected unified non-rainbow accent, got {unique_colors}"
    for mod, (hex_col, _bg) in CATEGORY_ACCENTS.items():
        h = hex_col.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        assert not (b > r + 15 and b > g + 15), f"Category accent {mod}={hex_col} is blue-dominant!"

    panel = AnalyticsChartPanel()
    panel.resize(900, 380)
    panel.set_results(_make_sample_scan(wear=31.5))
    panel.show()
    qapp.processEvents()
    pix = panel.grab()
    assert not pix.isNull()
    assert panel.bar_chart._items
    assert panel.bat_chart._applicable is True
    panel.close()


def test_app_config_roundtrip(tmp_path: Path, monkeypatch):
    from hardwareverify.infra import config as cfg_mod

    monkeypatch.setattr(cfg_mod, "get_app_data_dir", lambda: tmp_path)
    cfg = cfg_mod.AppConfig()
    cfg.theme = "light"
    cfg.auto_save_history = False
    cfg.scan.cpu_stress_duration_s = 45
    cfg.scan.thermal_emergency_stop_c = 88.0
    cfg.scan.enabled_modules = ["system_identity", "cpu", "ram"]
    cfg.battery_replace_pct = 35.0
    cfg.save()

    loaded = cfg_mod.AppConfig.load()
    assert loaded.theme == "light"
    assert loaded.auto_save_history is False
    assert loaded.scan.cpu_stress_duration_s == 45
    assert loaded.scan.thermal_emergency_stop_c == 88.0
    assert loaded.scan.enabled_modules == ["system_identity", "cpu", "ram"]
    assert loaded.battery_replace_pct == 35.0


def test_cpu_reader_frozen_mode_never_spawns_cpuinfo_subprocess(monkeypatch):
    """When frozen as InspectLog.exe, cpu_reader must NOT call cpuinfo.get_cpu_info() (avoids duplicate GUI window)."""
    import sys
    from unittest.mock import patch
    from hardwareverify.core.windows.cpu_reader import CPUReader

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    called = []

    def _boom():
        called.append(True)
        raise AssertionError("cpuinfo.get_cpu_info() MUST NOT be called when frozen!")

    with patch("cpuinfo.get_cpu_info", side_effect=_boom), \
         patch("cpuinfo.cpuinfo._get_cpu_info_from_registry", return_value={"brand_raw": "Intel(R) Core(TM) i5-1240P", "flags": []}), \
         patch("hardwareverify.core.windows.cpu_reader.safe_wmi_query", return_value=[{
             "Name": "Intel(R) Core(TM) i5-1240P",
             "NumberOfCores": 12,
             "NumberOfLogicalProcessors": 16,
             "MaxClockSpeed": 4400,
             "L3CacheSize": 12288,
             "VirtualizationFirmwareEnabled": True,
         }]):
        res = CPUReader().read_cpu()

    assert called == []
    assert res.readings["cpu_model"].value == "Intel(R) Core(TM) i5-1240P"


def test_results_page_renders_grade_and_technical_ledger(qapp):
    """Verify ResultsPage displays letter grade, cap/deductions ledger, and enforces strict score."""
    from hardwareverify.ui.pages.results_page import ResultsPage

    results_page = ResultsPage()
    results_page.display_results(_make_sample_scan(wear=31.5))
    assert "GRADE " in results_page.verdict_title.text()
    assert results_page._summary is not None
    assert results_page._summary.overall_score <= 75
    assert results_page.tech_ledger_container.count() == 1
    results_page.close()
