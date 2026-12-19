"""Validate a pinned FPGA hardware integration profile before frontend use.

The neutral core job keeps the core top and source list.  The target profile
supplies the separate integration top and ordered Wrapper/Controller assets.
"""

from __future__ import annotations

import hashlib
import re
import stat
from pathlib import Path
from typing import Any, Mapping

from processor_ci_configuration_contracts import canonical_digest

from core.jobs.source_receipt import capture_source_snapshot


class HardwareTargetError(ValueError):
    def __init__(self, code: str, path: str):
        self.code = code
        self.path = path
        super().__init__(f"{code}: {path}")


_SAFE_PATH = re.compile(r"[A-Za-z0-9_./-]+\Z")
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _file(root: Path, name: Any, pin: Mapping[str, Any], label: str) -> dict[str, Any]:
    if (not isinstance(name, str) or not _SAFE_PATH.fullmatch(name)
            or name.startswith("/") or "//" in name
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise HardwareTargetError("invalid_path", label)
    try:
        resolved = (root / name).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise HardwareTargetError("missing_file", label) from exc
    if not resolved.is_relative_to(root):
        raise HardwareTargetError("outside_root", label)
    if not stat.S_ISREG(resolved.stat().st_mode):
        raise HardwareTargetError("nonregular_file", label)
    size_pin = pin.get("bytes")
    if ((size_pin is not None and (not isinstance(size_pin, int)
                                   or isinstance(size_pin, bool) or size_pin < 0))
            or not isinstance(pin.get("sha256"), str)
            or not _HEX_SHA256.fullmatch(pin["sha256"])):
        raise HardwareTargetError("invalid_pin", label)
    digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
    size = resolved.stat().st_size
    if digest != pin["sha256"] or (size_pin is not None and size != size_pin):
        raise HardwareTargetError("changed_file", label)
    return {"path": str(resolved), "relative_path": name,
            "sha256": digest, "bytes": size}


def project_yosys_hardware(
    job: Mapping[str, Any], profile: Mapping[str, Any], *, source_root: Path,
    rv_bench_root: Path, perf_root: Path, generated_header: Path,
    expected_profile_digest: str,
) -> dict[str, Any]:
    """Return a checked one-run Yosys frontend projection without launching it."""
    if (not isinstance(job, Mapping) or job.get("kind") != "effective-job"
            or job.get("stage") != "fpga_hardware"
            or job.get("frontend") != "yosys"):
        raise HardwareTargetError("invalid_job", "job")
    if (not isinstance(profile, Mapping)
            or profile.get("kind") != "perf-fpga-hardware-target-profile"
            or profile.get("schema_version") != "1.0.0"
            or profile.get("stage") != "fpga_hardware"
            or profile.get("backend") != "yosys"):
        raise HardwareTargetError("invalid_profile", "profile")
    if canonical_digest(dict(profile)) != expected_profile_digest:
        raise HardwareTargetError("profile_digest_mismatch", "profile")
    for profile_key, job_key in (("config_key", "config_key"),
                                 ("core_revision", "source_revision"),
                                 ("core_top", "top")):
        if profile.get(profile_key) != job.get(job_key):
            raise HardwareTargetError("profile_job_mismatch", profile_key)
    top = profile.get("integration_top")
    if not isinstance(top, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", top):
        raise HardwareTargetError("invalid_top", "integration_top")
    source_root = Path(source_root).resolve(strict=True)
    rv_bench_root = Path(rv_bench_root).resolve(strict=True)
    perf_root = Path(perf_root).resolve(strict=True)
    snapshot = capture_source_snapshot(job, source_root=source_root)
    if (snapshot["include_dirs"] or snapshot["vhdl_libraries"]
            or job.get("tool_options", {}).get("defines")
            or job.get("tool_options", {}).get("flags")
            or job.get("design", {}).get("verilog_params")):
        raise HardwareTargetError("unsupported_frontend_option", "job")
    core_files = snapshot["ordered_rtl"]
    if not core_files or any(Path(entry["path"]).suffix not in {".v", ".sv"}
                             for entry in core_files):
        raise HardwareTargetError("unsupported_core_language", "rtl_files")
    ordered = [{"role": "core", "path": str(source_root / entry["resolved_path"]),
                "relative_path": entry["path"], "sha256": entry["sha256"],
                "bytes": entry["size"]} for entry in core_files]
    assets = profile.get("ordered_external_assets")
    if not isinstance(assets, list) or not assets:
        raise HardwareTargetError("invalid_assets", "ordered_external_assets")
    seen: set[str] = set()
    for index, asset in enumerate(assets):
        label = f"ordered_external_assets[{index}]"
        if not isinstance(asset, dict) or asset.get("role") not in {
                "wrapper", "controller", "shared_wrapper"}:
            raise HardwareTargetError("invalid_asset", label)
        name = asset.get("path")
        if not isinstance(name, str):
            raise HardwareTargetError("invalid_asset", label)
        if name in seen:
            raise HardwareTargetError("duplicate_asset", label)
        seen.add(name)
        entry = _file(rv_bench_root, name, asset, label)
        if Path(entry["path"]).suffix not in {".v", ".sv"}:
            raise HardwareTargetError("unsupported_asset_language", label)
        ordered.append({"role": asset["role"], **entry})
    constraint = profile.get("constraint")
    header = profile.get("generated_header")
    if not isinstance(constraint, dict) or not isinstance(header, dict):
        raise HardwareTargetError("invalid_profile", "target_assets")
    checked_constraint = _file(perf_root, constraint.get("path"), constraint, "constraint")
    checked_generator = _file(
        perf_root, header.get("generator"),
        {"sha256": header.get("generator_sha256")}, "generated_header.generator",
    )
    if generated_header.name != header.get("path"):
        raise HardwareTargetError("header_name_mismatch", "generated_header.path")
    checked_header = _file(
        generated_header.parent.resolve(strict=True), generated_header.name,
        {"sha256": header.get("sha256")},
        "generated_header",
    )
    for entry in ordered:
        if not _SAFE_PATH.fullmatch(entry["path"]):
            raise HardwareTargetError("unsupported_tool_path", entry["path"])
    if not _SAFE_PATH.fullmatch(str(generated_header.parent.resolve())):
        raise HardwareTargetError("unsupported_tool_path", str(generated_header.parent))
    script = ("read_verilog -sv -I" + str(generated_header.parent.resolve()) + " "
              + " ".join(entry["path"] for entry in ordered) + "\n"
              + f"hierarchy -check -top {top}\nproc\ncheck -assert\nstat\n")
    return {"kind": "perf-yosys-hardware-frontend-projection",
            "schema_version": "1.0.0", "effective_job_digest": canonical_digest(dict(job)),
            "profile_digest": canonical_digest(dict(profile)),
            "core_top": job["top"], "integration_top": top,
            "ordered_inputs": ordered, "constraint": checked_constraint,
            "generator": checked_generator, "generated_header": checked_header,
            "script": script, "script_sha256": hashlib.sha256(script.encode()).hexdigest()}
