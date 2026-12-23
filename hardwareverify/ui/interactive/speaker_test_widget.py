"""Interactive Speaker and Stereo Separation diagnostic widget (zero-blue, theme-aware)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.infra.logging import get_logger
from hardwareverify.ui.interactive.audio_tone_generator import play_channel_tone
from hardwareverify.ui.theme import ThemeManager

logger = get_logger("speaker_test_widget")


class SpeakerTestWidget(QWidget):
    """Audio output and stereo channel separation verification tab."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.left_verified = False
        self.right_verified = False
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(16, 16, 16, 16)

        lbl_title = QLabel("Speaker & Stereo Channel Verification")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_title)

        desc = QLabel(
            "Verify that your laptop speakers or connected headphones produce sound in the correct channel "
            "without distortion, crackling, or channel crosstalk. Click each button below to play a 440 Hz test tone."
        )
        desc.setObjectName("textSecondary")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(18)

        # Left Channel Card
        left_card = QFrame()
        left_card.setObjectName("vitalBadge")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(18, 16, 18, 16)
        left_layout.setSpacing(12)

        lbl_l_icon = QLabel("🔊 Left Channel")
        lbl_l_icon.setObjectName("warmAccentText")
        lbl_l_icon.setStyleSheet("font-size: 15px; font-weight: 700;")
        left_layout.addWidget(lbl_l_icon)

        lbl_l_desc = QLabel("Should play exclusively from the left speaker or left headphone earcup.")
        lbl_l_desc.setObjectName("textSecondary")
        lbl_l_desc.setWordWrap(True)
        left_layout.addWidget(lbl_l_desc)

        self.btn_play_left = QPushButton("▶ Play Left Tone (440 Hz)")
        self.btn_play_left.clicked.connect(self._play_left)
        left_layout.addWidget(self.btn_play_left)

        l_verdict_row = QHBoxLayout()
        self.btn_l_pass = QPushButton("✓ Heard Clearly")
        self.btn_l_pass.setObjectName("softPassButton")
        self.btn_l_pass.clicked.connect(self._mark_left_pass)
        l_verdict_row.addWidget(self.btn_l_pass)

        self.btn_l_fail = QPushButton("✕ Silent / Broken")
        self.btn_l_fail.setObjectName("softDangerButton")
        self.btn_l_fail.clicked.connect(self._mark_left_fail)
        l_verdict_row.addWidget(self.btn_l_fail)
        left_layout.addLayout(l_verdict_row)

        self.lbl_l_status = QLabel("Status: Not Tested")
        self.lbl_l_status.setObjectName("textSecondary")
        left_layout.addWidget(self.lbl_l_status)
        cards_row.addWidget(left_card)

        # Right Channel Card
        right_card = QFrame()
        right_card.setObjectName("vitalBadge")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(18, 16, 18, 16)
        right_layout.setSpacing(12)

        lbl_r_icon = QLabel("🔊 Right Channel")
        lbl_r_icon.setObjectName("warmAccentText")
        lbl_r_icon.setStyleSheet("font-size: 15px; font-weight: 700;")
        right_layout.addWidget(lbl_r_icon)

        lbl_r_desc = QLabel("Should play exclusively from the right speaker or right headphone earcup.")
        lbl_r_desc.setObjectName("textSecondary")
        lbl_r_desc.setWordWrap(True)
        right_layout.addWidget(lbl_r_desc)

        self.btn_play_right = QPushButton("▶ Play Right Tone (440 Hz)")
        self.btn_play_right.clicked.connect(self._play_right)
        right_layout.addWidget(self.btn_play_right)

        r_verdict_row = QHBoxLayout()
        self.btn_r_pass = QPushButton("✓ Heard Clearly")
        self.btn_r_pass.setObjectName("softPassButton")
        self.btn_r_pass.clicked.connect(self._mark_right_pass)
        r_verdict_row.addWidget(self.btn_r_pass)

        self.btn_r_fail = QPushButton("✕ Silent / Broken")
        self.btn_r_fail.setObjectName("softDangerButton")
        self.btn_r_fail.clicked.connect(self._mark_right_fail)
        r_verdict_row.addWidget(self.btn_r_fail)
        right_layout.addLayout(r_verdict_row)

        self.lbl_r_status = QLabel("Status: Not Tested")
        self.lbl_r_status.setObjectName("textSecondary")
        right_layout.addWidget(self.lbl_r_status)
        cards_row.addWidget(right_card)

        layout.addLayout(cards_row)

        both_row = QHBoxLayout()
        self.btn_play_both = QPushButton("▶ Test Stereo Full Center (Both Channels)")
        self.btn_play_both.setObjectName("secondaryButton")
        self.btn_play_both.clicked.connect(self._play_both)
        both_row.addWidget(self.btn_play_both)
        both_row.addStretch()

        self.lbl_overall = QLabel("Overall: Pending channel tests")
        self.lbl_overall.setObjectName("textSecondary")
        both_row.addWidget(self.lbl_overall)
        layout.addLayout(both_row)

    def _play_left(self) -> None:
        c = ThemeManager.get_colors()
        self.lbl_l_status.setText("Status: Playing Left channel...")
        self.lbl_l_status.setStyleSheet(f"color: {c['accent_secondary']}; font-size: 12px; font-weight: 700;")
        play_channel_tone(left=True, right=False)

    def _play_right(self) -> None:
        c = ThemeManager.get_colors()
        self.lbl_r_status.setText("Status: Playing Right channel...")
        self.lbl_r_status.setStyleSheet(f"color: {c['accent_secondary']}; font-size: 12px; font-weight: 700;")
        play_channel_tone(left=False, right=True)

    def _play_both(self) -> None:
        play_channel_tone(left=True, right=True)

    def _mark_left_pass(self) -> None:
        c = ThemeManager.get_colors()
        self.left_verified = True
        self.lbl_l_status.setText("Status: ✓ Left Channel Verified")
        self.lbl_l_status.setStyleSheet(f"color: {c['accent_success']}; font-size: 12px; font-weight: 700;")
        self._update_overall()

    def _mark_left_fail(self) -> None:
        c = ThemeManager.get_colors()
        self.left_verified = False
        self.lbl_l_status.setText("Status: ✕ Left Channel Failed")
        self.lbl_l_status.setStyleSheet(f"color: {c['accent_danger']}; font-size: 12px; font-weight: 700;")
        self._update_overall()

    def _mark_right_pass(self) -> None:
        c = ThemeManager.get_colors()
        self.right_verified = True
        self.lbl_r_status.setText("Status: ✓ Right Channel Verified")
        self.lbl_r_status.setStyleSheet(f"color: {c['accent_success']}; font-size: 12px; font-weight: 700;")
        self._update_overall()

    def _mark_right_fail(self) -> None:
        c = ThemeManager.get_colors()
        self.right_verified = False
        self.lbl_r_status.setText("Status: ✕ Right Channel Failed")
        self.lbl_r_status.setStyleSheet(f"color: {c['accent_danger']}; font-size: 12px; font-weight: 700;")
        self._update_overall()

    def _update_overall(self) -> None:
        c = ThemeManager.get_colors()
        if self.left_verified and self.right_verified:
            self.lbl_overall.setText("Overall: ✓ Stereo Separation Verified")
            self.lbl_overall.setStyleSheet(f"color: {c['accent_success']}; font-size: 13px; font-weight: 700;")
        elif self.left_verified or self.right_verified:
            self.lbl_overall.setText("Overall: ⚠ Partial Verification")
            self.lbl_overall.setStyleSheet(f"color: {c['accent_warning']}; font-size: 13px; font-weight: 700;")

    def get_test_summary(self) -> dict[str, Any]:
        return {
            "left_channel": self.left_verified,
            "right_channel": self.right_verified,
            "passed": self.left_verified and self.right_verified,
        }
