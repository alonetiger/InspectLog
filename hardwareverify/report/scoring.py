"""Strict technical scoring engine and Buy Confidence evaluator for Inspect Log."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import Any

from hardwareverify.core.models import Confidence, ModuleResult, Status
from hardwareverify.infra.logging import get_logger

logger = get_logger("scoring")

# Default module weights (sums to 1.0)
DEFAULT_MODULE_WEIGHTS: dict[str, float] = {
    "storage": 0.20,
    "battery": 0.15,
    "cpu": 0.15,
    "ram": 0.10,
    "gpu": 0.10,
    "display": 0.10,
    "system_identity": 0.05,
    "input_io": 0.05,
    "thermals": 0.05,
    "security": 0.05,
}

# Readings where unavailability reduces buyer certainty
CRITICAL_PROVENANCE_KEYS: frozenset[str] = frozenset({
    "smart_health",
    "power_on_hours",
    "reallocated_sectors",
    "serial_number",
    "bios_date",
    "windows_activation",
    "cpu_cache",
    "gpu_driver",
    "wear_percentage",
    "cycle_count",
    "secure_boot",
    "tpm_present",
    "disk_temperature",
})


def _extract_first_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"([\d,]+(?:\.\d+)?)", str(val))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _compute_grade(score: int) -> str:
    if score >= 95:
        return "A+"
    if score >= 88:
        return "A"
    if score >= 78:
        return "B"
    if score >= 65:
        return "C"
    if score >= 50:
        return "D"
    return "F"


@dataclass
class ScoringSummary:
    """Consolidated strict scoring, technical audit ledger, and buy confidence verdict."""

    overall_score: int
    verdict: str  # "HIGH", "MODERATE", "LOW"
    verdict_title: str
    verdict_explanation: str
    red_flags: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    module_scores: dict[str, int] = field(default_factory=dict)
    applicable_modules_count: int = 0
    grade: str = "A+"
    base_weighted_score: int = 100
    applied_cap: int | None = None
    cap_reason: str = ""
    deductions: list[dict[str, Any]] = field(default_factory=list)
    passed_checks: list[str] = field(default_factory=list)
    confidence_disagreements: int = 0
    unavailable_critical_count: int = 0


class ScoringEngine:
    """Strict, buyer-protective hardware health scorer with deep technical cross-checks."""

    def __init__(
        self,
        weights: dict[str, float] | None = None,
        battery_good_pct: float = 25.0,
        battery_replace_pct: float = 40.0,
    ) -> None:
        self._weights = dict(weights) if weights else dict(DEFAULT_MODULE_WEIGHTS)
        self._battery_good_pct = float(battery_good_pct)
        self._battery_replace_pct = float(battery_replace_pct)

    def evaluate(self, results: list[ModuleResult]) -> ScoringSummary:
        """Evaluate scan results with strict deductions, provenance audits, and dealbreaker caps."""
        logger.info("Evaluating scan results across %d module outputs (strict mode)", len(results))

        # Group results by base module name (e.g. storage_0, storage_1 -> storage)
        modules_by_key: dict[str, list[ModuleResult]] = {}
        for r in results:
            if "_" in r.module_name and r.module_name not in ("system_identity", "input_io"):
                base_key = r.module_name.split("_")[0]
            else:
                base_key = r.module_name
            modules_by_key.setdefault(base_key, []).append(r)

        # 1. Weighted base score across applicable modules
        applicable_weights: dict[str, float] = {}
        module_scores: dict[str, int] = {}

        for mod_key, weight in self._weights.items():
            if weight <= 0:
                continue
            mod_list = modules_by_key.get(mod_key, [])
            if not mod_list or all(not m.is_applicable for m in mod_list):
                continue

            applicable_weights[mod_key] = weight
            active_mods = [m for m in mod_list if m.is_applicable]
            # Strict multi-device rule: weight the worst drive/GPU/display slightly heavier
            scores = [m.health_score for m in active_mods]
            avg_score = sum(scores) / len(scores)
            worst_score = min(scores)
            blended = avg_score * 0.65 + worst_score * 0.35
            module_scores[mod_key] = int(round(blended))

        total_weight = sum(applicable_weights.values())
        if total_weight > 0:
            normalized_weights = {k: v / total_weight for k, v in applicable_weights.items()}
            weighted_sum = sum(module_scores[k] * normalized_weights[k] for k in applicable_weights)
            base_weighted_score = int(round(weighted_sum))
        else:
            base_weighted_score = 100

        base_weighted_score = max(0, min(100, base_weighted_score))
        score = float(base_weighted_score)

        # 2. Deep technical audit, cross-validation disagreements, unavailable critical checks & caps
        deductions: list[dict[str, Any]] = []
        passed_checks: list[str] = []
        red_flags: list[str] = []
        recommendations: list[str] = []
        caps: list[tuple[int, str]] = []

        def _penalize(category: str, points: int, reason: str, severity: str = "medium") -> None:
            if points > 0:
                deductions.append({
                    "category": category,
                    "points": int(points),
                    "reason": reason,
                    "severity": severity,
                })

        def _add_cap(max_score: int, reason: str) -> None:
            caps.append((max_score, reason))

        # 2a. Weakest-link risk drag (prevents one bad part from hiding inside a 10-module average)
        applicable_results = [r for r in results if r.is_applicable]
        if applicable_results:
            lowest_mod = min(applicable_results, key=lambda r: r.health_score)
            if lowest_mod.health_score < 80:
                drag = int(round((80 - lowest_mod.health_score) * 0.18))
                if drag > 0:
                    score -= drag
                    _penalize(
                        "Weakest Component",
                        drag,
                        f"{lowest_mod.display_name} scored {lowest_mod.health_score}/100, dragging overall reliability down.",
                        "high" if lowest_mod.health_score < 50 else "medium",
                    )

        # 2b. Per-module deep technical checks + provenance verification
        confidence_disagreements = 0
        unavailable_critical_count = 0
        disagreement_penalty = 0
        unavail_penalty = 0

        for r in applicable_results:
            # Provenance checks on every reading actually recorded
            for key, vv in r.readings.items():
                if vv.is_available and vv.confidence == Confidence.LOW:
                    confidence_disagreements += 1
                    pts = 6
                    if disagreement_penalty < 24:
                        actual_pts = min(pts, 24 - disagreement_penalty)
                        disagreement_penalty += actual_pts
                        score -= actual_pts
                        _penalize(
                            "Cross-Validation",
                            actual_pts,
                            f"{r.display_name} · '{key.replace('_', ' ').title()}' has LOW confidence / conflicting sources.",
                            "high",
                        )
                    red_flags.append(
                        f"Data conflict in {r.display_name}: '{key.replace('_', ' ').title()}' sources disagree or look suspicious."
                    )
                elif not vv.is_available and key in CRITICAL_PROVENANCE_KEYS:
                    unavailable_critical_count += 1
                    if unavail_penalty < 16:
                        actual_pts = min(2, 16 - unavail_penalty)
                        unavail_penalty += actual_pts
                        score -= actual_pts
                        _penalize(
                            "Telemetry Blind Spot",
                            actual_pts,
                            f"{r.display_name} · '{key.replace('_', ' ').title()}' could not be read ({vv.unavailable_reason or 'unavailable'}).",
                            "low",
                        )

            # Status FAIL always caps score strictly
            if r.status == Status.FAIL:
                _add_cap(55, f"{r.display_name} failed verification")

            # System Identity
            if r.module_name == "system_identity":
                serial_val = r.readings.get("serial_number")
                if serial_val and serial_val.is_available and serial_val.value:
                    s_low = str(serial_val.value).strip().lower()
                    if any(k in s_low for k in ("to be filled", "default string", "o.e.m", "none", "000000")):
                        red_flags.append(
                            "Motherboard serial is blank or generic ('To be filled by O.E.M.'). Board may be unbranded or reflashed."
                        )
                        _penalize("System Identity", 6, "Placeholder/OEM serial number detected.", "high")
                        score -= 6
                        _add_cap(72, "Generic/blank motherboard serial number")
                    elif serial_val.confidence != Confidence.LOW:
                        passed_checks.append(f"Serial verified: {serial_val.value}")

                bios_dt = r.readings.get("bios_date")
                if bios_dt and bios_dt.is_available and bios_dt.value:
                    try:
                        dt = datetime.strptime(str(bios_dt.value).strip()[:10], "%Y-%m-%d")
                        age_yrs = (datetime.now() - dt).days / 365.25
                        if age_yrs > 7.0:
                            _penalize("BIOS Age", 4, f"BIOS firmware is {age_yrs:.1f} years old ({bios_dt.value}).", "medium")
                            score -= 4
                            recommendations.append("BIOS is over 7 years old — verify platform release year and check vendor firmware updates.")
                        elif age_yrs > 4.0:
                            _penalize("BIOS Age", 2, f"BIOS firmware is {age_yrs:.1f} years old ({bios_dt.value}).", "low")
                            score -= 2
                        else:
                            passed_checks.append(f"Recent BIOS firmware ({bios_dt.value})")
                    except ValueError:
                        pass

                act_val = r.readings.get("windows_activation")
                if act_val and act_val.is_available and act_val.value:
                    act_low = str(act_val.value).lower()
                    if "not activated" in act_low or "unactivated" in act_low or "non-genuine" in act_low or "grace" in act_low:
                        red_flags.append("Windows is not activated. A genuine Windows license key is required.")
                        recommendations.append("Factor the cost of a Windows license ($100-$140) into your purchase price.")
                        _penalize("OS Licensing", 5, f"Windows licensing issue: {act_val.value}.", "high")
                        score -= 5
                        _add_cap(72, "Windows license is not genuinely activated")
                    elif "licensed" in act_low or "activated" in act_low:
                        passed_checks.append("Genuine Windows activation verified")

            # Battery
            elif r.module_name == "battery":
                wear_val = r.readings.get("wear_percentage")
                design_val = r.readings.get("design_capacity")
                full_val = r.readings.get("full_charge_capacity")
                if wear_val and wear_val.is_available and wear_val.value is not None:
                    wear_num = _extract_first_float(wear_val.value)
                    if wear_num is not None:
                        if wear_num >= self._battery_replace_pct:
                            red_flags.append(
                                f"Battery has severe wear ({wear_num:.1f}% capacity lost). "
                                f"Current capacity is only {full_val.value if full_val else '?'} mWh vs {design_val.value if design_val else '?'} mWh design."
                            )
                            recommendations.append("Battery requires immediate replacement. Negotiate $50–$100 off the asking price.")
                            _penalize("Battery Wear", 8, f"Severe battery degradation ({wear_num:.1f}% lost).", "critical")
                            score -= 8
                            _add_cap(58, f"Battery wear exceeds {self._battery_replace_pct:.0f}% replacement threshold")
                        elif wear_num >= self._battery_good_pct:
                            red_flags.append(
                                f"Battery has moderate degradation ({wear_num:.1f}% wear). Runtime on battery power will be noticeably shortened."
                            )
                            recommendations.append("Negotiate a modest discount ($30–$50) to offset future battery replacement.")
                            _penalize("Battery Wear", 4, f"Noticeable battery wear ({wear_num:.1f}% lost).", "medium")
                            score -= 4
                            _add_cap(75, f"Battery wear is {wear_num:.1f}% (fair/degraded)")
                        elif wear_num >= 12.0:
                            _penalize("Battery Wear", 2, f"Light battery aging ({wear_num:.1f}% wear).", "low")
                            score -= 2
                        else:
                            passed_checks.append(f"Battery health excellent ({wear_num:.1f}% wear)")

                cyc_val = r.readings.get("cycle_count")
                if cyc_val and cyc_val.is_available and cyc_val.value is not None:
                    cycles = _extract_first_float(cyc_val.value)
                    if cycles is not None:
                        if cycles > 800:
                            red_flags.append(f"Battery has very high cycle count ({int(cycles)} cycles). Cells are near end-of-life.")
                            _penalize("Battery Cycles", 6, f"{int(cycles)} charge cycles recorded (>800 critical).", "high")
                            score -= 6
                        elif cycles > 500:
                            _penalize("Battery Cycles", 3, f"{int(cycles)} charge cycles recorded (>500 high).", "medium")
                            score -= 3
                        elif cycles > 300:
                            _penalize("Battery Cycles", 2, f"{int(cycles)} charge cycles recorded (>300 moderate).", "low")
                            score -= 2
                        else:
                            passed_checks.append(f"Low battery cycle count ({int(cycles)} cycles)")

            # Storage
            elif r.module_name.startswith("storage"):
                model_name = r.readings.get("disk_model") or r.readings.get("model")
                disk_label = model_name.value if model_name and model_name.is_available and model_name.value else r.display_name

                smart_status = r.readings.get("smart_health") or r.readings.get("smart_status")
                if smart_status and smart_status.is_available and smart_status.value:
                    s_val = str(smart_status.value).lower()
                    if "failing" in s_val or "fail" in s_val:
                        red_flags.append(f"Storage drive '{disk_label}' has FAILING SMART health! High risk of immediate data loss.")
                        recommendations.append(f"Replace drive '{disk_label}' immediately before storing any personal data.")
                        _penalize("Storage SMART", 15, f"SMART self-test FAILING on {disk_label}.", "critical")
                        score -= 15
                        _add_cap(20, f"Failing SMART health on '{disk_label}'")
                    elif "passed" in s_val:
                        passed_checks.append(f"SMART passed on {disk_label}")

                poh = r.readings.get("power_on_hours")
                if poh and poh.is_available and poh.value is not None:
                    hours = _extract_first_float(poh.value)
                    if hours is not None:
                        if hours >= 20000:
                            red_flags.append(
                                f"Storage drive '{disk_label}' has accumulated {int(hours):,} power-on hours (~{hours / 8760:.1f} years of continuous operation)."
                            )
                            recommendations.append("Drive has high mileage; backup frequently or upgrade to a fresh NVMe SSD.")
                            _penalize("Drive Mileage", 5, f"{int(hours):,} power-on hours on {disk_label}.", "high")
                            score -= 5
                        elif hours >= 10000:
                            _penalize("Drive Mileage", 2, f"{int(hours):,} power-on hours on {disk_label}.", "low")
                            score -= 2
                        elif hours < 5000:
                            passed_checks.append(f"Low drive mileage ({int(hours):,} POH on {disk_label})")

                realloc = r.readings.get("reallocated_sectors")
                if realloc and realloc.is_available and realloc.value is not None:
                    rc = _extract_first_float(realloc.value)
                    if rc is not None and rc > 0:
                        red_flags.append(
                            f"Storage drive '{disk_label}' has {int(rc)} reallocated bad sectors, indicating physical surface degradation."
                        )
                        _penalize("Bad Sectors", 8 if rc >= 10 else 4, f"{int(rc)} reallocated sector(s) on {disk_label}.", "critical" if rc >= 10 else "high")
                        score -= 8 if rc >= 10 else 4
                        if rc >= 10:
                            _add_cap(45, f"{int(rc)} reallocated bad sectors on '{disk_label}'")

                pending = r.readings.get("pending_sectors")
                if pending and pending.is_available and pending.value is not None:
                    pc = _extract_first_float(pending.value)
                    if pc is not None and pc > 0:
                        red_flags.append(f"Storage drive '{disk_label}' has {int(pc)} pending unreadable sectors awaiting reallocation.")
                        _penalize("Pending Sectors", 10, f"{int(pc)} pending sector(s) on {disk_label}.", "critical")
                        score -= 10
                        _add_cap(45, f"Pending unreadable sectors on '{disk_label}'")

                pct_used = r.readings.get("ssd_percentage_used")
                if pct_used and pct_used.is_available and pct_used.value is not None:
                    pu = _extract_first_float(pct_used.value)
                    if pu is not None:
                        if pu >= 80:
                            red_flags.append(f"SSD '{disk_label}' endurance is {pu:.0f}% consumed (approaching TBW limit).")
                            _penalize("SSD Endurance", 8, f"{pu:.0f}% rated TBW used on {disk_label}.", "critical")
                            score -= 8
                            _add_cap(50, f"SSD endurance {pu:.0f}% exhausted")
                        elif pu >= 50:
                            _penalize("SSD Endurance", 4, f"{pu:.0f}% rated TBW used on {disk_label}.", "medium")
                            score -= 4
                        elif pu >= 20:
                            _penalize("SSD Endurance", 2, f"{pu:.0f}% rated TBW used on {disk_label}.", "low")
                            score -= 2
                        else:
                            passed_checks.append(f"SSD endurance healthy ({pu:.0f}% used)")

                media_err = r.readings.get("media_errors")
                if media_err and media_err.is_available and media_err.value is not None:
                    me = _extract_first_float(media_err.value)
                    if me is not None and me > 0:
                        red_flags.append(f"NVMe drive '{disk_label}' logged {int(me)} unrecovered media/data integrity error(s)!")
                        _penalize("NVMe Media Errors", 12, f"{int(me)} unrecovered media error(s) on {disk_label}.", "critical")
                        score -= 12
                        _add_cap(30, f"Unrecovered NVMe media errors on '{disk_label}'")

                dtemp = r.readings.get("disk_temperature")
                if dtemp and dtemp.is_available and dtemp.value is not None:
                    tc = _extract_first_float(dtemp.value)
                    if tc is not None and tc > 60:
                        _penalize("Storage Temp", 4, f"Drive '{disk_label}' running hot at {tc:.0f} °C.", "medium")
                        score -= 4

            # RAM
            elif r.module_name == "ram":
                dual_val = r.readings.get("dual_channel")
                if dual_val and dual_val.is_available and dual_val.value:
                    if "single-channel" in str(dual_val.value).lower():
                        recommendations.append(
                            "RAM is running in Single-Channel mode (only 1 slot populated). "
                            "Adding a second matching memory stick can increase gaming and application performance by up to 30%."
                        )
                        _penalize("RAM Channel", 3, "Single-channel memory configuration reduces bandwidth.", "low")
                        score -= 3
                    elif "dual-channel" in str(dual_val.value).lower():
                        passed_checks.append("Dual-channel RAM active")

                total_ram = r.readings.get("total_ram")
                if total_ram and total_ram.is_available and total_ram.value:
                    ram_gb = _extract_first_float(total_ram.value)
                    if ram_gb is not None and ram_gb < 8.0:
                        _penalize("RAM Capacity", 4, f"Only {ram_gb:.1f} GB RAM installed (<8 GB modern baseline).", "medium")
                        score -= 4

                if any("underclocked" in w.lower() for w in r.warnings):
                    recommendations.append("RAM is operating below its rated speed. Enable XMP or EXPO in motherboard BIOS settings.")
                    _penalize("RAM Speed", 3, "Memory running below rated XMP/EXPO clock.", "medium")
                    score -= 3

                if any("asymmetric" in w.lower() or "mixed ram" in w.lower() for w in r.warnings):
                    _penalize("RAM Matching", 2, "Mismatched DIMM capacities, brands, or speeds detected.", "low")
                    score -= 2

            # CPU
            elif r.module_name == "cpu":
                spoof = r.readings.get("cpu_spoof_check") or r.readings.get("spoof_status")
                if spoof and spoof.is_available and spoof.value:
                    sv = str(spoof.value).lower()
                    if any(k in sv for k in ("spoofed", "fake", "failed")):
                        red_flags.append(
                            f"CRITICAL: CPU appears SPOOFED! Reported name does not match physical silicon cores/cache ({spoof.value})."
                        )
                        _penalize("CPU Authenticity", 25, "CPU model does not match physical core/cache silicon.", "critical")
                        score -= 25
                        _add_cap(20, "Spoofed / fake CPU detected")
                    elif "passed" in sv:
                        passed_checks.append("CPU silicon authenticity verified")

                virt = r.readings.get("cpu_virtualization")
                if virt and virt.is_available and virt.value and "disabled" in str(virt.value).lower():
                    _penalize("CPU Virtualization", 1, "VT-x / AMD-V virtualization is disabled in BIOS.", "low")
                    score -= 1

                if any("throttl" in w.lower() for w in r.warnings):
                    recommendations.append("CPU thermal throttling detected — check fan dust, vents, and thermal paste before buying.")
                    _penalize("CPU Throttling", 5, "Thermal throttling observed during CPU load.", "high")
                    score -= 5
                if any("emergency" in e.lower() for e in r.errors):
                    _add_cap(35, "CPU stress test aborted due to critical thermal limit")

            # GPU
            elif r.module_name.startswith("gpu"):
                gmodel = r.readings.get("gpu_model")
                if gmodel and gmodel.is_available and gmodel.value:
                    if "basic display adapter" in str(gmodel.value).lower():
                        red_flags.append("GPU is running on Microsoft Basic Display Adapter (no genuine vendor driver installed).")
                        _penalize("GPU Driver", 8, "Generic Microsoft Basic Display Adapter active.", "high")
                        score -= 8
                        _add_cap(65, "Missing vendor GPU driver (Basic Display Adapter)")
                gtemp = r.readings.get("gpu_temperature")
                if gtemp and gtemp.is_available and gtemp.value:
                    gt = _extract_first_float(gtemp.value)
                    if gt is not None and gt > 80:
                        _penalize("GPU Temp", 4, f"GPU running hot at {gt:.0f} °C.", "medium")
                        score -= 4

            # Display
            elif r.module_name.startswith("display"):
                defect_test = r.readings.get("pixel_defect_test")
                if defect_test and defect_test.is_available and "defect" in str(defect_test.value).lower():
                    red_flags.append(f"Display panel defect reported: {defect_test.value}")
                    recommendations.append("Inspect screen carefully under daylight for dead pixels or severe backlight bleeding.")
                    _penalize("Display Panel", 6, f"Panel defect flagged ({defect_test.value}).", "high")
                    score -= 6

            # Thermals
            elif r.module_name == "thermals":
                ctemp = r.readings.get("cpu_temperature")
                if ctemp and ctemp.is_available and ctemp.value:
                    ct = _extract_first_float(ctemp.value)
                    if ct is not None:
                        if ct > 75:
                            red_flags.append(f"High idle CPU temperature detected ({ct:.1f} °C). Cooling paste/fan may be failing.")
                            _penalize("Thermals", 6, f"High idle CPU temperature ({ct:.1f} °C).", "high")
                            score -= 6
                        elif ct > 62:
                            _penalize("Thermals", 3, f"Elevated idle CPU temperature ({ct:.1f} °C).", "medium")
                            score -= 3
                        else:
                            passed_checks.append(f"Idle CPU temperature normal ({ct:.1f} °C)")

            # Security
            elif r.module_name == "security":
                mdm = r.readings.get("mdm_enrolled")
                if mdm and mdm.is_available and mdm.value:
                    val_str = str(mdm.value).lower()
                    if val_str not in ("none", "clean", "none (clean consumer device)") and "not enrolled" not in val_str:
                        red_flags.append(
                            f"CRITICAL: Device is enrolled in Enterprise MDM management ({mdm.value}). "
                            "Device may be corporate property or subject to remote locking!"
                        )
                        _penalize("Enterprise Lock", 15, f"Active MDM enrollment ({mdm.value}).", "critical")
                        score -= 15
                        _add_cap(35, "Enterprise MDM lock enrollment detected")
                    else:
                        passed_checks.append("No enterprise MDM enrollment detected")

                dom = r.readings.get("domain_joined")
                if dom and dom.is_available and dom.value and "corporate domain" in str(dom.value).lower():
                    red_flags.append(f"Device is joined to a corporate domain ({dom.value}). Request full unenrollment before purchase.")
                    _penalize("Domain Join", 6, f"Corporate domain joined ({dom.value}).", "high")
                    score -= 6
                    _add_cap(55, "Device is joined to a corporate domain")

                sec_boot = r.readings.get("secure_boot")
                if sec_boot and sec_boot.is_available and str(sec_boot.value).lower() == "disabled":
                    recommendations.append("Secure Boot is currently disabled in BIOS. Enable Secure Boot to protect against bootkit malware.")
                    _penalize("Secure Boot", 2, "UEFI Secure Boot is disabled.", "low")
                    score -= 2
                elif sec_boot and sec_boot.is_available and str(sec_boot.value).lower() == "enabled":
                    passed_checks.append("UEFI Secure Boot enabled")

                tpm = r.readings.get("tpm_present")
                if tpm and tpm.is_available and tpm.value:
                    tl = str(tpm.value).lower()
                    if "not detected" in tl or "missing" in tl or "disabled" in tl:
                        recommendations.append("TPM security chip was not detected or is disabled. Windows 11 & BitLocker may be restricted.")
                        _penalize("TPM", 3, f"TPM issue: {tpm.value}.", "medium")
                        score -= 3
                    elif "2.0" in tl and "active" in tl:
                        passed_checks.append("TPM 2.0 active")

            # General module errors
            for err in r.errors:
                red_flags.append(f"[{r.display_name}] {err}")

        # 3. Apply strictest dealbreaker cap
        applied_cap: int | None = None
        cap_reason = ""
        final_score = int(round(max(0.0, min(100.0, score))))
        if caps:
            strictest_cap, strictest_reason = min(caps, key=lambda x: x[0])
            if final_score > strictest_cap:
                final_score = strictest_cap
                applied_cap = strictest_cap
                cap_reason = strictest_reason

        grade = _compute_grade(final_score)

        # 4. Stricter Buy Confidence Verdict
        has_fail = any(r.status == Status.FAIL for r in applicable_results)
        has_warn = any(r.status == Status.WARNING for r in applicable_results)
        has_critical_flag = any(
            k in f.upper() for f in red_flags for k in ("SPOOF", "MDM", "FAKE", "FAILING SMART", "MEDIA/DATA INTEGRITY")
        )

        if has_fail or final_score < 60 or has_critical_flag:
            verdict = "LOW"
            verdict_title = f"GRADE {grade}  ·  BUY CONFIDENCE: LOW (CRITICAL RED FLAGS)"
            verdict_explanation = (
                "Strict evaluation flagged critical hardware defects, spoofing risk, enterprise locks, or severe wear. "
                "Do not buy at full price without repair, written proof, or a major discount."
            )
        elif has_warn or final_score < 88 or confidence_disagreements > 0:
            verdict = "MODERATE"
            verdict_title = f"GRADE {grade}  ·  BUY CONFIDENCE: MODERATE (ISSUES / WEAR)"
            verdict_explanation = (
                "Hardware passes basic operation, but strict technical checks detected aging, mismatches, "
                "suboptimal configuration, or unverified telemetry. Review the deduction ledger below before buying."
            )
        else:
            verdict = "HIGH"
            verdict_title = f"GRADE {grade}  ·  BUY CONFIDENCE: HIGH (VERIFIED HEALTHY)"
            verdict_explanation = (
                "All evaluated components passed strict authenticity, wear, SMART, security, and cross-validation checks "
                "with no significant deductions or red flags."
            )

        clean_red_flags = list(dict.fromkeys(red_flags))
        clean_recommendations = list(dict.fromkeys(recommendations))
        clean_passed = list(dict.fromkeys(passed_checks))

        return ScoringSummary(
            overall_score=final_score,
            verdict=verdict,
            verdict_title=verdict_title,
            verdict_explanation=verdict_explanation,
            red_flags=clean_red_flags,
            recommendations=clean_recommendations,
            module_scores=module_scores,
            applicable_modules_count=len(applicable_weights),
            grade=grade,
            base_weighted_score=base_weighted_score,
            applied_cap=applied_cap,
            cap_reason=cap_reason,
            deductions=deductions,
            passed_checks=clean_passed,
            confidence_disagreements=confidence_disagreements,
            unavailable_critical_count=unavailable_critical_count,
        )
