"""Versioned identity and qualification for selected ASIC/FPGA measurements.

The profile is derived from a verified service plan, inspection and typed
result. Missing methodology stays unknown so a comparison can fail closed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping


class MeasurementProfileError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_LEVELS = {"area_only", "timing_qualified", "vectorless_power",
           "activity_qualified_power"}


def _digest(value: Any, field: str) -> str:
    if not isinstance(value, str) or _SHA.fullmatch(value) is None:
        raise MeasurementProfileError("missing_identity", field)
    return value


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _tool_versions(inspection: Mapping[str, Any], target: Mapping[str, Any]) -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    tools = inspection.get("tool_files")
    if isinstance(tools, list):
        for item in tools:
            if not isinstance(item, Mapping):
                continue
            role = _text(item.get("role"))
            if role:
                if role in versions:
                    raise MeasurementProfileError("ambiguous_tool_version", role)
                versions[role] = _text(item.get("version"))
    assets = inspection.get("target_assets")
    if isinstance(assets, list):
        for item in assets:
            if isinstance(item, Mapping) and item.get("group") == "tool_files":
                role = _text(item.get("role"))
                if role and role not in versions:
                    versions[role] = _text(item.get("version"))
    frontend = _mapping(target.get("frontend"))
    name = _text(frontend.get("name"))
    if name:
        version = _text(frontend.get("version"))
        role = "yosys" if name == "slang" and version and version.startswith("yosys-") else name
        if role not in versions or versions[role] is None:
            versions[role] = version
    return versions


def _levels(result: Mapping[str, Any] | None,
            coverage: Mapping[str, Any] | None) -> list[str]:
    if not result:
        return []
    levels: set[str] = set()
    area = _mapping(result.get("area"))
    resources = _mapping(result.get("resources"))
    if area.get("status") in {"measured", "measured_synthesis_only"} or (
        resources and any(_mapping(item).get("status") == "measured"
                          for item in resources.values())
    ):
        levels.add("area_only")
    timing = _mapping(result.get("timing"))
    if (timing.get("status") in {"measured", "measured_ooc_internal_clock"}
            and _mapping(coverage).get("timing_qualified") is True):
        levels.add("timing_qualified")
    power = _mapping(result.get("power"))
    if power.get("status") == "estimated":
        kind = _mapping(power.get("activity_source")).get("kind")
        if kind == "vectorless":
            levels.add("vectorless_power")
        elif kind in {"vcd", "saif"}:
            levels.add("activity_qualified_power")
    return sorted(levels & _LEVELS)


def build_measurement_profile(
    *, plan: Mapping[str, Any], inspection: Mapping[str, Any],
    result: Mapping[str, Any] | None, execution: Mapping[str, Any],
    methodology: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Bind a typed result to the selected job and known measurement method.

    This function does not turn old raw reports into a qualified measurement.
    A missing result still gets an identity profile with no qualification level.
    """
    if not all(isinstance(item, Mapping) for item in (plan, inspection, execution)):
        raise MeasurementProfileError("invalid_context")
    stage = plan.get("stage")
    if stage not in {"asic", "fpga_metrics", "fpga_hardware"}:
        raise MeasurementProfileError("unsupported_stage", str(stage))
    source_digest = _digest(plan.get("neutral_digest"), "source_parameter_digest")
    target_digest = _digest(plan.get("target_digest"), "target_digest")
    for name, expected in (("effective_job_digest", source_digest),
                           ("target_profile_digest", target_digest)):
        observed = inspection.get(name)
        if observed is not None and observed != expected:
            raise MeasurementProfileError("inspection_identity_mismatch", name)
    if result is not None:
        if not isinstance(result, Mapping):
            raise MeasurementProfileError("invalid_result")
        for name, expected in (("source_digest", source_digest),
                               ("target_digest", target_digest)):
            observed = result.get(name)
            if observed is not None and observed != expected:
                raise MeasurementProfileError("result_identity_mismatch", name)
    inputs = _mapping(plan.get("input_receipt"))
    target_profile = _mapping(inputs.get("target_profile"))
    effective_job = _mapping(inputs.get("effective_job"))
    target = _mapping(inspection.get("target"))
    assumptions = _mapping(inspection.get("assumptions"))
    clock = _mapping(plan.get("clock"))
    period = clock.get("period_ns")
    if period is not None and (type(period) not in (int, float) or period <= 0):
        raise MeasurementProfileError("invalid_clock_objective")
    method = _mapping(methodology)
    flow = _mapping(execution.get("frontend_flow"))
    selected = _mapping(flow.get("selected"))
    target_id = _text(target_profile.get("target_id"))
    backend = (_text(result.get("backend")) if result is not None else None)
    backend = backend or _text(target_profile.get("backend"))
    if not backend:
        raise MeasurementProfileError("missing_backend")
    impl_stage = (_text(result.get("tool_stage")) if result is not None else None)
    if impl_stage is None and stage == "asic" and result is not None:
        reported_stage = _text(result.get("stage"))
        if reported_stage in {"synth", "floorplan", "place", "cts", "route", "finish"}:
            impl_stage = reported_stage
    impl_stage = impl_stage or _text(execution.get("last_stage"))
    coverage = method.get("constraint_coverage")
    if coverage is not None and not isinstance(coverage, Mapping):
        raise MeasurementProfileError("invalid_methodology", "constraint_coverage")
    validity = (_text(result.get("validity_reason")) if result is not None else None)
    validity = validity or ("missing_typed_metric" if result is None
                            else "typed_report_normalized; qualification_is_dimension_specific")
    profile = {
        "kind": "measurement_profile", "schema_version": "1.0.0",
        "profile_id": "measurement_profile/v1",
        "source_parameter_digest": source_digest,
        "target_digest": target_digest,
        "core_identity": _text(effective_job.get("config_key")),
        "top": _text(plan.get("top")),
        "target_id": target_id,
        "design_boundary": ("full_fpga_integration" if stage == "fpga_hardware"
                            else "bare_core"),
        "implementation_stage": impl_stage,
        "backend": backend,
        "tool_versions": _tool_versions(inspection, target_profile),
        "target": {
            "part": _text(target.get("part")),
            "pdk": (_text(target_profile.get("platform")) if stage == "asic" else None),
            "corner": _text(assumptions.get("corner")),
        },
        "clock_objective": {
            "port": _text(clock.get("port")),
            "period_ns": period,
            "target_mhz": 1000.0 / period if period is not None else None,
        },
        "constraint_coverage": dict(coverage) if coverage is not None else None,
        "activity_source": method.get("activity_source"),
        "memory_model_fidelity": method.get("memory_model_fidelity"),
        "frontend": (_text(selected.get("parser")) or
                     _text(_mapping(target_profile.get("frontend")).get("name")) or
                     _text(_mapping(inspection.get("frontend_path")).get("source_language"))),
        "mapping_method": _text(selected.get("mapping")),
        "method": method.get("method"),
        "design_preservation": method.get("design_preservation"),
        "report_parser": (dict(result["parser_provenance"])
                          if result is not None and isinstance(result.get("parser_provenance"), Mapping)
                          else None),
        "validity_reason": validity,
        "qualification_levels": _levels(result, coverage),
    }
    return profile


def load_capability_matrix(path: Path) -> dict[str, Any]:
    """Read a versioned, explicit target matrix; unknown targets fail closed."""
    try:
        matrix = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MeasurementProfileError("invalid_capability_matrix") from exc
    if (not isinstance(matrix, dict) or matrix.get("kind") != "perf-measurement-capabilities"
            or matrix.get("schema_version") != "1.0.0"
            or not isinstance(matrix.get("targets"), list)):
        raise MeasurementProfileError("invalid_capability_matrix")
    seen: set[tuple[str, str]] = set()
    for row in matrix["targets"]:
        if not isinstance(row, dict):
            raise MeasurementProfileError("invalid_capability_matrix")
        key = (_text(row.get("backend")), _text(row.get("target_id")))
        if (None in key or key in seen or
                any(type(row.get(field)) is not bool for field in
                    ("advertised", "installed", "build_capable", "metrics_capable",
                     "bitstream_capable", "board_tested"))
                or ("accessible" in row and type(row["accessible"]) is not bool)):
            raise MeasurementProfileError("invalid_capability_matrix")
        seen.add(key)
    return matrix


def metric_capability(matrix: Mapping[str, Any], *, backend: str,
                      target_id: str, metric_kind: str) -> dict[str, Any]:
    """Return an explicit unsupported decision for missing report support."""
    if metric_kind not in {"area", "utilization", "timing", "power"}:
        raise MeasurementProfileError("invalid_metric_kind", metric_kind)
    rows = matrix.get("targets")
    if not isinstance(rows, list):
        raise MeasurementProfileError("invalid_capability_matrix")
    selected = [row for row in rows if isinstance(row, Mapping)
                and row.get("backend") == backend and row.get("target_id") == target_id]
    if len(selected) != 1:
        return {"status": "unsupported", "reason": "unlisted_target"}
    row = selected[0]
    report_kinds = row.get("report_kinds")
    if not row.get("installed"):
        return {"status": "unsupported", "reason": "tool_not_installed"}
    if row.get("accessible") is False:
        return {"status": "unsupported",
                "reason": row.get("metrics_reason", "tool_inaccessible")}
    if not row.get("metrics_capable") or not isinstance(report_kinds, list) or metric_kind not in report_kinds:
        return {"status": "unsupported", "reason": row.get("metrics_reason", "metric_not_qualified")}
    return {"status": "supported", "target_id": target_id,
            "backend": backend, "metric_kind": metric_kind}
