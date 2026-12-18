"""Inspect one pinned ASIC target and clock before synthesis.

The current source and SDC parser is deliberately bounded to a checked ANSI
Verilog top and the selected Perf OpenROAD SDC. Other syntax stays unbound.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import canonical_digest

from core.pdk_defines import SUPPORTED_PDKS
from core.phase1_inputs import Phase1InputError, verify_inputs

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*\Z")
_SELECTED_BACKEND = "orfs"


class AsicInspectError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


def _sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load(path: Path, kind: str) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
        value = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise AsicInspectError("missing_or_invalid_evidence", str(path)) from exc
    if not isinstance(value, dict) or value.get("kind") != kind:
        raise AsicInspectError("invalid_evidence", str(path))
    return value, hashlib.sha256(raw).hexdigest()


class DockerPlatformProbe:
    """Read-only checks against one exact installed image ID, without a shell."""

    def __init__(self, executable: str = "docker"):
        found = shutil.which(executable)
        if not found:
            raise AsicInspectError("missing_docker", executable)
        self.docker_executable = found

    def _run(self, argv: list[str]) -> str:
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, check=False,
                                   timeout=30)
        if completed.returncode != 0:
            raise AsicInspectError("platform_probe_failed", " ".join(argv[1:4]))
        return completed.stdout.strip()

    def image_digest(self, tag: str) -> str:
        return self._run([self.docker_executable, "image", "inspect", tag,
                          "--format", "{{.Id}}"])

    def file_sha256(self, image: str, path: str) -> str:
        output = self._run([self.docker_executable, "run", "--rm", "--network", "none",
                            "--read-only", "--entrypoint", "/usr/bin/sha256sum",
                            image, path])
        return output.split()[0] if output else ""

    def is_executable(self, image: str, path: str) -> bool:
        completed = subprocess.run(
            [self.docker_executable, "run", "--rm", "--network", "none", "--read-only",
             "--entrypoint", "/usr/bin/test", image, "-x", path],
            stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=30,
        )
        return completed.returncode == 0

    def liberty_time_unit(self, image: str, path: str) -> str | None:
        program = ("import gzip,re,sys; "
                   "f=gzip.open(sys.argv[1],'rt') if sys.argv[1].endswith('.gz') "
                   "else open(sys.argv[1]); "
                   "s=f.read(65536); m=re.search(r'time_unit\\s*:\\s*\"([^\"]+)\"',s); "
                   "print(m.group(1) if m else '')")
        return self._run([self.docker_executable, "run", "--rm", "--network", "none",
                          "--read-only", "--entrypoint", "/usr/bin/python3",
                          image, "-c", program, path]) or None


def _manifest(manifest: Mapping[str, Any], target_digest: str) -> None:
    if (manifest.get("kind") != "perf-asic-platform-manifest"
            or manifest.get("schema_version") != "1.0.0"
            or manifest.get("stage") != "asic"
            or manifest.get("target_profile_digest") != target_digest):
        raise AsicInspectError("manifest_target_mismatch", "target_profile_digest")
    runtime = manifest.get("runtime")
    if (not isinstance(runtime, Mapping)
            or runtime.get("kind") != "docker-image"
            or not isinstance(runtime.get("image_digest"), str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", runtime["image_digest"])
            or not isinstance(runtime.get("tag"), str)):
        raise AsicInspectError("invalid_manifest", "runtime")
    for group in ("tool_files", "platform_files", "cell_libraries"):
        entries = manifest.get(group)
        if not isinstance(entries, list) or not entries:
            raise AsicInspectError("invalid_manifest", group)
        roles: set[str] = set()
        for item in entries:
            if (not isinstance(item, Mapping) or set(item) != {"role", "path", "sha256"}
                    or not isinstance(item["role"], str) or item["role"] in roles
                    or not isinstance(item["path"], str)
                    or not item["path"].startswith("/")
                    or ".." in Path(item["path"]).parts
                    or not isinstance(item["sha256"], str)
                    or not _SHA.fullmatch(item["sha256"])):
                raise AsicInspectError("invalid_manifest", group)
            roles.add(item["role"])
    assumptions = manifest.get("assumptions")
    limits = manifest.get("limits")
    if not isinstance(assumptions, Mapping) or not isinstance(limits, Mapping):
        raise AsicInspectError("invalid_manifest", "assumptions/limits")


def _phase0_matches(inputs: Mapping[str, Any], archived: Mapping[str, Any]) -> bool:
    selection = archived.get("selection")
    if not isinstance(selection, Mapping):
        return False
    job = inputs["effective_job"]
    ordered = inputs["source_snapshot"]["ordered_rtl"]
    return (selection.get("stage") == "asic"
            and selection.get("source_revision") == job.get("source_revision")
            and selection.get("top") == job.get("top")
            and selection.get("parameters") == job.get("design", {}).get("verilog_params", {})
            and selection.get("defines") == job.get("tool_options", {}).get("defines", [])
            and selection.get("include_dirs") == job.get("include_dirs")
            and selection.get("vhdl_libraries") == job.get("vhdl_libraries")
            and [(r.get("path"), r.get("sha256")) for r in selection.get("ordered_rtl", [])]
            == [(r.get("path"), r.get("sha256")) for r in ordered])


def _planned_inputs_match(inputs: Mapping[str, Any], plan: Mapping[str, Any],
                          archived: Mapping[str, Any], manifest: Mapping[str, Any]) -> tuple[bool, str | None]:
    """Bind the final Docker argv to the selected source and generated rtl.f."""
    argv = plan.get("argv")
    if not isinstance(argv, list) or not argv or Path(argv[0]).name != "docker":
        return False, None
    source_records = inputs["source_snapshot"]["ordered_rtl"]
    if len(source_records) != 1:
        return False, None  # This reviewed container mapping is one-source only.
    source = str(Path(inputs["source_root"]) / source_records[0]["path"])
    generated = [item for item in inputs["source_snapshot"].get("generated_files", [])
                 if item.get("role") == "rtl_filelist"]
    expected_filelist_sha = archived.get("derived", {}).get("filelist", {}).get("sha256")
    mounts = []
    for index, arg in enumerate(argv[:-1]):
        if arg != "--mount":
            continue
        parts = dict(part.split("=", 1) for part in argv[index + 1].split(",") if "=" in part)
        if parts.get("type") == "bind":
            mounts.append((parts.get("source"), parts.get("target")))
    if (source, "/source/" + source_records[0]["path"]) not in mounts:
        return False, None
    if manifest["runtime"]["tag"] not in argv and manifest["runtime"]["image_digest"] not in argv:
        return False, None
    try:
        command = argv[argv.index("-c") + 1]
        inner = shlex.split(command)
    except (ValueError, IndexError):
        return False, None
    required = (("--flow", "asic"), ("--technology", manifest["pdk"]),
                ("--top", inputs["effective_job"]["top"]),
                ("--filelist", "/work/rtl.f"))
    if not all(any(inner[i:i + 2] == [flag, value] for i in range(len(inner) - 1))
               for flag, value in required):
        return False, None
    if (len(generated) == 1 and generated[0].get("sha256") == expected_filelist_sha
            and any((host == generated[0]["path"] and guest == "/work/rtl.f")
                    or (host == str(Path(generated[0]["path"]).parent) and guest == "/work")
                    for host, guest in mounts)):
        return True, "prelaunch_pinned_file"
    planned_bytes = ("/source/" + source_records[0]["path"] + "\n").encode()
    expected_line = "printf '/source/" + source_records[0]["path"] + "\\n' > /work/rtl.f"
    lines = command.splitlines()
    if (hashlib.sha256(planned_bytes).hexdigest() == expected_filelist_sha
            and lines[:2] == ["set -e", expected_line]
            and len(lines) == 3 and lines[2].startswith("timeout ")
            and (plan["cwd"], "/work") in mounts):
        return True, "deterministic_script_requires_postrun_hash"
    return False, None


def _source_clock(inputs: Mapping[str, Any], port: str) -> tuple[bool, str | None]:
    if not _IDENT.fullmatch(port):
        return False, None
    job = inputs["effective_job"]
    top = job.get("top")
    if not isinstance(top, str) or not _IDENT.fullmatch(top):
        return False, None
    root = Path(inputs["source_root"])
    for item in inputs["source_snapshot"]["ordered_rtl"]:
        path = root / item["path"]
        if path.suffix.lower() not in {".v", ".sv"} or _sha_file(path) != item["sha256"]:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
        matches = list(re.finditer(rf"\bmodule\s+{re.escape(top)}\b", text))
        if len(matches) != 1:
            continue
        rest = text[matches[0].end():]
        end = rest.find("endmodule")
        if end < 0:
            continue
        header = rest[:end].split(");", 1)[0]
        if re.search(rf"\binput\s+(?:(?:wire|logic|reg)\s+)?{re.escape(port)}\b", header):
            return True, item["sha256"]
    return False, None


def _sdc_clock(text: str, requested_port: str) -> tuple[str | None, float | None]:
    lines = [re.sub(r"#.*", "", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    ports = [line for line in lines if line.startswith("set clk_port ")]
    periods = [line for line in lines if line.startswith("set clk_period ")]
    clocks = [line for line in lines if line.startswith("create_clock ")]
    if (len(ports) != 1 or ports[0] != "set clk_port $::env(CLK_PORT)"
            or len(periods) != 1 or len(clocks) != 1
            or "[get_ports $clk_port]" not in clocks[0]
            or "-period $clk_period" not in clocks[0]):
        return None, None
    match = re.fullmatch(r"set clk_period\s+([0-9]+(?:\.[0-9]+)?)", periods[0])
    if not match:
        return None, None
    return requested_port, float(match.group(1))


def _clock_binding(inputs: Mapping[str, Any], plan: Mapping[str, Any],
                   manifest: Mapping[str, Any], probe: Any) -> dict[str, Any]:
    profile = inputs["target_profile"]
    port = plan.get("env", {}).get("CLK_PORT")
    expected = profile.get("clock", {})
    assets = inputs["source_snapshot"].get("target_assets", [])
    sdc = next((item for item in assets if item.get("role") == "constraint"), None)
    result = {"source_port": port, "sdc_port": None, "period_ns": None,
              "period_unit": "ps", "sdc_period": None, "source_sha256": None,
              "sdc_sha256": sdc.get("sha256") if sdc else None,
              "verified": False, "reason": "unbound_clock"}
    if not isinstance(port, str) or not _IDENT.fullmatch(port) or port != expected.get("port") or not sdc:
        return result
    source_ok, source_sha = _source_clock(inputs, port)
    result["source_sha256"] = source_sha
    if not source_ok:
        result["reason"] = "missing_top_clock_port"
        return result
    path = Path(sdc["path"])
    if _sha_file(path) != sdc["sha256"]:
        result["reason"] = "changed_sdc"
        return result
    sdc_port, raw_period = _sdc_clock(path.read_text(), port)
    result["sdc_port"] = sdc_port
    result["sdc_period"] = raw_period
    if sdc_port != port or raw_period is None:
        result["reason"] = "unbound_sdc"
        return result
    library = manifest["cell_libraries"][0]
    time_unit = probe.liberty_time_unit(manifest["runtime"]["image_digest"], library["path"])
    if time_unit != manifest["assumptions"].get("liberty_time_unit") or time_unit != "1ps":
        result["reason"] = "unverified_time_unit"
        return result
    period_ns = raw_period / 1000
    result["period_ns"] = period_ns
    if not math.isclose(period_ns, expected.get("period_ns", float("nan")), rel_tol=0, abs_tol=1e-12):
        result["reason"] = "period_mismatch"
        return result
    result["verified"] = True
    result["reason"] = None
    return result


def inspect_asic_job(inputs: Mapping[str, Any], plan: Mapping[str, Any], *,
                     manifest_path: str | Path, phase0_receipt_path: str | Path,
                     probe: Any | None = None) -> dict[str, Any]:
    """Return selected ASIC evidence; never run synthesis or choose a fallback."""
    if (inputs.get("kind") != "perf-phase1-inputs" or inputs.get("stage") != "asic"
            or plan.get("kind") != "perf-job-plan" or plan.get("stage") != "asic"
            or plan.get("input_receipt") != inputs
            or plan.get("neutral_digest") != inputs.get("effective_job_digest")
            or plan.get("target_digest") != inputs.get("target_profile_digest")):
        raise AsicInspectError("input_plan_mismatch", "plan")
    if canonical_digest({k: v for k, v in plan.items() if k != "plan_digest"}) != plan.get("plan_digest"):
        raise AsicInspectError("plan_digest_mismatch", "plan")
    try:
        verify_inputs(inputs, inputs["config_path"], inputs["profile_path"], "asic",
                      source_root=inputs["source_root"], target_root=inputs["target_root"],
                      generated_files=inputs.get("generated_files"),
                      catalog_path=inputs.get("catalog_path"))
    except (Phase1InputError, KeyError, TypeError) as exc:
        raise AsicInspectError("input_changed", str(exc)) from exc
    manifest, manifest_sha = _load(Path(manifest_path), "perf-asic-platform-manifest")
    _manifest(manifest, inputs["target_profile_digest"])
    profile = inputs["target_profile"]
    if (manifest.get("pdk") != profile.get("platform")
            or manifest.get("backend") != profile.get("backend")
            or profile.get("platform") not in SUPPORTED_PDKS
            or profile.get("backend") != _SELECTED_BACKEND):
        return {"kind": "perf-asic-inspection", "schema_version": "1.0.0",
                "status": "unsupported", "reason": "unsupported_pdk_or_backend",
                "plan_digest": plan["plan_digest"], "manifest_sha256": manifest_sha}
    if manifest.get("limits") != profile.get("execution_limits"):
        raise AsicInspectError("manifest_limit_mismatch", "limits")
    archive, archive_sha = _load(Path(phase0_receipt_path),
                                 "phase0-selected-picorv32-asic-final-job-receipt")
    if (archive_sha != manifest.get("phase0_receipt_sha256")
            or not _phase0_matches(inputs, archive)):
        raise AsicInspectError("phase0_source_mismatch", str(phase0_receipt_path))
    planned_ok, filelist_mode = _planned_inputs_match(inputs, plan, archive, manifest)
    if not planned_ok:
        return {"kind": "perf-asic-inspection", "schema_version": "1.0.0",
                "status": "unsupported", "reason": "unbound_final_input",
                "plan_digest": plan["plan_digest"], "manifest_sha256": manifest_sha,
                "phase0_receipt_sha256": archive_sha}
    checked = probe or DockerPlatformProbe()
    runtime = manifest["runtime"]
    image = runtime["image_digest"]
    if checked.image_digest(runtime["tag"]) != image:
        raise AsicInspectError("image_digest_changed", runtime["tag"])
    observed = []
    for group in ("tool_files", "platform_files", "cell_libraries"):
        for item in manifest[group]:
            actual = checked.file_sha256(image, item["path"])
            if actual != item["sha256"]:
                raise AsicInspectError("target_asset_changed", item["path"])
            if group == "tool_files" and not checked.is_executable(image, item["path"]):
                raise AsicInspectError("missing_tool", item["path"])
            observed.append({"group": group, **item})
    clock = _clock_binding(inputs, plan, manifest, checked)
    job = inputs["effective_job"]
    return {"kind": "perf-asic-inspection", "schema_version": "1.0.0",
            "status": "supported", "reason": None,
            "plan_digest": plan["plan_digest"],
            "effective_job_digest": inputs["effective_job_digest"],
            "target_profile_digest": inputs["target_profile_digest"],
            "manifest_digest": canonical_digest(manifest), "manifest_sha256": manifest_sha,
            "phase0_receipt_sha256": archive_sha,
            "filelist_evidence": {"mode": filelist_mode,
                                  "expected_sha256": archive["derived"]["filelist"]["sha256"],
                                  "postrun_verification_required": filelist_mode == "deterministic_script_requires_postrun_hash"},
            "top": job["top"],
            "parameters": job.get("design", {}).get("verilog_params", {}),
            "ordered_rtl": inputs["source_snapshot"]["ordered_rtl"],
            "include_dirs": job["include_dirs"],
            "defines": job.get("tool_options", {}).get("defines", []),
            "vhdl_libraries": job["vhdl_libraries"],
            "frontend_path": {"mode": "ORFS SYNTH_HDL_FRONTEND=slang",
                              "vhdl_conversion": None,
                              "source_language": job.get("frontend")},
            "target_assets": observed,
            "argv": plan["argv"], "environment": plan["env"],
            "clock_binding": clock,
            "timing_status": "bound" if clock["verified"] else "unbound_area_only",
            "assumptions": dict(manifest["assumptions"]),
            "limits": dict(manifest["limits"])}


def plan_asic(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Inspection and planning share the exact immutable Phase 1 plan."""
    return inspect_asic_job(*args, **kwargs)
