"""Application configuration manager with persistent user preferences."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
from typing import Any


ALL_MODULE_IDS: list[str] = [
    "system_identity",
    "battery",
    "storage",
    "ram",
    "cpu",
    "gpu",
    "display",
    "input_io",
    "thermals",
    "security",
]

DEFAULT_WEIGHTS: dict[str, int] = {
    "storage": 20,
    "battery": 15,
    "cpu": 15,
    "ram": 10,
    "gpu": 10,
    "display": 10,
    "system_identity": 5,
    "input_io": 5,
    "thermals": 5,
    "security": 5,
}


def get_app_data_dir() -> Path:
    """Return the per-user application data directory for InspectLog."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / "InspectLog"
    else:
        base = Path.home() / ".inspectlog"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _settings_file() -> Path:
    return get_app_data_dir() / "settings.json"


def _read_settings_dict() -> dict[str, Any]:
    path = _settings_file()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _write_settings_dict(data: dict[str, Any]) -> None:
    path = _settings_file()
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_theme_preference(default: str = "dark") -> str:
    """Load persisted theme preference ('dark' or 'light')."""
    data = _read_settings_dict()
    theme = str(data.get("theme", default)).lower()
    return theme if theme in ("dark", "light") else default


def save_theme_preference(theme: str) -> None:
    """Persist theme preference ('dark' or 'light') to disk."""
    if theme not in ("dark", "light"):
        return
    data = _read_settings_dict()
    data["theme"] = theme
    _write_settings_dict(data)


@dataclass
class ScanConfig:
    """Configuration for a scan run."""

    quick_scan: bool = True  # False = full test (includes stress & benchmarks)
    cpu_stress_duration_s: int = 30
    memory_test_mb: int = 128
    disk_benchmark_size_mb: int = 128
    discharge_sample_duration_s: int = 60
    fake_capacity_test_external_only: bool = True
    thermal_emergency_stop_c: float = 95.0
    enabled_modules: list[str] = field(default_factory=lambda: list(ALL_MODULE_IDS))


@dataclass
class SellerClaims:
    """What the seller claims about the hardware."""

    cpu_model: str = ""
    ram_gb: float = 0.0
    storage_gb: float = 0.0
    storage_type: str = ""  # "SSD", "HDD", "NVMe"
    gpu_model: str = ""
    battery_health_pct: float = 0.0  # 0 means not claimed
    screen_resolution: str = ""
    screen_size_inches: float = 0.0

    @property
    def has_claims(self) -> bool:
        return any([
            self.cpu_model,
            self.ram_gb > 0,
            self.storage_gb > 0,
            self.storage_type,
            self.gpu_model,
            self.battery_health_pct > 0,
            self.screen_resolution,
            self.screen_size_inches > 0,
        ])


@dataclass
class AppConfig:
    """Top-level persisted application config."""

    theme: str = field(default_factory=load_theme_preference)
    auto_save_history: bool = True
    scoring_weights: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    battery_good_pct: float = 25.0
    battery_replace_pct: float = 40.0
    battery_excellent_pct: float = 10.0
    scan: ScanConfig = field(default_factory=ScanConfig)
    seller_claims: SellerClaims = field(default_factory=SellerClaims)

    def normalized_weights(self) -> dict[str, float]:
        """Return scoring weights normalized to floats summing to ~1.0."""
        total = sum(max(0, int(v)) for v in self.scoring_weights.values())
        if total <= 0:
            return {k: v / 100.0 for k, v in DEFAULT_WEIGHTS.items()}
        return {k: max(0, int(v)) / float(total) for k, v in self.scoring_weights.items()}

    def save(self) -> None:
        """Persist all admin/app settings (excluding transient seller claims)."""
        payload = {
            "theme": self.theme if self.theme in ("dark", "light") else "dark",
            "auto_save_history": bool(self.auto_save_history),
            "scoring_weights": {k: int(v) for k, v in self.scoring_weights.items()},
            "battery_excellent_pct": float(self.battery_excellent_pct),
            "battery_good_pct": float(self.battery_good_pct),
            "battery_replace_pct": float(self.battery_replace_pct),
            "scan": asdict(self.scan),
        }
        _write_settings_dict(payload)

    @classmethod
    def load(cls) -> AppConfig:
        """Load persisted settings, falling back gracefully to defaults."""
        data = _read_settings_dict()
        cfg = cls()
        if not data:
            return cfg

        theme = str(data.get("theme", "dark")).lower()
        cfg.theme = theme if theme in ("dark", "light") else "dark"
        cfg.auto_save_history = bool(data.get("auto_save_history", True))

        raw_w = data.get("scoring_weights")
        if isinstance(raw_w, dict):
            for k in ALL_MODULE_IDS:
                if k in raw_w:
                    try:
                        cfg.scoring_weights[k] = max(0, min(100, int(raw_w[k])))
                    except (ValueError, TypeError):
                        pass

        for key, lo, hi in (
            ("battery_excellent_pct", 1.0, 50.0),
            ("battery_good_pct", 5.0, 70.0),
            ("battery_replace_pct", 10.0, 95.0),
        ):
            if key in data:
                try:
                    setattr(cfg, key, max(lo, min(hi, float(data[key]))))
                except (ValueError, TypeError):
                    pass

        raw_scan = data.get("scan")
        if isinstance(raw_scan, dict):
            cfg.scan.quick_scan = bool(raw_scan.get("quick_scan", True))
            cfg.scan.cpu_stress_duration_s = max(10, min(180, int(raw_scan.get("cpu_stress_duration_s", 30))))
            cfg.scan.memory_test_mb = max(32, min(1024, int(raw_scan.get("memory_test_mb", 128))))
            cfg.scan.disk_benchmark_size_mb = max(32, min(512, int(raw_scan.get("disk_benchmark_size_mb", 128))))
            cfg.scan.discharge_sample_duration_s = max(15, min(180, int(raw_scan.get("discharge_sample_duration_s", 60))))
            cfg.scan.fake_capacity_test_external_only = bool(raw_scan.get("fake_capacity_test_external_only", True))
            cfg.scan.thermal_emergency_stop_c = max(75.0, min(105.0, float(raw_scan.get("thermal_emergency_stop_c", 95.0))))
            mods = raw_scan.get("enabled_modules")
            if isinstance(mods, list) and mods:
                valid = [m for m in mods if m in ALL_MODULE_IDS]
                if valid:
                    cfg.scan.enabled_modules = valid

        return cfg
