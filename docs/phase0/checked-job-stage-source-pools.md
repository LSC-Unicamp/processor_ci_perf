# Source pools from checked ASIC and FPGA jobs

The [fixed-top discovery runner](../../scripts/discover_verilog_stage_deltas.py)
now accepts a `perf-checked-stage-jobs` bundle with an `asic` and an
`fpga_metrics` effective job, optional `fpga_hardware` job, one saved
`perf-source-snapshot` per job, and the reviewed Discover `base_files` list.
Use `--checked-jobs` with the existing `INPUTS SOURCE_ROOT OUTPUT` command.
The older pinned candidate-list input remains accepted without that flag.
Each stage entry has `effective_job` and `source_snapshot` objects; the runner
accepts no manually supplied stage `top` or file pool in this mode.

The [checked-job adapter](../../core/checked_job_source_pools.py) verifies
each snapshot against the effective job and prepared source tree before Yosys
runs. It derives each eligible pool from the job's ordered `rtl_files`, its
defines from `tool_options.defines`, and its include directories from
`include_dirs`. It takes the union of the checked pools as the candidate
universe and pins each source byte. A base file missing from every job is
rejected because these snapshots cannot verify its bytes.
An optional preparation-patch digest is carried as caller-supplied context;
the effective-job snapshots verify the prepared source bytes, not that patch
file itself.

The adapter requires the same config key, core digest, source revision, and
core top in every job. `design.top_module` must match that top. A stage cannot
change the top. It rejects VHDL inputs, nonempty Verilog parameters,
generator selections, frontend flags, and execution settings that this Yosys
graph path cannot replay. Saved target and generated assets are rechecked by
the snapshot verifier but stay outside the core source pool. The graph result
remains a candidate. The checked-job route now compiles selected files with
the job's named frontend and captures the inputs that frontend opened.

A fresh pinned RISCuinho preparation and the two saved
[`asic`](artifacts/riscuinho_asic_effective_job.json) and
[`fpga_metrics`](artifacts/riscuinho_fpga_metrics_effective_job.json) jobs
produced checked snapshots and exercised the new route. It derived ten ASIC
and nine FPGA eligible files from the jobs themselves; the fixed `RISCuin`
graph selected eight and six respectively. Its exclusions match the
[previously reviewed publication](riscuinho-source-publication-review.md):
two common unreachable files in ASIC and those two plus `DataBusControl.v`
and `ProgramMemory.v` in FPGA metrics. This replay does not supersede the
existing final-job evidence.

The focused checked-job test covers stage-specific include directories, a
same-module replacement, changed source bytes after snapshot capture,
different core tops, and an unsupported frontend flag. The directly
implicated source-discovery and snapshot suites passed. The snapshots still
mark textual include closure `unverified`; the separate
[frontend input receipt](checked-frontend-input-comparison.md) now pins
headers consumed by the checked frontend. This does not infer a new source
absent from every checked pool. The frozen Phase 0 checks were not changed.
