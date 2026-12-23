"""Local scan history persistence and snapshot comparison engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
from typing import Any
import uuid

from hardwareverify.core.models import (
    Confidence,
    DataSource,
    ModuleResult,
    Status,
    VerifiedValue,
)
from hardwareverify.infra.config import get_app_data_dir
from hardwareverify.infra.logging import get_logger
from hardwareverify.report.scoring import ScoringEngine

logger = get_logger("history")


def get_history_dir(custom_dir: Path | None = None) -> Path:
    """Return directory where scan snapshots are stored."""
    d = custom_dir if custom_dir is not None else (get_app_data_dir() / "history")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _serialize_value(v: Any) -> Any:
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, list):
        return [_serialize_value(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _serialize_value(val) for k, val in v.items()}
    return str(v)


def serialize_module_result(mod: ModuleResult) -> dict[str, Any]:
    """Convert a ModuleResult into a JSON-serializable dict."""
    readings_out: dict[str, Any] = {}
    for k, vv in mod.readings.items():
        readings_out[k] = {
            "value": _serialize_value(vv.value),
            "confidence": vv.confidence.value,
            "unavailable_reason": vv.unavailable_reason,
            "sources": [
                {
                    "name": s.name,
                    "raw_value": _serialize_value(s.raw_value),
                    "timestamp": s.timestamp.isoformat(),
                }
                for s in vv.sources
            ],
        }
    return {
        "module_name": mod.module_name,
        "display_name": mod.display_name,
        "status": mod.status.value,
        "health_score": mod.health_score,
        "readings": readings_out,
        "warnings": list(mod.warnings),
        "errors": list(mod.errors),
        "test_duration": mod.test_duration,
        "timestamp": mod.timestamp.isoformat(),
        "icon": mod.icon,
        "is_applicable": mod.is_applicable,
    }


def deserialize_module_result(data: dict[str, Any]) -> ModuleResult:
    """Reconstruct a ModuleResult from a stored snapshot dict."""
    status_map = {s.value: s for s in Status}
    conf_map = {c.value: c for c in Confidence}

    readings: dict[str, VerifiedValue] = {}
    for k, raw in data.get("readings", {}).items():
        sources: list[DataSource] = []
        for s in raw.get("sources", []):
            try:
                ts = datetime.fromisoformat(s["timestamp"]) if s.get("timestamp") else datetime.now()
            except ValueError:
                ts = datetime.now()
            sources.append(DataSource(name=s.get("name", "Unknown"), raw_value=s.get("raw_value"), timestamp=ts))
        readings[k] = VerifiedValue(
            value=raw.get("value"),
            sources=sources,
            confidence=conf_map.get(raw.get("confidence", "Medium"), Confidence.MEDIUM),
            unavailable_reason=raw.get("unavailable_reason"),
        )

    try:
        mod_ts = datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else datetime.now()
    except ValueError:
        mod_ts = datetime.now()

    return ModuleResult(
        module_name=data.get("module_name", "unknown"),
        display_name=data.get("display_name", "Unknown"),
        status=status_map.get(data.get("status", "Not Tested"), Status.NOT_TESTED),
        health_score=int(data.get("health_score", 0)),
        readings=readings,
        warnings=list(data.get("warnings", [])),
        errors=list(data.get("errors", [])),
        test_duration=float(data.get("test_duration", 0.0)),
        timestamp=mod_ts,
        icon=data.get("icon", "🔍"),
        is_applicable=bool(data.get("is_applicable", True)),
    )


@dataclass
class ScanSnapshotMeta:
    """Lightweight summary metadata for listing saved scans."""

    snapshot_id: str
    timestamp: str
    device_name: str
    serial_number: str
    overall_score: int
    verdict: str
    scan_type: str
    module_count: int
    red_flags_count: int
    file_path: Path


@dataclass
class SnapshotDiffRow:
    """A single hardware attribute comparison between two saved scans."""

    component: str
    metric: str
    older_value: str
    newer_value: str
    changed: bool


class ScanHistoryStore:
    """Manages local JSON scan snapshots in %LOCALAPPDATA%\\InspectLog\\history."""

    def __init__(self, history_dir: Path | None = None) -> None:
        self._dir = get_history_dir(history_dir)
        self._scorer = ScoringEngine()

    @property
    def history_dir(self) -> Path:
        return self._dir

    def save_snapshot(
        self,
        results: list[ModuleResult],
        scan_type: str = "Quick Scan",
    ) -> ScanSnapshotMeta | None:
        """Persist a completed scan to disk and return its metadata."""
        if not results:
            return None
        try:
            summary = self._scorer.evaluate(results)
            sys_res = next((r for r in results if r.module_name == "system_identity"), None)
            mfg = _reading_str(sys_res, "manufacturer", "")
            model = _reading_str(sys_res, "model", "")
            device_name = f"{mfg} {model}".strip() or "Unknown PC"
            serial_number = _reading_str(sys_res, "serial_number", "Unavailable")

            ts = datetime.now()
            snapshot_id = f"{ts.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            file_path = self._dir / f"scan_{snapshot_id}.json"

            payload = {
                "snapshot_id": snapshot_id,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "device_name": device_name,
                "serial_number": serial_number,
                "overall_score": summary.overall_score,
                "verdict": summary.verdict,
                "scan_type": scan_type,
                "red_flags_count": len(summary.red_flags),
                "modules": [serialize_module_result(m) for m in results],
            }
            file_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            logger.info("Saved scan snapshot %s (%s, score=%d)", snapshot_id, device_name, summary.overall_score)

            return ScanSnapshotMeta(
                snapshot_id=snapshot_id,
                timestamp=payload["timestamp"],
                device_name=device_name,
                serial_number=serial_number,
                overall_score=summary.overall_score,
                verdict=summary.verdict,
                scan_type=scan_type,
                module_count=len(results),
                red_flags_count=len(summary.red_flags),
                file_path=file_path,
            )
        except Exception as e:
            logger.warning("Failed to save scan snapshot: %s", e)
            return None

    def list_snapshots(self) -> list[ScanSnapshotMeta]:
        """List all saved snapshots ordered newest-first."""
        items: list[ScanSnapshotMeta] = []
        for path in sorted(self._dir.glob("scan_*.json"), reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                items.append(
                    ScanSnapshotMeta(
                        snapshot_id=str(data.get("snapshot_id", path.stem)),
                        timestamp=str(data.get("timestamp", "")),
                        device_name=str(data.get("device_name", "Unknown PC")),
                        serial_number=str(data.get("serial_number", "Unavailable")),
                        overall_score=int(data.get("overall_score", 0)),
                        verdict=str(data.get("verdict", "MODERATE")),
                        scan_type=str(data.get("scan_type", "Quick Scan")),
                        module_count=len(data.get("modules", [])),
                        red_flags_count=int(data.get("red_flags_count", 0)),
                        file_path=path,
                    )
                )
            except Exception as e:
                logger.debug("Skipping corrupted snapshot %s: %s", path, e)
        return items

    def load_snapshot(self, snapshot_id: str) -> tuple[dict[str, Any], list[ModuleResult]] | None:
        """Load a full snapshot and deserialize its ModuleResult list."""
        for path in self._dir.glob(f"scan_{snapshot_id}*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                modules = [deserialize_module_result(m) for m in data.get("modules", [])]
                return data, modules
            except Exception as e:
                logger.warning("Failed to load snapshot %s: %s", path, e)
                return None
        return None

    def delete_snapshot(self, snapshot_id: str) -> bool:
        """Delete a saved snapshot file."""
        for path in self._dir.glob(f"scan_{snapshot_id}*.json"):
            try:
                path.unlink()
                return True
            except Exception as e:
                logger.warning("Failed to delete snapshot %s: %s", path, e)
                return False
        return False

    def compare_snapshots(
        self,
        older_modules: list[ModuleResult],
        newer_modules: list[ModuleResult],
    ) -> list[SnapshotDiffRow]:
        """Compare key hardware identity and health fields between two scans."""
        rows: list[SnapshotDiffRow] = []

        old_score = self._scorer.evaluate(older_modules).overall_score
        new_score = self._scorer.evaluate(newer_modules).overall_score
        rows.append(SnapshotDiffRow("Overall", "Health Score", f"{old_score}/100", f"{new_score}/100", old_score != new_score))

        # Compare core readings by (module_name, reading_key, label)
        key_checks = [
            ("system_identity", "serial_number", "System Serial"),
            ("system_identity", "bios_version", "BIOS Version"),
            ("cpu", "cpu_model", "CPU Model"),
            ("cpu", "cpu_cores", "Physical Cores"),
            ("ram", "total_ram", "Total RAM"),
            ("ram", "ram_speed", "RAM Speed"),
            ("battery", "wear_percentage", "Battery Wear %"),
            ("battery", "full_charge_capacity", "Battery Full Cap."),
            ("battery", "cycle_count", "Battery Cycles"),
            ("security", "secure_boot", "Secure Boot"),
            ("security", "mdm_enrolled", "MDM Enrollment"),
        ]

        old_map = {m.module_name: m for m in older_modules}
        new_map = {m.module_name: m for m in newer_modules}

        for mod_name, read_key, label in key_checks:
            old_val = _reading_str(old_map.get(mod_name), read_key, "N/A")
            new_val = _reading_str(new_map.get(mod_name), read_key, "N/A")
            if old_val == "N/A" and new_val == "N/A":
                continue
            rows.append(SnapshotDiffRow(mod_name.replace("_", " ").title(), label, old_val, new_val, old_val != new_val))

        # Compare storage drives
        storage_keys = sorted(
            {k for k in old_map if k.startswith("storage")} | {k for k in new_map if k.startswith("storage")}
        )
        for sk in storage_keys:
            for rk, rlabel in (
                ("disk_serial", f"{sk} Serial"),
                ("smart_health", f"{sk} SMART"),
                ("power_on_hours", f"{sk} POH"),
                ("reallocated_sectors", f"{sk} Bad Sectors"),
            ):
                ov = _reading_str(old_map.get(sk), rk, "N/A")
                nv = _reading_str(new_map.get(sk), rk, "N/A")
                if ov == "N/A" and nv == "N/A":
                    continue
                rows.append(SnapshotDiffRow("Storage", rlabel, ov, nv, ov != nv))

        return rows


def _reading_str(mod: ModuleResult | None, key: str, default: str = "Unavailable") -> str:
    if not mod:
        return default
    vv = mod.readings.get(key)
    if not vv or not vv.is_available:
        return default
    return str(vv.value)
