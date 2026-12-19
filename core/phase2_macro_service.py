"""Selected, saved ASIC macro job through one fail-closed service boundary.

The existing Phase 1 runner has no durable plan for a transformed nine-source
macro job. This adapter exposes its independently reviewed saved result, but
cannot start or replay that scratch command as a Phase 1 job.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping


class MacroServiceError(ValueError):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)


def _digest(path: Path, expected: str, label: str) -> bytes:
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or not re.fullmatch(r"[0-9a-f]{64}", expected)):
        raise MacroServiceError("missing_pinned_file", label)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise MacroServiceError("changed_pinned_file", label)
    return raw


def _document(raw: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise MacroServiceError("invalid_document", label) from exc
    if not isinstance(value, dict):
        raise MacroServiceError("invalid_document", label)
    return value


def _one(pattern: str, source: str, label: str) -> re.Match[str]:
    found = list(re.finditer(pattern, source, re.M))
    if len(found) != 1:
        raise MacroServiceError("ambiguous_result", label)
    return found[0]


class SelectedMacroService:
    """Serve the one recorded riscv_fpga area-only macro selection.

    CLI and MCP facades may call the same methods. No client-supplied command,
    source path or macro shape is accepted.
    """

    def __init__(self, catalog: Mapping[str, Any]):
        if (not isinstance(catalog, Mapping)
                or catalog.get("kind") != "perf-selected-asic-macro-catalog"
                or catalog.get("schema_version") != "1.0.0"
                or catalog.get("target_id") != "riscv-fpga-asap7-area"
                or catalog.get("profile") != "area_estimation_only"
                or catalog.get("top") != "riscv"
                or not isinstance(catalog.get("inputs"), Mapping)
                or not isinstance(catalog.get("outputs"), Mapping)):
            raise MacroServiceError("invalid_macro_catalog")
        self._catalog = dict(catalog)

    @classmethod
    def from_file(cls, path: str | Path) -> "SelectedMacroService":
        given = Path(path)
        if not given.is_absolute() or given.is_symlink() or not given.is_file():
            raise MacroServiceError("missing_macro_catalog")
        return cls(_document(given.read_bytes(), "catalog"))

    def _select(self, target_id: str) -> None:
        if target_id != self._catalog["target_id"]:
            raise MacroServiceError("unsupported_macro_target", str(target_id))

    def _files(self, group: str) -> dict[str, bytes]:
        records = self._catalog[group]
        if not isinstance(records, Mapping):
            raise MacroServiceError("invalid_macro_catalog", group)
        result = {}
        for label, record in records.items():
            if (not isinstance(label, str) or not isinstance(record, Mapping)
                    or not isinstance(record.get("path"), str)
                    or not isinstance(record.get("sha256"), str)):
                raise MacroServiceError("invalid_macro_catalog", str(label))
            result[label] = _digest(Path(record["path"]), record["sha256"], label)
        return result

    def inspect_macro_job(self, target_id: str) -> dict[str, Any]:
        self._select(target_id)
        data = self._files("inputs")
        required = {"neutral_config", "handoff", "preflight", "script", "makefile",
                    "filelist", "wrapper", "lef", "liberty", "rom", "inventory",
                    "area_qualification", "sdc", "reviewed_patch", "candidate_patch"}
        if set(data) != required:
            raise MacroServiceError("incomplete_macro_inputs")
        config = _document(data["neutral_config"], "neutral_config")
        handoff = _document(data["handoff"], "handoff")
        preflight = _document(data["preflight"], "preflight")
        area = _document(data["area_qualification"], "area_qualification")
        source_root = Path(self._catalog.get("source_root", ""))
        scratch = Path(self._catalog.get("scratch", ""))
        if (not source_root.is_absolute() or source_root.is_symlink()
                or not source_root.is_dir() or not scratch.is_absolute()
                or scratch.is_symlink() or not scratch.is_dir()):
            raise MacroServiceError("missing_macro_root")
        try:
            head = subprocess.check_output(["git", "-C", str(source_root),
                                            "rev-parse", "HEAD"], text=True,
                                           stderr=subprocess.DEVNULL, timeout=5).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            raise MacroServiceError("missing_source_revision") from exc
        if (head != self._catalog.get("source_revision")
                or head != config.get("source_revision")
                or config.get("elaboration", {}).get("top") != "riscv"):
            raise MacroServiceError("source_revision_mismatch")
        ordered = config.get("source_sets", {}).get("stages", {}).get("asic", {}).get(
            "ordered_override", {}).get("files")
        if (not isinstance(ordered, list) or len(ordered) != 9
                or len(set(ordered)) != 9 or ordered != handoff.get("ordered_sources")
                or ordered != preflight.get("ordered_sources")
                or set(preflight.get("source_sha256", {})) != set(ordered)
                or handoff.get("replacement_source") != "src/ram.v"):
            raise MacroServiceError("source_order_mismatch")
        if (preflight.get("neutral_config_sha256")
                != self._catalog["inputs"]["neutral_config"]["sha256"]
                or preflight.get("candidate_patch_sha256")
                != self._catalog["inputs"]["candidate_patch"]["sha256"]
                or config.get("preparation", {}).get("reviewed_patches", [{}])[0].get(
                    "diff_sha256") != self._catalog["inputs"]["reviewed_patch"]["sha256"]):
            raise MacroServiceError("source_patch_mismatch")
        final_paths = []
        for name in ordered:
            source = source_root / name
            expected = preflight["source_sha256"][name]
            _digest(source, expected, f"source:{name}")
            final_paths.append(str(scratch / "memory_wrapper.v") if name == "src/ram.v"
                               else str(source))
        if (data["filelist"] != ("\n".join(final_paths) + "\n").encode()
                or preflight.get("filelist_sha256")
                != self._catalog["inputs"]["filelist"]["sha256"]
                or preflight.get("wrapper_sha256")
                != self._catalog["inputs"]["wrapper"]["sha256"]):
            raise MacroServiceError("final_filelist_mismatch")
        for label in ("lef", "liberty", "rom", "sdc"):
            if preflight.get(label + "_sha256") != self._catalog["inputs"][label]["sha256"]:
                raise MacroServiceError("macro_asset_mismatch", label)
        if (preflight.get("synth_script_sha256")
                != self._catalog["inputs"]["script"]["sha256"]
                or preflight.get("clock_port") != "raw_clk"
                or preflight.get("profile") != "area_estimation_only"
                or preflight.get("expected_instances") != 8
                or area.get("disposition") != "area_only_candidate"
                or area.get("expected_macro_instances") != 8):
            raise MacroServiceError("macro_plan_mismatch")
        script = data["script"].decode("utf-8")
        if (self._catalog.get("image_id") not in script
                or "-e CLK_PORT=raw_clk" not in script
                or "check-yosys check-openroad synth" not in script
                or "make -j1" not in script):
            raise MacroServiceError("macro_command_mismatch")
        selected = {"target_id": target_id, "profile": "area_estimation_only",
                    "top": "riscv", "source_revision": head,
                    "neutral_config_sha256": self._catalog["inputs"]["neutral_config"]["sha256"],
                    "ordered_sources": ordered, "final_filelist_sha256": preflight["filelist_sha256"],
                    "macro_name": preflight["macro_name"], "expected_instances": 8,
                    "image_id": self._catalog["image_id"],
                    "script_sha256": preflight["synth_script_sha256"]}
        digest = hashlib.sha256(json.dumps(selected, sort_keys=True,
                                          separators=(",", ":")).encode()).hexdigest()
        return {"kind": "perf-selected-asic-macro-inspection", "schema_version": "1.0.0",
                "status": "source_bound_saved_job", "selection_digest": digest,
                **selected, "timing_status": "unqualified_mixed_liberty_units",
                "functional_status": "unqualified_source_substitution"}

    def plan_macro_job(self, target_id: str) -> dict[str, Any]:
        inspection = self.inspect_macro_job(target_id)
        return {"kind": "perf-selected-asic-macro-plan", "schema_version": "1.0.0",
                "inspection": inspection,
                "script_path": self._catalog["inputs"]["script"]["path"],
                "start_supported": False,
                "reason": "transformed_macro_job_has_no_durable_phase1_plan"}

    def start_macro_job(self, target_id: str) -> dict[str, Any]:
        self._select(target_id)
        raise MacroServiceError("macro_start_unsupported",
                                "transformed job lacks a durable Phase 1 plan")

    def get_macro_result(self, target_id: str) -> dict[str, Any]:
        inspection = self.inspect_macro_job(target_id)
        data = self._files("outputs")
        required = {"synth_log", "synth_time", "synth_stat", "synth_check",
                    "memdiag", "odb", "netlist"}
        if set(data) != required:
            raise MacroServiceError("incomplete_macro_outputs")
        time = data["synth_time"].decode("utf-8")
        check = data["synth_check"].decode("utf-8")
        stat = data["synth_stat"].decode("utf-8")
        diag = _document(data["memdiag"], "memdiag")
        if (_one(r"^\s*Exit status: (\d+)\s*$", time, "exit status").group(1) != "0"
                or _one(r"^Found and reported (\d+) problems\.\s*$", check,
                        "synthesis check").group(1) != "0"):
            raise MacroServiceError("macro_synthesis_failed")
        if (diag.get("disposition") != "area_structure_candidate"
                or diag.get("top") != "riscv"
                or diag.get("macro_name") != inspection["macro_name"]
                or len(diag.get("macro_instances", [])) != 8
                or len(set(diag["macro_instances"])) != 8
                or len(diag.get("unbound_arrays", [])) != 4
                or diag.get("unexpected_blackboxes") != []):
            raise MacroServiceError("macro_structure_mismatch")
        top_area = _one(r"^\s*Chip area for top module '\\riscv': ([0-9.]+)\s*$",
                        stat, "top area")
        total = float(top_area.group(1))
        sequential = float(_one(r"^\s*of which used for sequential elements: ([0-9.]+)",
                                stat[top_area.end():], "top sequential area").group(1))
        top_summary = stat.rfind("Count including submodules.", 0, top_area.start())
        if top_summary < 0:
            raise MacroServiceError("ambiguous_result", "top cell summary")
        count = int(_one(r"^\s*(\d+)\s+[0-9.E+]+\s+fakeram7_1024x8\s*$",
                         stat[top_summary:top_area.start()], "top macro count").group(1))
        if (not math.isfinite(total) or total <= 0 or not math.isfinite(sequential)
                or sequential < 0 or sequential > total or count != 8):
            raise MacroServiceError("invalid_macro_area")
        return {"kind": "perf-selected-asic-macro-result", "schema_version": "1.0.0",
                "selection_digest": inspection["selection_digest"],
                "target_id": target_id, "profile": "area_estimation_only",
                "stage": "synth", "status": "measured_area_only",
                "area": {"status": "measured_synthesis_only",
                         "total_hierarchical_cell_area": total,
                         "sequential_cell_area": sequential,
                         "unit": "library_area_unit", "macro_count": count,
                         "macro_area": None, "physical_footprint_area": None},
                "timing": {"status": "unavailable", "reason": "synthesis_only_mixed_liberty_units"},
                "power": {"status": "unavailable", "reason": "no_qualified_activity_or_report"},
                "functional_equivalence": "unqualified",
                "unbound_array_count": 4,
                "raw_hashes": {name: self._catalog["outputs"][name]["sha256"]
                               for name in sorted(required)}}

    def status_macro_job(self, target_id: str) -> dict[str, Any]:
        result = self.get_macro_result(target_id)
        return {"kind": "perf-selected-asic-macro-status", "schema_version": "1.0.0",
                "target_id": target_id, "status": "saved_succeeded",
                "selection_digest": result["selection_digest"], "stage": "synth"}
