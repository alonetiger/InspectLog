"""In-app Scan History and side-by-side Snapshot Comparison dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hardwareverify.infra.history import ScanHistoryStore, ScanSnapshotMeta
from hardwareverify.ui.theme import ThemeManager


class ScanHistoryDialog(QDialog):
    """Browse saved hardware scans, reload any report in-app, or compare two snapshots."""

    snapshot_selected = Signal(list, dict)  # (list[ModuleResult], metadata dict)

    def __init__(self, store: ScanHistoryStore | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store or ScanHistoryStore()
        self._snapshots: list[ScanSnapshotMeta] = []

        self.setWindowTitle("Inspect Log — Scan History & Comparison")
        self.resize(820, 560)
        self.setMinimumSize(700, 440)

        self._setup_ui()
        self._reload_table()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Local Scan History")
        title.setStyleSheet("font-size: 20px; font-weight: 800;")
        title_col.addWidget(title)

        sub = QLabel(
            "Every completed scan is saved locally so you can revisit reports or compare two scans "
            "to spot swapped parts, battery wear changes, or drive aging."
        )
        sub.setObjectName("textSecondary")
        sub.setWordWrap(True)
        title_col.addWidget(sub)
        header.addLayout(title_col, 1)
        layout.addLayout(header)

        # History Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Timestamp", "Device", "Serial", "Type", "Score", "Verdict"]
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(lambda _: self._open_selected())
        layout.addWidget(self.table, 1)

        # Comparison Panel (hidden until two scans compared)
        self.diff_card = QFrame()
        self.diff_card.setObjectName("cardFrame")
        self.diff_card.setVisible(False)
        diff_layout = QVBoxLayout(self.diff_card)
        diff_layout.setContentsMargins(14, 12, 14, 12)
        diff_layout.setSpacing(8)

        self.diff_title = QLabel("Comparison")
        self.diff_title.setObjectName("warmAccentText")
        diff_layout.addWidget(self.diff_title)

        self.diff_table = QTableWidget(0, 4)
        self.diff_table.setHorizontalHeaderLabels(["Component", "Metric", "Older Scan", "Newer Scan"])
        self.diff_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.diff_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.diff_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.diff_table.setMaximumHeight(200)
        diff_layout.addWidget(self.diff_table)
        layout.addWidget(self.diff_card)

        # Hint + Actions
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        hint = QLabel("Tip: Hold Ctrl and click 2 rows to compare.")
        hint.setObjectName("textMuted")
        btn_row.addWidget(hint)
        btn_row.addStretch()

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setObjectName("subtleButton")
        self.btn_delete.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.btn_delete)

        self.btn_compare = QPushButton("Compare Selected (2)")
        self.btn_compare.setObjectName("secondaryButton")
        self.btn_compare.clicked.connect(self._compare_selected)
        btn_row.addWidget(self.btn_compare)

        self.btn_open = QPushButton("Open Report In-App")
        self.btn_open.clicked.connect(self._open_selected)
        btn_row.addWidget(self.btn_open)

        layout.addLayout(btn_row)

    def _reload_table(self) -> None:
        c = ThemeManager.get_colors()
        self._snapshots = self._store.list_snapshots()
        self.table.setRowCount(len(self._snapshots))

        for row, s in enumerate(self._snapshots):
            self.table.setItem(row, 0, QTableWidgetItem(s.timestamp))
            self.table.setItem(row, 1, QTableWidgetItem(s.device_name))
            self.table.setItem(row, 2, QTableWidgetItem(s.serial_number))
            self.table.setItem(row, 3, QTableWidgetItem(s.scan_type))

            score_item = QTableWidgetItem(f"{s.overall_score}/100")
            score_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 4, score_item)

            v_item = QTableWidgetItem(s.verdict)
            v_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if s.verdict == "HIGH":
                v_item.setForeground(QColor(c["accent_success"]))
            elif s.verdict == "MODERATE":
                v_item.setForeground(QColor(c["accent_warning"]))
            else:
                v_item.setForeground(QColor(c["accent_danger"]))
            self.table.setItem(row, 5, v_item)

        has_rows = len(self._snapshots) > 0
        self.btn_open.setEnabled(has_rows)
        self.btn_delete.setEnabled(has_rows)
        self.btn_compare.setEnabled(len(self._snapshots) >= 2)

    def _selected_indices(self) -> list[int]:
        return sorted({idx.row() for idx in self.table.selectedIndexes()})

    def _open_selected(self) -> None:
        rows = self._selected_indices()
        if not rows:
            return
        meta = self._snapshots[rows[0]]
        loaded = self._store.load_snapshot(meta.snapshot_id)
        if not loaded:
            QMessageBox.warning(self, "Error", "Could not load selected scan snapshot.")
            return
        raw_meta, modules = loaded
        self.snapshot_selected.emit(modules, raw_meta)
        self.accept()

    def _compare_selected(self) -> None:
        rows = self._selected_indices()
        if len(rows) != 2:
            QMessageBox.information(
                self, "Select Two Scans",
                "Hold Ctrl and select exactly 2 scan rows to compare them side by side."
            )
            return

        # list_snapshots() is newest-first, so rows[0] is newer and rows[1] is older
        newer_meta = self._snapshots[rows[0]]
        older_meta = self._snapshots[rows[1]]

        older_loaded = self._store.load_snapshot(older_meta.snapshot_id)
        newer_loaded = self._store.load_snapshot(newer_meta.snapshot_id)
        if not older_loaded or not newer_loaded:
            QMessageBox.warning(self, "Error", "Could not load one of the selected snapshots.")
            return

        diff_rows = self._store.compare_snapshots(older_loaded[1], newer_loaded[1])
        changes = sum(1 for d in diff_rows if d.changed)
        c = ThemeManager.get_colors()

        self.diff_title.setText(
            f"Comparing {older_meta.timestamp} → {newer_meta.timestamp}  ({changes} change(s) detected)"
        )
        self.diff_table.setRowCount(len(diff_rows))
        for i, d in enumerate(diff_rows):
            self.diff_table.setItem(i, 0, QTableWidgetItem(d.component))
            self.diff_table.setItem(i, 1, QTableWidgetItem(d.metric))
            old_it = QTableWidgetItem(d.older_value)
            new_it = QTableWidgetItem(d.newer_value)
            if d.changed:
                new_it.setForeground(QColor(c["accent_warning"]))
            self.diff_table.setItem(i, 2, old_it)
            self.diff_table.setItem(i, 3, new_it)

        self.diff_card.setVisible(True)

    def _delete_selected(self) -> None:
        rows = self._selected_indices()
        if not rows:
            return
        reply = QMessageBox.question(
            self,
            "Delete Snapshot(s)",
            f"Delete {len(rows)} selected scan record(s) from local history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for r in rows:
            self._store.delete_snapshot(self._snapshots[r].snapshot_id)
        self.diff_card.setVisible(False)
        self._reload_table()
