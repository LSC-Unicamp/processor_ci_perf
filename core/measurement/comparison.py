"""Fail-closed comparison of qualified Perf measurement results.

This operation checks measurement identity before exposing paired values.  It
does not rank cores or infer a missing dimension from a numeric report field.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_LEVEL = {
    "asic_standard_cell_area": "area_only",
    "fpga_resource_used": "area_only",
    "fmax_mhz": "timing_qualified",
    "power_w": "vectorless_power",
}


def _known(value: Any) -> bool:
    return value is not None and value != "" and value != {} and value != []


def _numeric(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _metric(result: Mapping[str, Any], kind: str, resource: str | None) -> tuple[Any, str | None]:
    measured = result.get("asic") if kind.startswith("asic_") else result.get("fpga_metrics")
    if kind in {"fmax_mhz", "power_w"} and not isinstance(measured, Mapping):
        measured = result.get("asic")
    if not isinstance(measured, Mapping):
        return None, None
    if kind == "asic_standard_cell_area":
        area = measured.get("area")
        if not isinstance(area, Mapping) or area.get("status") != "measured":
            return None, None
        return area.get("standard_cell_area"), area.get("unit")
    if kind == "fpga_resource_used":
        resources = measured.get("resources")
        entry = resources.get(resource) if isinstance(resources, Mapping) else None
        if not isinstance(entry, Mapping) or entry.get("status") != "measured":
            return None, None
        return entry.get("used"), entry.get("unit")
    if kind == "fmax_mhz":
        timing = measured.get("timing")
        if not isinstance(timing, Mapping) or timing.get("status") not in {"measured", "measured_ooc_internal_clock"}:
            return None, None
        return timing.get("achieved_fmax_mhz"), "MHz"
    if kind == "power_w":
        power = measured.get("power")
        if not isinstance(power, Mapping) or power.get("status") != "estimated":
            return None, None
        return power.get("value_w"), power.get("unit")
    return None, None


def compare_measurements(
    left: Mapping[str, Any], right: Mapping[str, Any], *,
    metric_kind: str, resource: str | None = None,
) -> dict[str, Any]:
    """Return compatible values or all observed incompatibility reasons.

    ``left`` and ``right`` are service typed results, each carrying a
    ``measurement_profile/v1``.  Different known core/source identities are
    allowed.  A resource comparison must select the same named resource on
    both sides.  Missing identity or qualification never counts as equality.
    """
    if metric_kind not in _LEVEL:
        raise ValueError("unsupported_metric_kind")
    if metric_kind == "fpga_resource_used" and (not isinstance(resource, str) or not resource):
        raise ValueError("resource_required")
    if metric_kind != "fpga_resource_used" and resource is not None:
        raise ValueError("resource_not_applicable")
    if not isinstance(left, Mapping) or not isinstance(right, Mapping):
        raise ValueError("typed_results_required")
    reasons: list[str] = []
    profiles: list[Mapping[str, Any]] = []
    for side, result in (("left", left), ("right", right)):
        profile = result.get("measurement_profile")
        if (not isinstance(profile, Mapping) or profile.get("kind") != "measurement_profile"
                or profile.get("schema_version") != "1.0.0"
                or profile.get("profile_id") != "measurement_profile/v1"):
            reasons.append(f"{side}:measurement_profile_missing_or_invalid")
            profiles.append({})
        else:
            profiles.append(profile)
        if result.get("measurement_status") != "qualified_stage_result":
            reasons.append(f"{side}:result_unqualified")
    for side, profile in zip(("left", "right"), profiles):
        for key in ("source_parameter_digest", "target_digest"):
            value = profile.get(key)
            if not isinstance(value, str) or _SHA.fullmatch(value) is None:
                reasons.append(f"{side}:{key}_unknown")
        if not _known(profile.get("core_identity")):
            reasons.append(f"{side}:core_identity_unknown")
        levels = profile.get("qualification_levels")
        needed = _LEVEL[metric_kind]
        if (not isinstance(levels, list) or needed not in levels):
            # Activity-qualified power can also satisfy a power comparison.
            if not (metric_kind == "power_w" and isinstance(levels, list)
                    and "activity_qualified_power" in levels):
                reasons.append(f"{side}:qualification_level_insufficient")
        preservation = profile.get("design_preservation")
        if (not isinstance(preservation, Mapping)
                or preservation.get("status") != "verified_structural"):
            reasons.append(f"{side}:design_preservation_unverified")
        versions = profile.get("tool_versions")
        if (not isinstance(versions, Mapping) or not versions
                or any(not isinstance(version, str) or not version
                       for version in versions.values())):
            reasons.append(f"{side}:tool_versions_unqualified")
    comparable = (
        "design_boundary", "implementation_stage", "backend", "target_digest",
        "target", "constraint_coverage", "memory_model_fidelity", "frontend",
        "mapping_method", "method", "tool_versions", "report_parser",
    )
    for key in comparable:
        values = [profile.get(key) for profile in profiles]
        if any(not _known(value) for value in values):
            reasons.append(f"{key}_unknown")
        elif values[0] != values[1]:
            reasons.append(f"{key}_mismatch")
    if metric_kind in {"fmax_mhz", "power_w"}:
        values = [profile.get("clock_objective") for profile in profiles]
        if any(not _known(value) for value in values):
            reasons.append("clock_objective_unknown")
        elif values[0] != values[1]:
            reasons.append("clock_objective_mismatch")
        for side, profile in zip(("left", "right"), profiles):
            coverage = profile.get("constraint_coverage")
            if not isinstance(coverage, Mapping) or coverage.get("timing_qualified") is not True:
                reasons.append(f"{side}:timing_constraint_unqualified")
    if metric_kind == "power_w":
        values = [profile.get("activity_source") for profile in profiles]
        if any(not _known(value) for value in values):
            reasons.append("activity_source_unknown")
        elif values[0] != values[1]:
            reasons.append("activity_source_mismatch")
        for side, profile in zip(("left", "right"), profiles):
            target = profile.get("target")
            if not isinstance(target, Mapping) or not _known(target.get("corner")):
                reasons.append(f"{side}:power_corner_unknown")
    values: list[Any] = []
    units: list[str | None] = []
    for side, result in (("left", left), ("right", right)):
        value, unit = _metric(result, metric_kind, resource)
        values.append(value)
        units.append(unit)
        if not _numeric(value) or not _known(unit):
            reasons.append(f"{side}:metric_unavailable")
    if all(_known(unit) for unit in units) and units[0] != units[1]:
        reasons.append("metric_unit_mismatch")
    reasons = sorted(set(reasons))
    return {
        "kind": "perf-measurement-comparison", "schema_version": "1.0.0",
        "metric_kind": metric_kind, "resource": resource,
        "compatible": not reasons, "reasons": reasons,
        "unit": units[0] if not reasons else None,
        "left_value": values[0] if not reasons else None,
        "right_value": values[1] if not reasons else None,
    }
