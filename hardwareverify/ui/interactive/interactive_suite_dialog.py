"""Interactive Diagnostics Suite Hub containing all guided hardware testing modules."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.core.models import Confidence, DataSource, ModuleResult, VerifiedValue
from hardwareverify.infra.logging import get_logger
from hardwareverify.ui.interactive.display_test_window import DisplayTestResult, DisplayTestWindow
from hardwareverify.ui.interactive.keyboard_test_widget import KeyboardTestWidget
from hardwareverify.ui.interactive.mic_test_widget import MicTestWidget
from hardwareverify.ui.interactive.mouse_test_widget import MouseTestWidget
from hardwareverify.ui.interactive.speaker_test_widget import SpeakerTestWidget
from hardwareverify.ui.interactive.usb_port_widget import USBPortWidget
from hardwareverify.ui.interactive.webcam_test_widget import WebcamTestWidget

logger = get_logger("interactive_suite")


class InteractiveSuiteDialog(QDialog):
    """Unified modal container for all interactive and guided hardware tests."""

    suite_completed = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Inspect Log — Guided Interactive Diagnostics")
        self.resize(920, 680)
        self.setMinimumSize(800, 580)
        self._display_result: DisplayTestResult | None = None
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)
        main_layout.setContentsMargins(20, 20, 20, 20)

        top_bar = QHBoxLayout()
        lbl_header = QLabel("Guided Interactive Diagnostics")
        lbl_header.setStyleSheet("font-size: 20px; font-weight: 800;")
        top_bar.addWidget(lbl_header)
        top_bar.addStretch()

        self.btn_done = QPushButton("✓ Save & Return")
        self.btn_done.clicked.connect(self._finish_suite)
        top_bar.addWidget(self.btn_done)
        main_layout.addLayout(top_bar)

        self.tabs = QTabWidget(self)

        self.tab_display = self._build_display_tab()
        self.tabs.addTab(self.tab_display, "Display")

        self.tab_keyboard = KeyboardTestWidget(self)
        self.tabs.addTab(self.tab_keyboard, "Keyboard")

        self.tab_mouse = MouseTestWidget(self)
        self.tabs.addTab(self.tab_mouse, "Mouse")

        self.tab_speakers = SpeakerTestWidget(self)
        self.tabs.addTab(self.tab_speakers, "Speakers")

        self.tab_mic = MicTestWidget(self)
        self.tabs.addTab(self.tab_mic, "Mic")

        self.tab_webcam = WebcamTestWidget(self)
        self.tabs.addTab(self.tab_webcam, "Webcam")

        self.tab_usb = USBPortWidget(self)
        self.tabs.addTab(self.tab_usb, "USB")

        main_layout.addWidget(self.tabs, 1)

    def _build_display_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        lbl_title = QLabel("Fullscreen Display Quality & Pixel Inspection")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_title)

        desc = QLabel(
            "The display diagnostic switches your screen to full-screen solid RGB, pure black, "
            "pure white, 50% grey, and smooth 256-level greyscale gradients. "
            "This lets you detect stuck pixels, dead subpixels, edge backlight bleed, and color banding.\n\n"
            "Press [Space] to advance slides, [P] to pass, [F] to flag defects, [H] to toggle HUD, and [Esc] to exit."
        )
        desc.setObjectName("textSecondary")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        card = QFrame()
        card.setObjectName("vitalBadge")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 22, 22, 22)
        card_layout.setSpacing(14)

        self.btn_launch_display = QPushButton("🖥️ Launch Fullscreen Display Test")
        self.btn_launch_display.clicked.connect(self._launch_display_test)
        card_layout.addWidget(self.btn_launch_display, alignment=Qt.AlignmentFlag.AlignLeft)

        self.lbl_disp_status = QLabel("Status: Not Executed Yet")
        self.lbl_disp_status.setObjectName("textSecondary")
        card_layout.addWidget(self.lbl_disp_status)

        layout.addWidget(card)
        layout.addStretch()
        return widget

    def _launch_display_test(self) -> None:
        self._display_result = DisplayTestWindow.execute_test(self)
        if self._display_result:
            summary = self._display_result.summary_text()
            self.lbl_disp_status.setText(f"Status: {summary}")
            if self._display_result.passed:
                self.lbl_disp_status.setStyleSheet("color: #10B981; font-size: 13px; font-weight: 700;")
            else:
                self.lbl_disp_status.setStyleSheet("color: #EF4444; font-size: 13px; font-weight: 700;")

    def _stop_hardware_streams(self) -> None:
        """Stop active camera, microphone, and USB polling timer so nothing leaks on close."""
        for widget, method in (
            (self.tab_webcam, "_stop_camera"),
            (self.tab_mic, "_stop_monitoring"),
        ):
            try:
                getattr(widget, method)()
            except Exception:
                pass
        try:
            self.tab_usb.stop_polling()
        except Exception:
            pass

    def _finish_suite(self) -> None:
        results = self.collect_all_results()
        self._stop_hardware_streams()
        self.suite_completed.emit(results)
        self.accept()

    def done(self, result: int) -> None:
        self._stop_hardware_streams()
        super().done(result)

    def closeEvent(self, event) -> None:
        self._stop_hardware_streams()
        super().closeEvent(event)

    def collect_all_results(self) -> dict[str, Any]:
        """Collect structured verification summaries across all test tabs."""
        return {
            "display": self._display_result.summary_text() if self._display_result else "Not Tested",
            "keyboard": self.tab_keyboard.get_test_summary(),
            "mouse": self.tab_mouse.get_test_summary(),
            "speakers": self.tab_speakers.get_test_summary(),
            "microphone": self.tab_mic.get_test_summary(),
            "webcam": self.tab_webcam.get_test_summary(),
            "usb_ports": self.tab_usb.get_test_summary(),
        }

    def apply_results_to_modules(
        self,
        display_results: list[ModuleResult],
        input_result: ModuleResult,
    ) -> None:
        """Update live ModuleResult objects with the outcomes of interactive testing."""
        all_data = self.collect_all_results()

        for dr in display_results:
            if self._display_result and self._display_result.completed:
                if self._display_result.passed:
                    dr.readings["pixel_defect_test"] = VerifiedValue(
                        value="Passed (0 defects detected across 7 patterns)",
                        confidence=Confidence.HIGH,
                        sources=[DataSource(name="DisplayTestWindow", raw_value="User verified 7/7 patterns")],
                    )
                else:
                    dr.readings["pixel_defect_test"] = VerifiedValue(
                        value=f"Defects Flagged ({len(self._display_result.defects)}): {', '.join(self._display_result.defects)}",
                        confidence=Confidence.HIGH,
                        sources=[DataSource(name="DisplayTestWindow", raw_value=self._display_result.defects)],
                    )
                    dr.deduct_score(25, f"Display defects reported: {', '.join(self._display_result.defects)}")
                dr.finalize(dr.test_duration)

        kb = all_data["keyboard"]
        mouse = all_data["mouse"]
        spk = all_data["speakers"]
        mic = all_data["microphone"]
        cam = all_data["webcam"]
        usb = all_data["usb_ports"]

        summary_parts = []
        if kb.get("passed"):
            summary_parts.append(f"Keyboard ({kb['verified_keys']} keys)")
        if mouse.get("passed"):
            summary_parts.append("Mouse/Touchpad")
        if spk.get("passed"):
            summary_parts.append("Stereo Speakers")
        if mic.get("passed"):
            summary_parts.append("Microphone")
        if cam.get("passed"):
            summary_parts.append("Webcam")
        if usb.get("passed"):
            summary_parts.append(f"USB ({usb['verified_ports_count']} ports)")

        if summary_parts:
            input_result.readings["interactive_tests"] = VerifiedValue(
                value=f"Verified: {', '.join(summary_parts)}",
                confidence=Confidence.HIGH,
                sources=[DataSource(name="InteractiveSuite", raw_value=all_data)],
            )
            input_result.finalize(input_result.test_duration)
