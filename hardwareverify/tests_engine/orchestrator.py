"""Scan orchestrator and asynchronous worker threads for hardware scans & benchmarks."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal

from hardwareverify.core.hal_interface import HardwareReaderInterface
from hardwareverify.core.models import (
    Confidence,
    DataSource,
    ModuleResult,
    Status,
    VerifiedValue,
)
from hardwareverify.core.platform_factory import create_hal
from hardwareverify.infra.config import ScanConfig
from hardwareverify.infra.logging import get_logger
from hardwareverify.tests_engine.benchmarks.disk_benchmark import run_disk_benchmark
from hardwareverify.tests_engine.stress.cpu_stress import run_cpu_stress_test
from hardwareverify.tests_engine.stress.memory_test import run_memory_pattern_test

logger = get_logger("orchestrator")


def _pick_worst_result(mod_list: list[ModuleResult], mod_id: str, display_name: str) -> ModuleResult:
    """Return a summary ModuleResult reflecting the worst status across multi-device results."""
    if not mod_list:
        return ModuleResult(
            module_name=mod_id,
            display_name=display_name,
            status=Status.NOT_TESTED,
            health_score=100,
            is_applicable=False,
        )
    if any(r.errors for r in mod_list):
        return next(r for r in mod_list if r.errors)
    if any(r.warnings for r in mod_list):
        return next(r for r in mod_list if r.warnings)
    return mod_list[0]


class ScanWorker(QThread):
    """Background worker thread running hardware readers and optional stress/benchmark tests."""

    module_started = Signal(str, str)         # module_name, display_name
    module_completed = Signal(str, object)     # module_name, ModuleResult
    module_error = Signal(str, str)            # module_name, error_message
    status_message = Signal(str)               # live human-readable status detail
    scan_progress = Signal(int)                # 0-100 percentage
    scan_completed = Signal(list)              # list of ModuleResult
    scan_cancelled = Signal()

    def __init__(self, hal: HardwareReaderInterface, config: ScanConfig) -> None:
        super().__init__()
        self._hal = hal
        self._config = config
        self._cancelled = False

    def cancel(self) -> None:
        """Flag the worker to stop processing modules."""
        self._cancelled = True

    def _is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        """Run the ordered hardware scanning tasks."""
        results: list[ModuleResult] = []
        sequence = self._build_sequence()
        include_stress = not self._config.quick_scan
        extra_steps = 3 if include_stress else 0
        total_steps = max(1, len(sequence) + extra_steps)

        logger.info(
            "Scan worker started with %d modules (quick_scan=%s)",
            len(sequence),
            self._config.quick_scan,
        )

        for i, (mod_id, display_name, reader_fn) in enumerate(sequence):
            if self._cancelled:
                logger.info("Scan worker cancelled by user.")
                self.scan_cancelled.emit()
                return

            self.module_started.emit(mod_id, display_name)
            self.status_message.emit(f"Inspecting {display_name}...")

            try:
                mod_result = reader_fn()
                if isinstance(mod_result, list):
                    results.extend(mod_result)
                    summary_res = _pick_worst_result(mod_result, mod_id, display_name)
                    self.module_completed.emit(mod_id, summary_res)
                elif mod_result is not None:
                    results.append(mod_result)
                    self.module_completed.emit(mod_id, mod_result)
            except Exception as e:
                logger.exception("Error executing module %s: %s", mod_id, e)
                err_result = ModuleResult(
                    module_name=mod_id,
                    display_name=display_name,
                    status=Status.FAIL,
                    health_score=0,
                )
                err_result.add_error(f"Module check failed unexpectedly: {e}")
                results.append(err_result)
                self.module_error.emit(mod_id, str(e))
                self.module_completed.emit(mod_id, err_result)

            pct = int(((i + 1) / total_steps) * 100)
            self.scan_progress.emit(min(100, pct))

        # Active stress & benchmark suite for Full Verification Test
        if include_stress and not self._cancelled:
            self._run_full_stress_suite(results, len(sequence), total_steps)

        if self._cancelled:
            logger.info("Scan worker cancelled by user.")
            self.scan_cancelled.emit()
            return

        self.status_message.emit("Finalizing in-app hardware report...")
        self.scan_progress.emit(100)
        logger.info("Scan worker completed successfully.")
        self.scan_completed.emit(results)

    def _run_full_stress_suite(
        self,
        results: list[ModuleResult],
        base_idx: int,
        total_steps: int,
    ) -> None:
        # 1. Disk Speed Benchmark -> attach to primary storage module
        self.module_started.emit("bench_disk", "Disk Speed Benchmark")
        bench_res = run_disk_benchmark(
            size_mb=min(128, max(32, self._config.disk_benchmark_size_mb)),
            progress_callback=lambda _p, msg: self.status_message.emit(msg),
            cancel_check=self._is_cancelled,
        )
        if self._cancelled:
            return
        primary_disk = next((r for r in results if r.module_name.startswith("storage")), None)
        if primary_disk and not bench_res.get("error_message"):
            primary_disk.add_reading(
                "seq_read_speed",
                VerifiedValue.from_single(f"{bench_res['seq_read_mb_s']} MB/s", "DiskBenchmark:SeqRead"),
            )
            primary_disk.add_reading(
                "seq_write_speed",
                VerifiedValue.from_single(f"{bench_res['seq_write_mb_s']} MB/s", "DiskBenchmark:SeqWrite"),
            )
            primary_disk.add_reading(
                "random_4k_iops",
                VerifiedValue.from_single(
                    f"R: {bench_res['random_4k_read_iops']} / W: {bench_res['random_4k_write_iops']} IOPS",
                    "DiskBenchmark:Random4K",
                ),
            )
            self.module_completed.emit("bench_disk", primary_disk)
        else:
            self.module_completed.emit(
                "bench_disk",
                ModuleResult("bench_disk", "Disk Speed Benchmark", Status.WARNING, 80, warnings=[str(bench_res.get("error_message") or "Skipped")]),
            )
        self.scan_progress.emit(min(99, int(((base_idx + 1) / total_steps) * 100)))

        # 2. RAM Pattern Integrity Test -> attach to ram module
        self.module_started.emit("bench_ram", "Memory Bit-Pattern Test")
        mem_res = run_memory_pattern_test(
            test_size_mb=min(128, max(32, self._config.memory_test_mb)),
            progress_callback=lambda _p, msg: self.status_message.emit(msg),
            cancel_check=self._is_cancelled,
        )
        if self._cancelled:
            return
        ram_mod = next((r for r in results if r.module_name == "ram"), None)
        if ram_mod:
            err_cnt = mem_res.get("error_count", 0)
            patterns = ", ".join(mem_res.get("patterns_tested", []))
            ram_mod.add_reading(
                "memory_pattern_test",
                VerifiedValue(
                    value=f"{'Passed' if mem_res.get('passed') else 'FAILED'} ({err_cnt} errors • {patterns})",
                    sources=[DataSource("MemoryPatternTest", mem_res)],
                    confidence=Confidence.HIGH,
                ),
            )
            if not mem_res.get("passed"):
                ram_mod.add_error(f"RAM integrity test detected {err_cnt} bit error(s)!")
                ram_mod.deduct_score(40)
            ram_mod.finalize(ram_mod.test_duration + float(mem_res.get("duration_s", 0.0)))
            self.module_completed.emit("bench_ram", ram_mod)
        self.scan_progress.emit(min(99, int(((base_idx + 2) / total_steps) * 100)))

        # 3. CPU Stress & Thermal Throttling Test -> attach to cpu module
        self.module_started.emit("bench_cpu", "CPU Stress & Throttling")
        stress_dur = min(60, max(10, self._config.cpu_stress_duration_s))
        cpu_res = run_cpu_stress_test(
            duration_s=stress_dur,
            progress_callback=lambda _p, msg, _s: self.status_message.emit(msg),
            cancel_check=self._is_cancelled,
            emergency_stop_c=self._config.thermal_emergency_stop_c,
        )
        if self._cancelled:
            return
        cpu_mod = next((r for r in results if r.module_name == "cpu"), None)
        if cpu_mod:
            cpu_mod.add_reading(
                "cpu_stress_verdict",
                VerifiedValue(
                    value=cpu_res.get("verdict", "Completed"),
                    sources=[DataSource(f"CPUStress ({stress_dur}s)", {
                        "avg_mhz": cpu_res.get("avg_clock_mhz"),
                        "max_temp_c": cpu_res.get("max_temperature_c"),
                        "drop_pct": cpu_res.get("clock_drop_pct"),
                    })],
                    confidence=Confidence.HIGH,
                ),
            )
            if cpu_res.get("emergency_aborted"):
                cpu_mod.add_error(f"CPU emergency thermal abort at {cpu_res.get('max_temperature_c')}°C!")
                cpu_mod.deduct_score(35)
            elif cpu_res.get("throttling_detected"):
                cpu_mod.add_warning(f"Thermal throttling detected ({cpu_res.get('clock_drop_pct')}% clock drop under load).")
                cpu_mod.deduct_score(15)
            cpu_mod.finalize(cpu_mod.test_duration + stress_dur)
            self.module_completed.emit("bench_cpu", cpu_mod)
        self.scan_progress.emit(100)

    def _build_sequence(self) -> list[tuple[str, str, Callable]]:
        """Construct the ordered list of checks based on active configuration."""
        all_checks: list[tuple[str, str, Callable]] = [
            ("system_identity", "System Identity", self._hal.read_system_identity),
            ("battery", "Battery", self._hal.read_battery),
            ("storage", "Storage", self._hal.read_storage),
            ("ram", "RAM", self._hal.read_ram),
            ("cpu", "CPU", self._hal.read_cpu),
            ("gpu", "GPU", self._hal.read_gpu),
            ("display", "Display", self._hal.read_display),
            ("thermals", "Thermals & Fans", self._hal.read_thermals),
            ("security", "Security & Locks", self._hal.read_security),
            ("input_io", "Input & Peripherals", self._hal.read_input),
        ]
        enabled = set(self._config.enabled_modules)
        return [c for c in all_checks if c[0] in enabled]


class ScanOrchestrator(QObject):
    """High-level orchestrator managing scan execution and signal forwarding."""

    module_started = Signal(str, str)
    module_completed = Signal(str, object)
    module_error = Signal(str, str)
    status_message = Signal(str)
    scan_progress = Signal(int)
    scan_completed = Signal(list)
    scan_cancelled = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._worker: ScanWorker | None = None
        self._hal: HardwareReaderInterface | None = None

    @property
    def is_running(self) -> bool:
        """True if a scan is currently active."""
        return self._worker is not None and self._worker.isRunning()

    def start_scan(self, config: ScanConfig) -> None:
        """Start a new scan job in a background thread."""
        if self.is_running:
            logger.warning("Scan requested while another scan is already running.")
            return

        if self._hal is None:
            self._hal = create_hal()

        self._worker = ScanWorker(self._hal, config)
        self._worker.module_started.connect(self.module_started)
        self._worker.module_completed.connect(self.module_completed)
        self._worker.module_error.connect(self.module_error)
        self._worker.status_message.connect(self.status_message)
        self._worker.scan_progress.connect(self.scan_progress)
        self._worker.scan_completed.connect(self._on_worker_completed)
        self._worker.scan_cancelled.connect(self._on_worker_cancelled)

        self._worker.start()

    def cancel_scan(self) -> None:
        """Cancel the active scan job."""
        if self._worker and self._worker.isRunning():
            self._worker.cancel()

    def _on_worker_completed(self, results: list[ModuleResult]) -> None:
        self.scan_completed.emit(results)
        self._worker = None

    def _on_worker_cancelled(self) -> None:
        self.scan_cancelled.emit()
        self._worker = None
