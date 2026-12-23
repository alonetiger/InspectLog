"""Interactive Webcam preview and image sensor diagnostic widget (zero-blue, theme-aware)."""

from __future__ import annotations

from typing import Any

from PySide6.QtMultimedia import (
    QCamera,
    QCameraDevice,
    QMediaCaptureSession,
    QMediaDevices,
)
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.infra.logging import get_logger
from hardwareverify.ui.theme import ThemeManager

logger = get_logger("webcam_test_widget")


class WebcamTestWidget(QWidget):
    """Webcam video feed and sensor verification tab."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._camera: QCamera | None = None
        self._capture_session: QMediaCaptureSession | None = None
        self._verified = False
        self._devices: list[QCameraDevice] = []
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(16, 16, 16, 16)

        lbl_title = QLabel("Webcam & Video Sensor Diagnostic")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_title)

        desc = QLabel(
            "Select your camera device below and click 'Start Camera' to verify optical focus, "
            "color reproduction, and driver video capture pipeline."
        )
        desc.setObjectName("textSecondary")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        dev_row = QHBoxLayout()
        lbl_dev = QLabel("Camera Device:")
        lbl_dev.setStyleSheet("font-weight: 600;")
        dev_row.addWidget(lbl_dev)

        self.cmb_cameras = QComboBox()
        self.cmb_cameras.setMinimumWidth(260)
        self._populate_cameras()
        dev_row.addWidget(self.cmb_cameras, 1)

        self.btn_toggle = QPushButton("Start Camera")
        self.btn_toggle.clicked.connect(self._toggle_camera)
        dev_row.addWidget(self.btn_toggle)
        layout.addLayout(dev_row)

        self.viewport_frame = QFrame()
        self.viewport_frame.setObjectName("vitalBadge")
        viewport_layout = QVBoxLayout(self.viewport_frame)
        viewport_layout.setContentsMargins(6, 6, 6, 6)

        self.video_widget = QVideoWidget(self.viewport_frame)
        self.video_widget.setMinimumSize(480, 270)
        viewport_layout.addWidget(self.video_widget)
        layout.addWidget(self.viewport_frame, 1)

        act_row = QHBoxLayout()
        self.btn_pass = QPushButton("✓ Camera Verified (Video OK)")
        self.btn_pass.setObjectName("softPassButton")
        self.btn_pass.clicked.connect(self._mark_verified)
        act_row.addWidget(self.btn_pass)

        self.btn_fail = QPushButton("✕ Camera Defect / Blank Feed")
        self.btn_fail.setObjectName("softDangerButton")
        self.btn_fail.clicked.connect(self._mark_failed)
        act_row.addWidget(self.btn_fail)

        act_row.addStretch()

        self.lbl_verdict = QLabel("Verdict: Pending Test")
        self.lbl_verdict.setObjectName("textSecondary")
        act_row.addWidget(self.lbl_verdict)
        layout.addLayout(act_row)

    def _populate_cameras(self) -> None:
        try:
            self._devices = QMediaDevices.videoInputs()
            self.cmb_cameras.clear()
            for dev in self._devices:
                self.cmb_cameras.addItem(dev.description(), dev)
            if not self._devices:
                self.cmb_cameras.addItem("No video input devices detected", None)
                self.btn_toggle.setEnabled(False)
        except Exception as e:
            logger.warning("Failed to list video inputs: %s", e)

    def _toggle_camera(self) -> None:
        if self._camera and self._camera.isActive():
            self._stop_camera()
        else:
            self._start_camera()

    def _start_camera(self) -> None:
        idx = self.cmb_cameras.currentIndex()
        if idx < 0 or not self._devices:
            return
        device: QCameraDevice = self._devices[idx]
        try:
            self._camera = QCamera(device, self)
            self._capture_session = QMediaCaptureSession(self)
            self._capture_session.setCamera(self._camera)
            self._capture_session.setVideoOutput(self.video_widget)
            self._camera.start()

            self.btn_toggle.setText("Stop Camera")
            self.btn_toggle.setObjectName("dangerButton")
            self.btn_toggle.style().unpolish(self.btn_toggle)
            self.btn_toggle.style().polish(self.btn_toggle)
        except Exception as e:
            logger.error("Failed to start camera: %s", e)
            self.lbl_verdict.setText(f"Error: {e}")

    def _stop_camera(self) -> None:
        if self._camera:
            try:
                self._camera.stop()
            except Exception:
                pass
            self._camera = None
            self._capture_session = None

        self.btn_toggle.setText("Start Camera")
        self.btn_toggle.setObjectName("")
        self.btn_toggle.style().unpolish(self.btn_toggle)
        self.btn_toggle.style().polish(self.btn_toggle)

    def _mark_verified(self) -> None:
        c = ThemeManager.get_colors()
        self._verified = True
        self.lbl_verdict.setText("Verdict: ✓ Camera Verified Working")
        self.lbl_verdict.setStyleSheet(f"color: {c['accent_success']}; font-size: 13px; font-weight: 700;")

    def _mark_failed(self) -> None:
        c = ThemeManager.get_colors()
        self._verified = False
        self.lbl_verdict.setText("Verdict: ✕ Camera Defect Reported")
        self.lbl_verdict.setStyleSheet(f"color: {c['accent_danger']}; font-size: 13px; font-weight: 700;")

    def closeEvent(self, event) -> None:
        self._stop_camera()
        super().closeEvent(event)

    def get_test_summary(self) -> dict[str, Any]:
        return {
            "camera_count": len(self._devices),
            "camera_name": self.cmb_cameras.currentText(),
            "passed": self._verified,
        }
