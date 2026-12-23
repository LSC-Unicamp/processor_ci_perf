"""Durable, bounded execution for a reviewed Perf effective job.

Backend adapters supply exact argv. This module does not choose a command from
client text and never invokes a shell.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Mapping, Sequence

from core.jobs.inputs import Phase1InputError, verify_inputs
from core.jobs.source_receipt import verify_source_snapshot


class JobError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


_HEX = re.compile(r"[0-9a-f]{64}\Z")
_ENV = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_STAGES = {"asic", "fpga_metrics", "fpga_hardware"}
_TERMINAL = {"succeeded", "failed", "timed_out", "unsupported"}


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise JobError("invalid_json", "plan") from exc


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_relative(name: str) -> str:
    if (not isinstance(name, str) or not name or Path(name).is_absolute()
            or ".." in Path(name).parts or name in {".", ".."}):
        raise JobError("invalid_output_path", str(name))
    return name


def _absolute(path: Path | str, code: str) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute() or candidate.is_symlink():
        raise JobError(code, str(path))
    return candidate.resolve(strict=False)


def _receipt_inputs(inputs: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    if (not isinstance(inputs, Mapping)
            or inputs.get("kind") != "perf-phase1-inputs"
            or inputs.get("schema_version") != "1.0.0"
            or inputs.get("stage") not in _STAGES
            or not isinstance(inputs.get("effective_job"), Mapping)
            or not isinstance(inputs.get("target_profile"), Mapping)
            or not isinstance(inputs.get("source_snapshot"), Mapping)):
        raise JobError("invalid_input_receipt", "phase1 inputs")
    job = dict(inputs["effective_job"])
    profile = dict(inputs["target_profile"])
    if (job.get("kind") != "effective-job" or job.get("stage") != inputs["stage"]
            or profile.get("stage") != inputs["stage"]
            or inputs.get("effective_job_digest") != _sha(_canonical(job))
            or inputs.get("target_profile_digest") != _sha(_canonical(profile))):
        raise JobError("input_digest_mismatch", "effective job or target")
    return job, profile


def _verified_file(path: Path | str, expected: str, code: str) -> Path:
    given = _absolute(path, code)
    try:
        mode = given.stat().st_mode
    except OSError as exc:
        raise JobError(code, str(given)) from exc
    if (not stat.S_ISREG(mode) or not isinstance(expected, str)
            or not _HEX.fullmatch(expected) or _file_sha(given) != expected):
        raise JobError(code, str(given))
    return given


def _staged_source(path: str, expected: str) -> int:
    """Open a pinned file without following symlinks in any path component."""
    if (not isinstance(path, str) or "\x00" in path or not path.startswith("/")
            or any(part in {"", ".", ".."} for part in path[1:].split("/"))
            or not isinstance(expected, str) or not _HEX.fullmatch(expected)):
        raise JobError("invalid_staged_input", str(path))
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        parts = path[1:].split("/")
        for part in parts[:-1]:
            next_directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                     dir_fd=directory)
            os.close(directory)
            directory = next_directory
        source = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        if not stat.S_ISREG(os.fstat(source).st_mode):
            os.close(source)
            raise JobError("invalid_staged_input", path)
        return source
    except OSError as exc:
        raise JobError("invalid_staged_input", path) from exc
    finally:
        os.close(directory)


def _staged_digest(path: str, expected: str) -> None:
    source = _staged_source(path, expected)
    with os.fdopen(source, "rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise JobError("staged_input_changed", path)


def _staged_records(value: Any, *, check_bytes: bool = True) -> list[dict[str, str]]:
    if not isinstance(value, (list, tuple)):
        raise JobError("invalid_staged_inputs", "list required")
    records: list[dict[str, str]] = []
    destinations: set[str] = set()
    for item in value:
        if not isinstance(item, Mapping) or set(item) != {
                "source_path", "source_sha256", "scratch_path"}:
            raise JobError("invalid_staged_inputs", "record keys")
        path, digest, destination = (item["source_path"], item["source_sha256"],
                                     item["scratch_path"])
        if (not isinstance(path, str) or "\x00" in path or not path.startswith("/")
                or any(part in {"", ".", ".."} for part in path[1:].split("/"))
                or not isinstance(digest, str) or not _HEX.fullmatch(digest)):
            raise JobError("invalid_staged_input", str(path))
        if (not isinstance(destination, str) or not destination or "\x00" in destination
                or any(part in {"", ".", ".."} for part in destination.split("/"))
                or destination.startswith("/") or "\\" in destination):
            raise JobError("invalid_staged_destination", str(destination))
        if (destination in destinations
                or any(destination.startswith(old + "/") or old.startswith(destination + "/")
                       for old in destinations)):
            raise JobError("duplicate_staged_destination", destination)
        if check_bytes:
            _staged_digest(path, digest)
        destinations.add(destination)
        records.append({"source_path": path, "source_sha256": digest,
                        "scratch_path": destination})
    return records


def _copy_staged_input(scratch: Path, item: Mapping[str, str]) -> None:
    source = _staged_source(item["source_path"], item["source_sha256"])
    try:
        directory = os.open(scratch, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        os.close(source)
        raise JobError("invalid_staged_destination", str(scratch)) from exc
    try:
        parts = item["scratch_path"].split("/")
        for part in parts[:-1]:
            try:
                os.mkdir(part, mode=0o700, dir_fd=directory)
            except FileExistsError:
                pass
            next_directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                     dir_fd=directory)
            os.close(directory)
            directory = next_directory
        output = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory)
        with os.fdopen(source, "rb") as input_stream:
            source = -1
            with os.fdopen(output, "wb") as output_stream:
                digest = hashlib.sha256()
                for chunk in iter(lambda: input_stream.read(1024 * 1024), b""):
                    output_stream.write(chunk)
                    digest.update(chunk)
                output_stream.flush()
                os.fsync(output_stream.fileno())
        if digest.hexdigest() != item["source_sha256"]:
            raise JobError("staged_input_changed", item["source_path"])
    except OSError as exc:
        raise JobError("invalid_staged_destination", item["scratch_path"]) from exc
    finally:
        if source != -1:
            os.close(source)
        os.close(directory)


def _verify_input_bytes(inputs: Mapping[str, Any]) -> None:
    job, _ = _receipt_inputs(inputs)
    try:
        verify_inputs(inputs, inputs["config_path"], inputs["profile_path"],
                      inputs["stage"], source_root=inputs["source_root"],
                      target_root=inputs["target_root"],
                      generated_files=inputs.get("generated_files"),
                      catalog_path=inputs.get("catalog_path"),
                      discovery_report=(inputs.get("discover_lineage") or {}).get("path"),
                      discovery_report_sha256=(inputs.get("discover_lineage") or {}).get("sha256"),
                      admitted_config_sha256=(inputs.get("discover_lineage") or {}).get("config_sha256"))
    except (Phase1InputError, KeyError, TypeError, OSError) as exc:
        raise JobError("input_changed", str(exc)) from exc
    snapshot = inputs["source_snapshot"]
    root = _absolute(snapshot.get("source_root", ""), "invalid_source_root")
    if str(root) != inputs.get("source_root"):
        raise JobError("input_changed", "source root")
    assets = {item["role"]: item["path"] for item in snapshot.get("target_assets", [])}
    generated = {item["role"]: item["path"] for item in snapshot.get("generated_files", [])}
    try:
        verify_source_snapshot(snapshot, job, source_root=root,
                               target_assets=assets, generated_files=generated)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise JobError("input_changed", str(exc)) from exc
    for path_key, hash_key, code in (
        ("config_path", "config_sha256", "config_changed"),
        ("profile_path", "profile_sha256", "profile_changed"),
    ):
        _verified_file(inputs.get(path_key, ""), inputs.get(hash_key, ""), code)
    if inputs.get("catalog_path") is not None:
        _verified_file(inputs["catalog_path"], inputs.get("catalog_sha256", ""),
                       "catalog_changed")
    elif inputs.get("catalog_sha256") is not None:
        raise JobError("invalid_input_receipt", "catalog hash without catalog path")


def _worker_count(argv: Sequence[str], env: Mapping[str, str], limit: int) -> None:
    for position, token in enumerate(argv):
        if token in {"-j", "--jobs"}:
            value = argv[position + 1] if position + 1 < len(argv) else ""
        elif token.startswith("-j") and token != "-j":
            value = token[2:]
        elif token.startswith("--jobs="):
            value = token.split("=", 1)[1]
        else:
            continue
        if not value.isdigit() or not 1 <= int(value) <= limit:
            raise JobError("worker_limit_exceeded", token)
    for name in ("OMP_NUM_THREADS", "YOSYS_THREADS"):
        if name in env and (not env[name].isdigit()
                            or not 1 <= int(env[name]) <= limit):
            raise JobError("worker_limit_exceeded", name)
    if "MAKEFLAGS" in env:
        for flag in env["MAKEFLAGS"].split():
            value = (flag[2:] if flag.startswith("-j") else
                     flag.split("=", 1)[1] if flag.startswith("--jobs=") else None)
            if flag == "--jobs":
                value = ""
            if value is not None and (not value.isdigit()
                                      or not 1 <= int(value) <= limit):
                raise JobError("worker_limit_exceeded", "MAKEFLAGS")


def _plan_data(plan: Mapping[str, Any]) -> dict[str, Any]:
    if (not isinstance(plan, Mapping) or plan.get("kind") != "perf-job-plan"
            or plan.get("schema_version") != "1.0.0"):
        raise JobError("invalid_plan", "kind")
    payload = dict(plan)
    digest = payload.pop("plan_digest", None)
    if not isinstance(digest, str) or digest != _sha(_canonical(payload)):
        raise JobError("plan_digest_mismatch", "plan")
    if not isinstance(plan.get("job_id"), str) or not _HEX.fullmatch(plan["job_id"]):
        raise JobError("invalid_job_id", str(plan.get("job_id")))
    if "memory_profile_digest" in plan and (not isinstance(plan["memory_profile_digest"], str)
                                            or not _HEX.fullmatch(plan["memory_profile_digest"])):
        raise JobError("invalid_memory_profile_digest", "plan")
    if "staged_inputs" in plan and not _staged_records(plan["staged_inputs"],
                                                      check_bytes=False):
        raise JobError("invalid_staged_inputs", "empty plan field")
    return payload


def plan_job(inputs: Mapping[str, Any], *, tool_path: Path,
             argv: Sequence[str], environment: Mapping[str, str],
             expected_outputs: Sequence[str], state_root: Path,
             expected_metrics: Sequence[str] = (),
             memory_profile_digest: str | None = None,
             staged_inputs: Sequence[Mapping[str, str]] | None = None) -> dict[str, Any]:
    """Return an exact plan without launching synthesis or creating state."""
    job, profile = _receipt_inputs(inputs)
    _verify_input_bytes(inputs)
    if memory_profile_digest is not None and (not isinstance(memory_profile_digest, str)
                                              or not _HEX.fullmatch(memory_profile_digest)):
        raise JobError("invalid_memory_profile_digest", str(memory_profile_digest))
    staged = _staged_records(staged_inputs) if staged_inputs is not None else []
    target = profile.get("frontend", {})
    limits = profile.get("execution_limits", {})
    clock = profile.get("clock", {})
    if (not isinstance(target, Mapping) or not isinstance(target.get("name"), str)
            or not isinstance(target.get("version"), str)
            or not isinstance(limits, Mapping)
            or any(type(limits.get(k)) is not int or limits[k] <= 0
                   for k in ("wall_seconds", "memory_bytes", "workers"))
            or limits["workers"] > 64
            or not isinstance(clock, Mapping)
            or not isinstance(clock.get("port"), str) or not clock["port"]
            or not isinstance(clock.get("period_ns"), (int, float))
            or isinstance(clock["period_ns"], bool) or clock["period_ns"] <= 0):
        raise JobError("invalid_target", "frontend, clock or limits")
    tool = _absolute(tool_path, "invalid_tool")
    if not tool.is_file() or not os.access(tool, os.X_OK):
        raise JobError("invalid_tool", str(tool))
    if (not isinstance(argv, (list, tuple)) or not argv
            or any(not isinstance(token, str) or not token for token in argv)
            or argv[0] != str(tool)):
        raise JobError("invalid_argv", "tool or tokens")
    if (not isinstance(environment, Mapping)
            or any(not isinstance(k, str) or not _ENV.fullmatch(k)
                   or not isinstance(v, str) or "\x00" in v
                   for k, v in environment.items())):
        raise JobError("invalid_environment", "environment")
    if (not isinstance(expected_outputs, (list, tuple))
            or not isinstance(expected_metrics, (list, tuple))
            or len(expected_outputs) != len(set(expected_outputs))
            or any(not isinstance(item, str) or not item for item in expected_metrics)):
        raise JobError("invalid_outputs", "outputs or metrics")
    outputs = [_safe_relative(name) for name in expected_outputs]
    env = dict(sorted(environment.items()))
    env.setdefault("OMP_NUM_THREADS", str(limits["workers"]))
    env.setdefault("MAKEFLAGS", f"-j{limits['workers']}")
    _worker_count(argv, env, limits["workers"])
    store = _absolute(state_root, "invalid_state_root")
    if store.exists() and not store.is_dir():
        raise JobError("invalid_state_root", str(store))
    snapshot = inputs["source_snapshot"]
    ordered = [{"path": record["path"], "sha256": record["sha256"]}
               for record in snapshot["ordered_rtl"]]
    identity = {"stage": inputs["stage"], "neutral_digest": inputs["effective_job_digest"],
                "target_digest": inputs["target_profile_digest"], "argv": list(argv),
                "environment": env, "expected_outputs": outputs,
                "expected_metrics": list(expected_metrics), "state_root": str(store),
                "input_receipt_digest": _sha(_canonical(inputs))}
    if memory_profile_digest is not None:
        identity["memory_profile_digest"] = memory_profile_digest
    if staged:
        identity["staged_inputs"] = staged
    job_id = _sha(_canonical(identity))
    cwd = store / job_id / "scratch"
    results = store / job_id / "results"
    expanded = [token.replace("{scratch}", str(cwd)).replace("{results}", str(results))
                for token in argv]
    plan = {"kind": "perf-job-plan", "schema_version": "1.0.0",
            "job_id": job_id, "stage": inputs["stage"],
            "neutral_digest": inputs["effective_job_digest"],
            "target_digest": inputs["target_profile_digest"],
            "input_receipt": dict(inputs), "ordered_inputs": ordered,
            "top": job["top"], "clock": dict(clock),
            "frontend": {"name": target["name"], "version": target["version"],
                         "path": str(tool), "sha256": _file_sha(tool)},
            "argv": expanded, "env": env, "cwd": str(cwd),
            "results_dir": str(results), "state_root": str(store),
            "limits": dict(limits), "expected_outputs": outputs,
            "expected_metrics": list(expected_metrics)}
    if memory_profile_digest is not None:
        plan["memory_profile_digest"] = memory_profile_digest
    if staged:
        plan["staged_inputs"] = staged
    plan["plan_digest"] = _sha(_canonical(plan))
    return plan


def inspect_job(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Alias for callers that inspect a selected job before execution."""
    return plan_job(*args, **kwargs)


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    encoded = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                         allow_nan=False).encode("utf-8") + b"\n"
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


@contextmanager
def _locked(directory: Path):
    if directory.is_symlink():
        raise JobError("invalid_state_root", str(directory))
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise JobError("invalid_state_root", str(directory))
    lock = directory / "lock"
    descriptor = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def _paths(plan: Mapping[str, Any]) -> tuple[Path, Path, Path]:
    store = _absolute(plan["state_root"], "invalid_state_root")
    directory = store / plan["job_id"]
    if (str(_absolute(plan["cwd"], "invalid_cwd")) != str(directory / "scratch")
            or str(_absolute(plan["results_dir"], "invalid_results_dir")) != str(directory / "results")):
        raise JobError("plan_path_mismatch", plan["job_id"])
    return directory, directory / "scratch", directory / "results"


def _read_status(job_id: str, state_root: Path) -> dict[str, Any]:
    if not isinstance(job_id, str) or not _HEX.fullmatch(job_id):
        raise JobError("invalid_job_id", str(job_id))
    store = _absolute(state_root, "invalid_state_root")
    status = store / job_id / "status.json"
    try:
        value = json.loads(status.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise JobError("unknown_job", job_id) from exc
    if value.get("job_id") != job_id or value.get("status") not in {
            "queued", "running", *_TERMINAL}:
        raise JobError("invalid_job_state", job_id)
    return value


def get_job(job_id: str, *, state_root: Path) -> dict[str, Any]:
    """Read persisted plan and execution status after the caller disconnects."""
    value = _read_status(job_id, state_root)
    plan_path = _absolute(state_root, "invalid_state_root") / job_id / "plan.json"
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise JobError("invalid_job_state", job_id) from exc
    _plan_data(plan)
    if plan["job_id"] != job_id or plan["plan_digest"] != value.get("plan_digest"):
        raise JobError("invalid_job_state", job_id)
    return {**value, "plan": plan, "execution": value.get("receipt")}


def start_job(plan: Mapping[str, Any], *,
              prelaunch_receipts: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Persist a queued job and launch a detached bounded worker promptly."""
    _plan_data(plan)
    receipts = dict(prelaunch_receipts or {})
    if (any(not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*\.json", name)
            or not isinstance(value, Mapping) for name, value in receipts.items())):
        raise JobError("invalid_prelaunch_receipt", plan["job_id"])
    directory, scratch, results = _paths(plan)
    if plan["argv"][0] != plan["frontend"]["path"]:
        raise JobError("tool_argv_mismatch", plan["job_id"])
    _verified_file(plan["frontend"]["path"], plan["frontend"]["sha256"], "tool_changed")
    _verify_input_bytes(plan["input_receipt"])
    if "staged_inputs" in plan:
        _staged_records(plan["staged_inputs"])
    with _locked(directory):
        if (directory / "status.json").exists():
            saved = _read_status(plan["job_id"], Path(plan["state_root"]))
            if saved.get("plan_digest") != plan["plan_digest"]:
                raise JobError("job_id_collision", plan["job_id"])
            for name, value in receipts.items():
                try:
                    existing = json.loads((directory / name).read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise JobError("missing_prelaunch_receipt", name) from exc
                if existing != value:
                    raise JobError("changed_prelaunch_receipt", name)
            return get_job(plan["job_id"], state_root=Path(plan["state_root"]))
        scratch.mkdir(exist_ok=False, mode=0o700)
        results.mkdir(exist_ok=False, mode=0o700)
        for name in plan["expected_outputs"]:
            (results / name).parent.mkdir(parents=True, exist_ok=True)
        _write_json(directory / "plan.json", plan)
        for name, value in receipts.items():
            _write_json(directory / name, value)
        status = {"kind": "perf-job-status", "schema_version": "1.0.0",
                  "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
                  "status": "queued", "last_stage": "queued", "pid": None,
                  "receipt": None}
        _write_json(directory / "status.json", status)
        worker = subprocess.Popen(
            [sys.executable, "-m", "core.jobs.runner", "--worker",
             str(directory / "plan.json")],
            cwd=str(Path(__file__).resolve().parents[2]),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True,
        )
        status["pid"] = worker.pid
        _write_json(directory / "status.json", status)
    return get_job(plan["job_id"], state_root=Path(plan["state_root"]))


def _terminal(plan: Mapping[str, Any], *, status: str, exit_code: int | None,
              started_at: float, finished_at: float,
              stdout: Path, stderr: Path, last_stage: str,
              error: str | None = None) -> dict[str, Any]:
    results = Path(plan["results_dir"])
    scratch = Path(plan["cwd"])
    artifacts = []
    for name in plan["expected_outputs"]:
        path = results / name
        if not path.exists():
            produced = scratch / name
            if (produced.is_file() and not produced.is_symlink()
                    and produced.resolve().is_relative_to(scratch.resolve())):
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                shutil.copyfile(produced, path)
        if path.is_file() and not path.is_symlink():
            artifacts.append({"path": str(path), "sha256": _file_sha(path)})
    return {"kind": "perf-job-execution", "schema_version": "1.0.0",
            "job_id": plan["job_id"], "plan_digest": plan["plan_digest"],
            "status": status, "exit_code": exit_code,
            "started_at": started_at, "finished_at": finished_at,
            "last_stage": last_stage,
            "stdout": {"path": str(stdout), "sha256": _file_sha(stdout)},
            "stderr": {"path": str(stderr), "sha256": _file_sha(stderr)},
            "artifacts": artifacts, "error": error}


def _process_group_rss(pgid: int) -> int:
    """Sample resident bytes for every process still in the launched group."""
    total = 0
    page_size = os.sysconf("SC_PAGE_SIZE")
    for candidate in Path("/proc").iterdir():
        if not candidate.name.isdigit():
            continue
        try:
            stat_fields = (candidate / "stat").read_text().rsplit(") ", 1)[1].split()
            if int(stat_fields[2]) != pgid:
                continue
            resident_pages = int((candidate / "statm").read_text().split()[1])
            total += resident_pages * page_size
        except (OSError, IndexError, ValueError):
            continue  # A process may exit between the two reads.
    return total


def _run_worker(plan_path: Path) -> None:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    _plan_data(plan)
    directory, scratch, results = _paths(plan)
    stdout = results / "stdout.log"
    stderr = results / "stderr.log"
    started = time.time()
    with _locked(directory):
        status = _read_status(plan["job_id"], Path(plan["state_root"]))
        status.update(status="running", last_stage="prelaunch", started_at=started)
        _write_json(directory / "status.json", status)
    outcome = "failed"
    code: int | None = None
    last_stage = "prelaunch"
    error: str | None = None
    with stdout.open("wb") as out, stderr.open("wb") as err:
        try:
            _verified_file(plan["frontend"]["path"], plan["frontend"]["sha256"],
                           "tool_changed")
            _verify_input_bytes(plan["input_receipt"])
            _worker_count(plan["argv"], plan["env"], plan["limits"]["workers"])
            if "staged_inputs" in plan:
                for item in _staged_records(plan["staged_inputs"]):
                    _copy_staged_input(scratch, item)
            last_stage = "process"
            memory = plan["limits"]["memory_bytes"]

            def limit_memory() -> None:
                resource.setrlimit(resource.RLIMIT_AS, (memory, memory))

            child = subprocess.Popen(plan["argv"], cwd=str(scratch),
                                     env=dict(plan["env"]), stdin=subprocess.DEVNULL,
                                     stdout=out, stderr=err,
                                     start_new_session=True, preexec_fn=limit_memory,
                                     close_fds=True)
            with _locked(directory):
                live_status = get_job(plan["job_id"], state_root=Path(plan["state_root"]))
                live_status.update(status="running", last_stage="process", tool_pid=child.pid)
                _write_json(directory / "status.json", live_status)
            deadline = time.monotonic() + plan["limits"]["wall_seconds"]
            while (code := child.poll()) is None:
                if time.monotonic() >= deadline:
                    error = "wall_time_exceeded"
                    outcome = "timed_out"
                    os.killpg(child.pid, signal.SIGKILL)
                    code = child.wait()
                    break
                if _process_group_rss(child.pid) > memory:
                    error = "memory_limit_exceeded"
                    outcome = "failed"
                    os.killpg(child.pid, signal.SIGKILL)
                    code = child.wait()
                    err.write(b"memory limit exceeded\n")
                    break
                time.sleep(0.2)
            else:
                outcome = "succeeded" if code == 0 else "failed"
        except (OSError, ValueError, JobError) as exc:
            error = str(exc)
            err.write((error + "\n").encode("utf-8", "replace"))
    receipt = _terminal(plan, status=outcome, exit_code=code,
                        started_at=started, finished_at=time.time(),
                        stdout=stdout, stderr=stderr,
                        last_stage=last_stage, error=error)
    with _locked(directory):
        _write_json(directory / "receipt.json", receipt)
        status = _read_status(plan["job_id"], Path(plan["state_root"]))
        status.update(status=outcome, last_stage=last_stage, receipt=receipt)
        _write_json(directory / "status.json", status)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path, required=True)
    args = parser.parse_args()
    _run_worker(args.worker)


if __name__ == "__main__":
    main()
