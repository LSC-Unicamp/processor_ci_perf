# Phase 2D selected ASIC service checkpoint

Status: **Open**. The selected ASIC interface is implemented and source-only
checked; the running ordinary ASIC job was launched with the Phase 1 runner
before this interface existed, and the macro job has not run. Their measured
results still need independent review under the frozen P2D checks.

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

Focused verification: the Phase 2 inspection, ASIC service/repair, report and
directly implicated Phase 1 suites passed; syntax and diff checks were clean.
No extra simulator or ASIC run was used for this service checkpoint.
