"""Interactive Microphone input diagnostic with multi-format RMS level meter."""

from __future__ import annotations

import math
import struct
from typing import Any

from PySide6.QtCore import QIODevice
from PySide6.QtMultimedia import (
    QAudioDevice,
    QAudioFormat,
    QAudioSource,
    QMediaDevices,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.infra.logging import get_logger
from hardwareverify.ui.theme import ThemeManager

logger = get_logger("mic_test_widget")


class MicLevelBar(QProgressBar):
    """Custom styled RMS audio level meter (emerald -> amber -> red)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRange(0, 100)
        self.setValue(0)
        self.setTextVisible(False)
        self.setFixedHeight(22)
        c = ThemeManager.get_colors()
        self.setStyleSheet(f"""
            QProgressBar {{
                background-color: {c["bg_elevated"]};
                border: 1px solid {c["border_subtle"]};
                border-radius: 6px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #10B981, stop:0.7 #F59E0B, stop:1.0 #EF4444
                );
                border-radius: 5px;
            }}
        """)


class MicTestWidget(QWidget):
    """Microphone real-time input verification tab."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._audio_source: QAudioSource | None = None
        self._io_device: QIODevice | None = None
        self._active_format: QAudioFormat | None = None
        self._peak_level: int = 0
        self._detected_signal: bool = False
        self._manual_verified: bool = False
        self._devices: list[QAudioDevice] = []

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(16, 16, 16, 16)

        lbl_title = QLabel("Microphone Level & Hardware Input Test")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_title)

        desc = QLabel(
            "Select an audio input device below and speak into your microphone. "
            "The live VU meter should bounce in real time as sound is detected."
        )
        desc.setObjectName("textSecondary")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        dev_row = QHBoxLayout()
        lbl_dev = QLabel("Input Device:")
        lbl_dev.setStyleSheet("font-weight: 600;")
        dev_row.addWidget(lbl_dev)

        self.cmb_devices = QComboBox()
        self.cmb_devices.setMinimumWidth(260)
        self._populate_devices()
        dev_row.addWidget(self.cmb_devices, 1)

        self.btn_toggle = QPushButton("Start Mic")
        self.btn_toggle.clicked.connect(self._toggle_monitoring)
        dev_row.addWidget(self.btn_toggle)
        layout.addLayout(dev_row)

        meter_card = QFrame()
        meter_card.setObjectName("vitalBadge")
        meter_layout = QVBoxLayout(meter_card)
        meter_layout.setContentsMargins(18, 16, 18, 16)
        meter_layout.setSpacing(10)

        meter_header = QHBoxLayout()
        lbl_meter_title = QLabel("Live Audio Input Level (RMS)")
        lbl_meter_title.setStyleSheet("font-weight: 600;")
        meter_header.addWidget(lbl_meter_title)
        meter_header.addStretch()

        self.lbl_level_val = QLabel("0%")
        self.lbl_level_val.setObjectName("warmAccentText")
        meter_header.addWidget(self.lbl_level_val)
        meter_layout.addLayout(meter_header)

        self.meter_bar = MicLevelBar(self)
        meter_layout.addWidget(self.meter_bar)

        stats_row = QHBoxLayout()
        self.lbl_peak = QLabel("Peak Level: 0%")
        self.lbl_peak.setObjectName("textMuted")
        stats_row.addWidget(self.lbl_peak)
        stats_row.addStretch()

        self.lbl_status = QLabel("Status: Microphone idle")
        self.lbl_status.setObjectName("textSecondary")
        stats_row.addWidget(self.lbl_status)
        meter_layout.addLayout(stats_row)
        layout.addWidget(meter_card)

        act_row = QHBoxLayout()
        self.btn_pass = QPushButton("✓ Mark Microphone Verified")
        self.btn_pass.setObjectName("softPassButton")
        self.btn_pass.clicked.connect(self._mark_verified)
        act_row.addWidget(self.btn_pass)
        act_row.addStretch()

        self.lbl_verdict = QLabel("Verdict: Pending Test")
        self.lbl_verdict.setObjectName("textSecondary")
        act_row.addWidget(self.lbl_verdict)
        layout.addLayout(act_row)

    def _populate_devices(self) -> None:
        try:
            self._devices = QMediaDevices.audioInputs()
            self.cmb_devices.clear()
            for dev in self._devices:
                self.cmb_devices.addItem(dev.description(), dev)
            if not self._devices:
                self.cmb_devices.addItem("No audio input devices detected", None)
                self.btn_toggle.setEnabled(False)
        except Exception as e:
            logger.warning("Failed to list audio inputs: %s", e)

    def _toggle_monitoring(self) -> None:
        if self._audio_source:
            self._stop_monitoring()
        else:
            self._start_monitoring()

    def _start_monitoring(self) -> None:
        idx = self.cmb_devices.currentIndex()
        if idx < 0 or not self._devices:
            return

        c = ThemeManager.get_colors()
        device: QAudioDevice = self._devices[idx]
        fmt = device.preferredFormat()

        try:
            self._active_format = fmt
            self._audio_source = QAudioSource(device, fmt, self)
            self._audio_source.setBufferSize(4096)
            self._io_device = self._audio_source.start()
            if self._io_device:
                self._io_device.readyRead.connect(self._on_audio_data)

            self.btn_toggle.setText("Stop Mic")
            self.btn_toggle.setObjectName("dangerButton")
            self.btn_toggle.style().unpolish(self.btn_toggle)
            self.btn_toggle.style().polish(self.btn_toggle)

            self.lbl_status.setText("Status: Listening...")
            self.lbl_status.setStyleSheet(f"color: {c['accent_secondary']}; font-size: 12px; font-weight: 700;")
        except Exception as e:
            logger.error("Failed to start audio source: %s", e)
            self.lbl_status.setText(f"Status: Error ({e})")

    def _stop_monitoring(self) -> None:
        if self._audio_source:
            try:
                self._audio_source.stop()
            except Exception:
                pass
            self._audio_source = None
            self._io_device = None
            self._active_format = None

        self.btn_toggle.setText("Start Mic")
        self.btn_toggle.setObjectName("")
        self.btn_toggle.style().unpolish(self.btn_toggle)
        self.btn_toggle.style().polish(self.btn_toggle)
        self.meter_bar.setValue(0)
        self.lbl_level_val.setText("0%")
        self.lbl_status.setText("Status: Stopped")
        self.lbl_status.setStyleSheet("")

    def _compute_rms_norm(self, data: bytes) -> float:
        """Compute normalized RMS amplitude (0.0..1.0) matching the active QAudioFormat."""
        sfmt = self._active_format.sampleFormat() if self._active_format else QAudioFormat.SampleFormat.Int16
        if sfmt == QAudioFormat.SampleFormat.Float and len(data) >= 4:
            n = len(data) // 4
            vals = struct.unpack(f"<{n}f", data[: n * 4])
            return math.sqrt(sum(v * v for v in vals) / n)
        if sfmt == QAudioFormat.SampleFormat.Int32 and len(data) >= 4:
            n = len(data) // 4
            vals = struct.unpack(f"<{n}i", data[: n * 4])
            return math.sqrt(sum((v / 2147483648.0) ** 2 for v in vals) / n)
        if sfmt == QAudioFormat.SampleFormat.UInt8 and len(data) >= 1:
            vals = [(b - 128) / 128.0 for b in data]
            return math.sqrt(sum(v * v for v in vals) / len(vals))
        # Default: Int16
        n = len(data) // 2
        if n == 0:
            return 0.0
        vals = struct.unpack(f"<{n}h", data[: n * 2])
        return math.sqrt(sum((v / 32768.0) ** 2 for v in vals) / n)

    def _on_audio_data(self) -> None:
        if not self._io_device:
            return
        data = self._io_device.readAll().data()
        if len(data) < 4:
            return
        try:
            rms_norm = self._compute_rms_norm(data)
            pct = min(100, int(rms_norm * 100 * 3.0))

            self.meter_bar.setValue(pct)
            self.lbl_level_val.setText(f"{pct}%")

            if pct > self._peak_level:
                self._peak_level = pct
                self.lbl_peak.setText(f"Peak Level: {self._peak_level}%")

            if pct > 15 and not self._detected_signal:
                self._detected_signal = True
                c = ThemeManager.get_colors()
                self.lbl_status.setText("Status: ✓ Signal Detected (Speech / Sound)")
                self.lbl_status.setStyleSheet(f"color: {c['accent_success']}; font-size: 12px; font-weight: 700;")
                self._mark_verified()
        except Exception as e:
            logger.debug("RMS parsing error: %s", e)

    def _mark_verified(self) -> None:
        c = ThemeManager.get_colors()
        self._manual_verified = True
        self.lbl_verdict.setText("Verdict: ✓ Microphone Verified Functional")
        self.lbl_verdict.setStyleSheet(f"color: {c['accent_success']}; font-size: 13px; font-weight: 700;")

    def closeEvent(self, event) -> None:
        self._stop_monitoring()
        super().closeEvent(event)

    def get_test_summary(self) -> dict[str, Any]:
        return {
            "peak_level": self._peak_level,
            "signal_detected": self._detected_signal,
            "passed": self._manual_verified or self._detected_signal or self._peak_level > 10,
        }
