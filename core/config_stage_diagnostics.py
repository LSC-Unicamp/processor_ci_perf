"""Classify observed baseline probe diagnostics without selecting source files.

The parser is deliberately narrow. A diagnostic can request a candidate
search or identify the likely owner, but cannot qualify a stage source delta.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import hashlib
import io
import re
from typing import Any, Mapping

from core.config_stage_candidates import lookup_candidates


_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_LOCATION = re.compile(
    r"^(?P<path>.+?):(?P<line>\d+)(?::(?P<column>\d+))?:\s*"
    r"(?P<severity>error|warning|fatal):\s*(?P<message>.*)$", re.IGNORECASE)
_GENERAL = re.compile(r"^(?P<severity>error|warning|fatal):\s*(?P<message>.*)$",
                      re.IGNORECASE)
_MISSING_MODULE = (
    re.compile(r"unknown module\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)", re.IGNORECASE),
    re.compile(r"module\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)['`\\]?\s+not found", re.IGNORECASE),
    re.compile(r"can't find module\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)", re.IGNORECASE),
    re.compile(r"module\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)['`\\]?\s+is not part of the design", re.IGNORECASE),
)
_MISSING_PACKAGE = (
    re.compile(r"unknown package\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)", re.IGNORECASE),
    re.compile(r"package\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)['`\\]?\s+not found", re.IGNORECASE),
)
_DUPLICATE = (
    re.compile(r"re-definition of (?:module|package)\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)", re.IGNORECASE),
    re.compile(r"(?:module|package)\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)['`\\]?\s+is already defined", re.IGNORECASE),
    re.compile(r"duplicate (?:module|package|definition|declaration)\s+['`\\]?(?P<object>[A-Za-z_][\w$]*)", re.IGNORECASE),
)
_MISSING_INCLUDE = (
    re.compile(r"(?:can't|cannot|could not) open include file\s+['`\"]?(?P<object>[^'`\"\s]+)", re.IGNORECASE),
    re.compile(r"['`\"](?P<object>[^'`\"]+)['`\"]\s+file not found", re.IGNORECASE),
)
_MAX_COMPRESSED = 4 * 1024 * 1024
_MAX_UNCOMPRESSED = 16 * 1024 * 1024


class DiagnosticError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        super().__init__(f"{code}: {path}")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_stream(probe: Mapping[str, Any], stream: str) -> tuple[str, str]:
    """Return text and whether it covers the complete saved stream."""
    expected = probe.get(f"{stream}_sha256")
    if not isinstance(expected, str) or not _SHA256.fullmatch(expected):
        raise DiagnosticError("invalid_log_hash", stream)
    encoded = probe.get(f"{stream}_gzip_base64")
    if encoded is None:
        tail = probe.get(f"{stream}_tail")
        if not isinstance(tail, str):
            raise DiagnosticError("missing_log_tail", stream)
        return tail, "tail_only"
    if not isinstance(encoded, str) or len(encoded) > _MAX_COMPRESSED * 2:
        raise DiagnosticError("invalid_log_archive", stream)
    try:
        compressed = base64.b64decode(encoded, validate=True)
        if len(compressed) > _MAX_COMPRESSED:
            raise DiagnosticError("log_too_large", stream)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as archive:
            raw = archive.read(_MAX_UNCOMPRESSED + 1)
    except (ValueError, binascii.Error, OSError, EOFError) as exc:
        raise DiagnosticError("invalid_log_archive", stream) from exc
    if len(raw) > _MAX_UNCOMPRESSED:
        raise DiagnosticError("log_too_large", stream)
    if _sha(raw) != expected:
        raise DiagnosticError("log_hash_mismatch", stream)
    return raw.decode("utf-8", "replace"), "complete_stream"


def _kind(message: str) -> tuple[str, str | None, str]:
    for category, patterns in (("missing_module", _MISSING_MODULE),
                               ("missing_package", _MISSING_PACKAGE),
                               ("duplicate_declaration", _DUPLICATE),
                               ("missing_include", _MISSING_INCLUDE)):
        for pattern in patterns:
            matched = pattern.search(message)
            if matched:
                return category, matched.group("object").rstrip("'`\""), "search_source_candidates"
    lowered = message.lower()
    if any(term in lowered for term in ("design elaboration failed", "see full log for details",
                                        "build failed:", "errors during elaboration")):
        return "failure_summary", None, "inspect_raw_diagnostic"
    if any(term in lowered for term in ("out of memory", "memory limit", "maximum memory", "too many memory bits")):
        return "resource_limit", None, "target_or_resource_repair"
    if any(term in lowered for term in ("can't load plugin", "cannot load plugin",
                                        "cannot find plugin", "command not found")):
        return "environment", None, "fix_tool_environment"
    if any(term in lowered for term in ("no matching liberty cell", "missing macro", "unmapped memory")):
        return "target_library", None, "repair_target_profile"
    if any(term in lowered for term in ("no clock found", "clock port not found", "unconstrained path")):
        return "clock_constraint", None, "repair_target_profile"
    if any(term in lowered for term in ("syntax error", "parse error", "unexpected tok")):
        return "syntax_or_dialect", None, "inspect_frontend_and_variant"
    if any(term in lowered for term in ("unsupported", "not supported", "cannot synthesize")):
        return "unsupported_construct", None, "inspect_frontend_and_variant"
    if (any(term in lowered for term in ("has no driver", "multiple conflicting drivers"))
            or re.search(r"found\s+\d+\s+problems?\s+in\s+['`]check -assert['`]", lowered)):
        return "structural_check", None, "repair_rtl_or_integration"
    return "unclassified", None, "inspect_raw_diagnostic"


def _extract(text: str, *, stage: str, frontend: str, phase: str, stream: str,
             raw_log_sha256: str) -> list[dict[str, Any]]:
    records = []
    for line_number, line in enumerate(text.splitlines(), 1):
        match = _LOCATION.match(line.strip()) or _GENERAL.match(line.strip())
        if not match:
            continue
        message = match.group("message")
        category, object_name, next_action = _kind(message)
        records.append({"stage": stage, "frontend": frontend, "phase": phase,
                        "stream": stream, "line_index": line_number,
                        "severity": match.group("severity").lower(),
                        "code": category, "location": {
                            "path": match.groupdict().get("path"),
                            "line": int(match.group("line")) if match.groupdict().get("line") else None,
                            "column": int(match.group("column")) if match.groupdict().get("column") else None},
                        "object": object_name, "message": message,
                        "raw_line": line, "raw_log_sha256": raw_log_sha256,
                        "next_action": next_action})
    return records


def _candidate_identity(index: Mapping[str, Any], baseline: Mapping[str, Any]) -> None:
    if (index.get("kind") != "perf-config-candidate-index"
            or index.get("schema_version") != "1.0.0"
            or any(index.get(key) != baseline.get(key)
                   for key in ("core_digest", "source_revision", "source_root", "top"))
            or index.get("ordered_simulation_rtl") != baseline.get("ordered_rtl")
            or not isinstance(index.get("candidates"), list)):
        raise DiagnosticError("candidate_index_mismatch", "identity")
    by_path = {entry.get("path"): entry for entry in index["candidates"]
               if isinstance(entry, Mapping)}
    if len(by_path) != len(index["candidates"]):
        raise DiagnosticError("candidate_index_mismatch", "candidate paths")
    for name in baseline["ordered_rtl"]:
        expected = baseline["source_sha256"].get(name)
        if name not in by_path or by_path[name].get("sha256") != expected:
            raise DiagnosticError("candidate_index_mismatch", name)


def _candidate_matches(records: list[dict[str, Any]], index: Mapping[str, Any],
                       selected: list[str]) -> dict[str, Any]:
    matched = {}
    by_path = {entry["path"]: entry for entry in index["candidates"]}
    for record in records:
        if record["severity"] not in {"error", "fatal"} or record["code"] not in {"missing_module", "missing_package"}:
            continue
        kind = "module" if record["code"] == "missing_module" else "package"
        name = record["object"]
        key = f"{kind}:{name}"
        if key in matched:
            continue
        found = lookup_candidates(index, kind=kind, name=name)
        for candidate in found["matches"]:
            entry = by_path.get(candidate.get("path")) if isinstance(candidate, Mapping) else None
            if (entry is None or entry.get("sha256") != candidate.get("sha256")
                    or {"kind": kind, "name": name} not in entry.get("declarations", [])):
                raise DiagnosticError("candidate_index_mismatch", key)
        matched[key] = {"status": found["status"], "matches": found["matches"],
                        "unselected_unique_hint": found["status"] == "one_unverified_hint"
                        and found["matches"][0]["path"] not in selected}
    return matched


def classify_stage_diagnostics(baseline: Mapping[str, Any], *,
                               candidate_index: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Classify each bounded stage outcome; preserve uncertainty and provenance."""
    if (not isinstance(baseline, Mapping)
            or baseline.get("kind") != "perf-config-stage-baselines"
            or baseline.get("schema_version") != "1.0.0"
            or not isinstance(baseline.get("stages"), Mapping)
            or not isinstance(baseline.get("source_sha256"), Mapping)):
        raise DiagnosticError("invalid_baseline", "$")
    if candidate_index is not None:
        if not isinstance(candidate_index, Mapping):
            raise DiagnosticError("candidate_index_mismatch", "type")
        _candidate_identity(candidate_index, baseline)
    classified = {}
    for stage, result in baseline["stages"].items():
        if not isinstance(result, Mapping) or stage not in {"asic", "fpga_metrics"}:
            raise DiagnosticError("invalid_stage", str(stage))
        if result.get("disposition") == "unsupported" and result.get("structural") is None:
            classified[stage] = {"disposition": "unsupported", "reason": result.get("reason"),
                                 "failed_phase": None, "diagnostics": [],
                                 "first_visible_failure": None, "log_coverage": {},
                                 "cross_stream_order": "unknown",
                                 "source_search_required": False, "candidate_matches": {},
                                 "qualification": "none"}
            continue
        frontend = result.get("frontend")
        if frontend not in {"yosys", "slang"} or result.get("top") != baseline.get("top") or result.get("ordered_rtl") != baseline.get("ordered_rtl"):
            raise DiagnosticError("stage_input_mismatch", stage)
        records: list[dict[str, Any]] = []
        coverage = {}
        first_failure = None
        failed_phase = None
        for phase in ("structural", "synthesis"):
            probe = result.get(phase)
            if probe is None:
                continue
            exit_code = probe.get("exit_code") if isinstance(probe, Mapping) else None
            if (not isinstance(probe, Mapping)
                    or (exit_code is not None and (type(exit_code) is not int or exit_code < 0))
                    or type(probe.get("timed_out")) is not bool):
                raise DiagnosticError("invalid_probe", f"{stage}.{phase}")
            if probe["exit_code"] != 0 and failed_phase is None:
                failed_phase = phase
            for stream in ("stderr", "stdout"):
                text, scope = _decode_stream(probe, stream)
                coverage[f"{phase}.{stream}"] = scope
                extracted = _extract(text, stage=stage, frontend=frontend, phase=phase,
                                     stream=stream, raw_log_sha256=probe[f"{stream}_sha256"])
                records.extend(extracted)
                if (first_failure is None and phase == failed_phase
                        and stream == "stderr"):
                    first_failure = next((x for x in extracted if x["severity"] in {"error", "fatal"}), None)
            if first_failure is None and phase == failed_phase:
                first_failure = next((x for x in records if x["phase"] == phase and x["stream"] == "stdout"
                                      and x["severity"] in {"error", "fatal"}), None)
        candidate_matches = _candidate_matches(records, candidate_index, baseline["ordered_rtl"]) if candidate_index else {}
        fatal = [x for x in records if x["severity"] in {"error", "fatal"}
                 and x["code"] != "failure_summary"]
        if failed_phase is None:
            disposition = result.get("disposition")
            if disposition not in {"no_delta_candidate", "unsupported"}:
                raise DiagnosticError("inconsistent_outcome", stage)
        elif any(x["code"] == "environment" for x in records) or any(
                isinstance(result.get(p), Mapping) and result[p].get("timed_out") for p in ("structural", "synthesis")):
            disposition = "unsupported"
        elif fatal and all(x["code"] in {"missing_module", "missing_package"} for x in fatal) and candidate_matches and all(
                item["unselected_unique_hint"] for item in candidate_matches.values()):
            disposition = "source_delta_candidate"
        elif fatal and all(x["code"] in {"resource_limit", "target_library", "clock_constraint", "structural_check"}
                           for x in fatal):
            disposition = "repair_candidate"
        else:
            disposition = "blocked_ambiguous"
        classified[stage] = {"disposition": disposition,
                             "failed_phase": failed_phase, "diagnostics": records,
                             "first_visible_failure": first_failure,
                             "log_coverage": coverage,
                             "cross_stream_order": "unknown",
                             "source_search_required": any(
                                 x["next_action"] == "search_source_candidates"
                                 for x in records if x["severity"] in {"error", "fatal"}),
                             "candidate_matches": candidate_matches,
                             "qualification": "none"}
    return {"kind": "perf-stage-diagnostics", "schema_version": "1.0.0",
            "core_digest": baseline.get("core_digest"),
            "source_revision": baseline.get("source_revision"),
            "top": baseline.get("top"), "stages": classified,
            "qualification": "none_diagnostic_routing_only"}
