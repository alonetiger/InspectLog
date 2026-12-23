"""Real-time Live Hardware Monitor dialog showing live CPU, RAM, Disk, Network, Battery & GPU."""

from __future__ import annotations

import time
import warnings

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.ui.theme import ThemeManager

with warnings.catch_warnings():
    warnings.simplefilter("ignore", FutureWarning)
    try:
        import pynvml
        HAS_PYNVML = True
    except ImportError:
        HAS_PYNVML = False


def _format_uptime(boot_time: float) -> str:
    elapsed = max(0, int(time.time() - boot_time))
    days, rem = divmod(elapsed, 86400)
    hours, rem = divmod(rem, 3600)
    mins, _ = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {mins}m"
    return f"{hours}h {mins}m"


class _MetricTile(QFrame):
    """Compact live metric card with progress bar and subtitle."""

    def __init__(self, icon: str, title: str, show_bar: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cardFrame")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        lbl = QLabel(f"{icon}  {title}")
        lbl.setObjectName("textSecondary")
        lbl.setStyleSheet("font-size: 12px; font-weight: 700;")
        hdr.addWidget(lbl)
        hdr.addStretch()

        self.val_lbl = QLabel("—")
        self.val_lbl.setStyleSheet("font-size: 20px; font-weight: 800;")
        hdr.addWidget(self.val_lbl)
        layout.addLayout(hdr)

        self.bar: QProgressBar | None = None
        if show_bar:
            self.bar = QProgressBar()
            self.bar.setRange(0, 100)
            self.bar.setValue(0)
            self.bar.setTextVisible(False)
            self.bar.setFixedHeight(8)
            layout.addWidget(self.bar)

        self.sub_lbl = QLabel("Reading sensors...")
        self.sub_lbl.setObjectName("textMuted")
        self.sub_lbl.setWordWrap(True)
        layout.addWidget(self.sub_lbl)


class LiveMonitorDialog(QDialog):
    """Live telemetry dashboard refreshing every 1.2 seconds using real OS counters."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Inspect Log — Live Hardware Monitor")
        self.resize(760, 520)
        self.setMinimumSize(640, 440)

        self._last_disk = psutil.disk_io_counters()
        self._last_net = psutil.net_io_counters()
        self._last_ts = time.perf_counter()
        self._boot_time = psutil.boot_time()
        self._nvml_handle = None
        self._init_nvml()

        self._setup_ui()

        # Prime cpu_percent delta
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

        self._timer = QTimer(self)
        self._timer.setInterval(1200)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    def _init_nvml(self) -> None:
        if not HAS_PYNVML:
            return
        try:
            pynvml.nvmlInit()
            if pynvml.nvmlDeviceGetCount() > 0:
                self._nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        except Exception:
            self._nvml_handle = None

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        title = QLabel("Live Hardware Monitor")
        title.setStyleSheet("font-size: 20px; font-weight: 800;")
        t_col.addWidget(title)

        sub = QLabel("Real-time OS & driver telemetry • Updates every 1.2s • Zero simulated values")
        sub.setObjectName("textSecondary")
        t_col.addWidget(sub)
        hdr.addLayout(t_col, 1)

        self.live_badge = QLabel("● LIVE")
        self.live_badge.setObjectName("adminBadgeOk")
        hdr.addWidget(self.live_badge)
        layout.addLayout(hdr)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)

        self.tile_cpu = _MetricTile("•", "CPU Usage", show_bar=True)
        self.tile_ram = _MetricTile("•", "Memory (RAM)", show_bar=True)
        self.tile_disk = _MetricTile("•", "Disk Activity", show_bar=False)
        self.tile_net = _MetricTile("•", "Network I/O", show_bar=False)
        self.tile_bat = _MetricTile("•", "Battery Power", show_bar=True)
        self.tile_gpu = _MetricTile("•", "NVIDIA GPU", show_bar=True)

        grid.addWidget(self.tile_cpu, 0, 0)
        grid.addWidget(self.tile_ram, 0, 1)
        grid.addWidget(self.tile_disk, 1, 0)
        grid.addWidget(self.tile_net, 1, 1)
        grid.addWidget(self.tile_bat, 2, 0)
        grid.addWidget(self.tile_gpu, 2, 1)
        layout.addLayout(grid)

        # Footer system info row
        footer = QHBoxLayout()
        self.lbl_sys = QLabel("Uptime: —  •  Processes: —")
        self.lbl_sys.setObjectName("textMuted")
        footer.addWidget(self.lbl_sys)
        footer.addStretch()

        self.btn_close = QPushButton("Close Monitor")
        self.btn_close.setObjectName("secondaryButton")
        self.btn_close.clicked.connect(self.accept)
        footer.addWidget(self.btn_close)
        layout.addLayout(footer)

    def _refresh(self) -> None:
        now = time.perf_counter()
        dt = max(0.1, now - self._last_ts)
        self._last_ts = now
        c = ThemeManager.get_colors()

        # CPU
        cpu_pct = psutil.cpu_percent(interval=None)
        per_core = psutil.cpu_percent(interval=None, percpu=True)
        freq = psutil.cpu_freq()
        freq_txt = f"{int(freq.current)} MHz" if freq and freq.current else "Clock unavailable"
        self.tile_cpu.val_lbl.setText(f"{cpu_pct:.0f}%")
        if self.tile_cpu.bar:
            self.tile_cpu.bar.setValue(int(cpu_pct))
        core_preview = " · ".join(f"{int(p)}%" for p in per_core[:8])
        if len(per_core) > 8:
            core_preview += f" (+{len(per_core) - 8})"
        self.tile_cpu.sub_lbl.setText(f"{freq_txt}  |  Cores: {core_preview}")

        # RAM
        vm = psutil.virtual_memory()
        used_gb = vm.used / (1024 ** 3)
        total_gb = vm.total / (1024 ** 3)
        avail_gb = vm.available / (1024 ** 3)
        self.tile_ram.val_lbl.setText(f"{vm.percent:.0f}%")
        if self.tile_ram.bar:
            self.tile_ram.bar.setValue(int(vm.percent))
        self.tile_ram.sub_lbl.setText(
            f"{used_gb:.1f} / {total_gb:.1f} GB used  •  {avail_gb:.1f} GB available"
        )

        # Disk I/O
        cur_disk = psutil.disk_io_counters()
        if cur_disk and self._last_disk:
            r_mb = (cur_disk.read_bytes - self._last_disk.read_bytes) / dt / (1024 ** 2)
            w_mb = (cur_disk.write_bytes - self._last_disk.write_bytes) / dt / (1024 ** 2)
            self.tile_disk.val_lbl.setText(f"{max(0.0, r_mb + w_mb):.1f} MB/s")
            self.tile_disk.sub_lbl.setText(f"Read: {max(0.0, r_mb):.2f} MB/s  •  Write: {max(0.0, w_mb):.2f} MB/s")
        else:
            self.tile_disk.val_lbl.setText("Unavailable")
            self.tile_disk.sub_lbl.setText("Disk I/O counters not exposed")
        self._last_disk = cur_disk

        # Network I/O
        cur_net = psutil.net_io_counters()
        if cur_net and self._last_net:
            dl_kb = (cur_net.bytes_recv - self._last_net.bytes_recv) / dt / 1024
            ul_kb = (cur_net.bytes_sent - self._last_net.bytes_sent) / dt / 1024
            self.tile_net.val_lbl.setText(f"{max(0.0, dl_kb):.0f} KB/s")
            self.tile_net.sub_lbl.setText(f"↓ {max(0.0, dl_kb):.1f} KB/s  •  ↑ {max(0.0, ul_kb):.1f} KB/s")
        else:
            self.tile_net.val_lbl.setText("Unavailable")
            self.tile_net.sub_lbl.setText("Network counters unavailable")
        self._last_net = cur_net

        # Battery
        bat = psutil.sensors_battery()
        if bat is not None:
            pct = int(bat.percent)
            self.tile_bat.val_lbl.setText(f"{pct}%")
            if self.tile_bat.bar:
                self.tile_bat.bar.setValue(pct)
            state = "Plugged in (AC)" if bat.power_plugged else "Discharging on battery"
            self.tile_bat.sub_lbl.setText(state)
        else:
            self.tile_bat.val_lbl.setText("AC Only")
            if self.tile_bat.bar:
                self.tile_bat.bar.setValue(0)
            self.tile_bat.sub_lbl.setText("No battery detected (desktop / AC system)")

        # GPU (NVIDIA NVML)
        if self._nvml_handle is not None:
            try:
                util = pynvml.nvmlDeviceGetUtilizationRates(self._nvml_handle)
                temp = pynvml.nvmlDeviceGetTemperature(self._nvml_handle, pynvml.NVML_TEMPERATURE_GPU)
                mem = pynvml.nvmlDeviceGetMemoryInfo(self._nvml_handle)
                self.tile_gpu.val_lbl.setText(f"{util.gpu}%")
                if self.tile_gpu.bar:
                    self.tile_gpu.bar.setValue(int(util.gpu))
                self.tile_gpu.sub_lbl.setText(
                    f"Temp: {temp}°C  •  VRAM: {mem.used / (1024**3):.1f}/{mem.total / (1024**3):.1f} GB"
                )
            except Exception:
                self.tile_gpu.val_lbl.setText("Unavailable")
                self.tile_gpu.sub_lbl.setText("NVML telemetry read failed")
        else:
            self.tile_gpu.val_lbl.setText("Unavailable")
            if self.tile_gpu.bar:
                self.tile_gpu.bar.setValue(0)
            self.tile_gpu.sub_lbl.setText("Live GPU telemetry requires NVIDIA NVML driver")

        # Footer
        try:
            proc_count = len(psutil.pids())
        except Exception:
            proc_count = 0
        self.lbl_sys.setText(
            f"Uptime: {_format_uptime(self._boot_time)}  •  Active Processes: {proc_count}  •  "
            f"Source: psutil" + (" + NVML" if self._nvml_handle else "")
        )
        self.live_badge.setStyleSheet(
            f"background-color: {c['accent_success_bg']}; color: {c['accent_success_text']}; "
            f"border: 1px solid {c['accent_primary_border']}; padding: 5px 12px; border-radius: 8px; "
            "font-size: 11px; font-weight: 800;"
        )

    def _stop_timer(self) -> None:
        if self._timer.isActive():
            self._timer.stop()

    def done(self, result: int) -> None:
        self._stop_timer()
        super().done(result)

    def closeEvent(self, event) -> None:
        self._stop_timer()
        super().closeEvent(event)
