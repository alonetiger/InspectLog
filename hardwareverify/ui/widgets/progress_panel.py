"""Scan progress panel displaying clean minimal module status rows."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.ui.theme import ThemeManager


class ModuleProgressItem(QFrame):
    """Compact row displaying the state of a single module during a scan."""

    def __init__(self, module_name: str, display_name: str, icon: str = "●", parent=None) -> None:
        super().__init__(parent)
        self.module_name = module_name
        self._state = "pending"
        self.setObjectName("cardFrame")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(12)

        self.dot_lbl = QLabel("○")
        self.dot_lbl.setFixedWidth(18)
        self.dot_lbl.setStyleSheet("font-size: 13px; font-weight: 800;")
        layout.addWidget(self.dot_lbl)

        self.name_lbl = QLabel(display_name)
        self.name_lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        layout.addWidget(self.name_lbl)

        layout.addStretch()

        self.status_lbl = QLabel("Pending")
        self.status_lbl.setObjectName("textMuted")
        layout.addWidget(self.status_lbl)

    def set_status(self, status: str, detail: str | None = None) -> None:
        self._state = status
        c = ThemeManager.get_colors()
        if status == "running":
            self.dot_lbl.setText("●")
            self.dot_lbl.setStyleSheet(f"color: {c['accent_secondary']}; font-size: 13px; font-weight: 800;")
            self.status_lbl.setText(detail or "Running")
            self.status_lbl.setStyleSheet(f"color: {c['accent_secondary']}; font-weight: 700; font-size: 12px;")
        elif status == "completed":
            self.dot_lbl.setText("✓")
            self.dot_lbl.setStyleSheet(f"color: {c['accent_success']}; font-size: 13px; font-weight: 800;")
            self.status_lbl.setText(detail or "Done")
            self.status_lbl.setStyleSheet(f"color: {c['accent_success']}; font-weight: 700; font-size: 12px;")
        elif status == "warning":
            self.dot_lbl.setText("!")
            self.dot_lbl.setStyleSheet(f"color: {c['accent_warning']}; font-size: 13px; font-weight: 800;")
            self.status_lbl.setText(detail or "Warning")
            self.status_lbl.setStyleSheet(f"color: {c['accent_warning']}; font-weight: 700; font-size: 12px;")
        elif status == "failed":
            self.dot_lbl.setText("×")
            self.dot_lbl.setStyleSheet(f"color: {c['accent_danger']}; font-size: 14px; font-weight: 800;")
            self.status_lbl.setText(detail or "Failed")
            self.status_lbl.setStyleSheet(f"color: {c['accent_danger']}; font-weight: 700; font-size: 12px;")
        else:
            self.dot_lbl.setText("○")
            self.dot_lbl.setStyleSheet(f"color: {c['text_muted']}; font-size: 13px;")
            self.status_lbl.setText("Pending")
            self.status_lbl.setStyleSheet(f"color: {c['text_muted']}; font-weight: 500; font-size: 12px;")

    def refresh_theme(self) -> None:
        self.set_status(self._state)


class ProgressPanel(QWidget):
    """Panel with overall progress bar and list of all module tasks."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._items: dict[str, ModuleProgressItem] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.detail_lbl = QLabel("Preparing hardware inspection...")
        self.detail_lbl.setObjectName("textSecondary")
        self.detail_lbl.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.detail_lbl)

        self.list_container = QVBoxLayout()
        self.list_container.setSpacing(7)
        layout.addLayout(self.list_container)

    def set_modules(self, modules: list[tuple[str, str, str]]) -> None:
        for item in self._items.values():
            self.list_container.removeWidget(item)
            item.deleteLater()
        self._items.clear()

        for mod_name, disp_name, icon in modules:
            item = ModuleProgressItem(mod_name, disp_name, icon)
            self._items[mod_name] = item
            self.list_container.addWidget(item)

        self.detail_lbl.setText("Starting hardware readers...")

    def _resolve_key(self, module_name: str) -> str | None:
        if module_name in self._items:
            return module_name
        for k in self._items:
            if module_name.startswith(k):
                return k
        return None

    def set_module_running(self, module_name: str, detail: str | None = None) -> None:
        key = self._resolve_key(module_name)
        if key:
            self._items[key].set_status("running", detail=detail)

    def set_module_completed(self, module_name: str, has_warnings: bool = False, has_errors: bool = False) -> None:
        key = self._resolve_key(module_name)
        if key:
            if has_errors:
                self._items[key].set_status("failed")
            elif has_warnings:
                self._items[key].set_status("warning")
            else:
                self._items[key].set_status("completed")

    def set_detail(self, text: str) -> None:
        self.detail_lbl.setText(text)

    def set_progress(self, pct: int) -> None:
        self.progress_bar.setValue(max(0, min(100, pct)))

    def refresh_theme(self) -> None:
        for item in self._items.values():
            item.refresh_theme()
