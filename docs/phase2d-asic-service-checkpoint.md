# Phase 2D selected ASIC service checkpoint

Status: **Open for P2D-02**. The selected ordinary ASIC interface is implemented
and source-only checked. The ordinary job was launched with the Phase 1 runner
before this interface existed; the macro job was run from a pinned scratch
script outside the service. Both measured jobs have now been independently
reviewed under P2D-03.

The [ASIC service](../core/phase2_asic_service.py) extends the shared Phase 1
job service. Its [CLI](../scripts/phase1_cli.py) and [MCP facade](../phase1_mcp.py)
offer inspect, plan, start, status, result, failure classification and reviewed
replay for an operator-selected target. The [Pico catalog recipe](../scripts/phase2_asic_catalog.py)
reconstructs one exact plan from the pinned ordinary job and rejects a changed
source, target or command. A direct CLI inspect and plan and an actual FastMCP
`plan_asic` call returned the same plan digest
`c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6`
with the checked 10 ps clock; these calls did not launch synthesis.

For new ASIC jobs, the inspection is saved before worker launch. A successful
result must reproduce the selected inspection, verify the emitted `rtl.f`
against its planned SHA-256, and pin both area CSV and finish report to the
job's expected outputs before stage-specific normalization. A failed job may
retain a reached partial report, but its top-level measurement status stays
`partial_or_failed`. The ordinary run already underway lacks this prelaunch
inspection; it must be reviewed offline from the immutable Phase 2A receipt
and its own output hashes. This checkpoint does not portray it as an
ASIC-service-launched job.

The [classifier](../core/phase2_asic_repair.py) preserves the first matching
saved-log line, source log hash, owner, failed plan digest and one permitted
change kind. Actual archived e603 frontend and memory-size-limit logs,
RISCuinho missing-image and Pico missing-tool logs exercised the owner split.
The riscv_fpga macro attempts added an actual Slang mixed-assignment frontend
error and an OpenROAD `ORD-2013` missing-LEF-master error; both now classify
to the specific frontend and macro-binding paths. Bounded artificial controls
cover PDN, floorplan, route and resource categories, for which selected jobs
did not produce real failures. A replay needs a fixed catalog choice, one
change digest,
a hash-verified independent review receipt binding the complete candidate
plan digest, and a separate scratch job. Both job receipt paths are returned.
It cannot silently edit source, target or memory files.

Current limits are explicit. The selected Phase 2A inspector and catalog are
Pico one-source only; the nine-source riscv_fpga shadow-wrapper macro proposal
needs a separate source-transform inspection before it can be served by this
MCP route. A memory-only replay is rejected until a memory-profile digest is
part of a selected plan. The actual ordinary and macro results, failure
controls and independent review determine P2D closure.

## Independent ordinary and macro result review

The ordinary [execution receipt](phase2b/artifacts/picorv32_execution.json),
its emitted `rtl.f`, `openroad.mk`, area CSV, finish report, synthesis check and
stdout were independently rehashed. The successful command, exact final
filelist and reports match the Phase 2A inspection and saved Phase 2B result.
The corrected 10 ps timing target failed; vectorless power is not qualified.
The selected legacy Perf CLI executed that final ordinary job, and the new
CLI and FastMCP inspect/plan calls agree on its plan digest.

The macro [area checkpoint](phase2c-memory-checkpoint.md) was independently
checked against the original scratch files. Its script, preflight, nine-line
filelist, zero-exit synthesis log/time record, netlist, memdiag, ODB, Yosys
area report and OpenROAD synthesis log match their published hashes. Compact
raw [logs and reports](phase2c/artifacts) are archived here with unchanged
hashes. OpenROAD loaded the named LEF master and wrote the ODB; the netlist
contains eight selected macro instances and four other classified arrays.
The earlier `ORD-2013` run is the actual missing-binding control. A pinned
SDC sourced with `CLK_PORT` unset failed in the documented source-only probe;
the pure mutated-clock control returns `unbound_area_only`. The latter Tcl
failure has no archived raw log, so it is not a measured synthesis run.

P2D-03 is supported for ordinary finish metrics and macro synthesis area only.
The macro result does not claim timing or behavioral equivalence. The macro
job did not use the ASIC MCP service, and the service cannot currently inspect
or normalize its nine-source plan. P2D-02 remains Open.

Focused verification: the Phase 2 inspection, ASIC service/repair, report and
directly implicated Phase 1 suites passed; syntax and diff checks were clean.
No extra simulator or ASIC run was used for this service checkpoint.
