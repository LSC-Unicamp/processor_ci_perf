# Phase 2D selected ASIC service checkpoint

Status: **Closed for the selected Phase 2 scope**. The ordinary and macro ASIC
jobs have independently reviewed measured receipts. The ordinary job was
launched with the Phase 1 runner before the ASIC facade existed; the selected
macro job was also run through the shared ASIC CLI/MCP service after its
private-input plan was admitted.

The [ASIC service](../core/backends/asic/service.py) extends the shared Phase 1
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

The [classifier](../core/backends/asic/repair.py) preserves the first matching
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

The ordinary Phase 2A inspector and Pico catalog remain one-source specific.
The selected nine-source riscv_fpga macro route has a separate exact catalog,
source-transform inspection, staged inputs and area-only result parser. A
memory-profile digest now participates in candidate identity and reviewed
single-axis replay validation, without changing legacy plan digests. A real
macro failure replay was not run; the shared replay path was exercised with
one reviewed target change in disposable scratch and retains both receipts.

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
The macro result does not claim timing or behavioral equivalence. The initial
hand-run macro checkpoint preceded the service; the separate service run below
qualifies the selected nine-source route.

## Selected macro job through the shared service

The selected [private plan](phase2d-macro-private-plan-checkpoint.md) resolves
the published Discover config and nine original source files. It pins eleven
staged inputs: the reviewed RAM wrapper and one-token Mandelbrot candidate,
FakeRAM LEF/Liberty, ROM, SDC, Make template, exact candidate patch, runner,
manifest and saved source inventory. The prepared-source verifier includes
the published ignored ROM through a temporary Git index without changing the
checkout index. Private `rtl.f` and `openroad.mk` use only these checked files.
The runner enforces 12 GiB available host memory and 4 GiB scratch space,
Docker's pinned image, two CPUs, a 16 GiB container limit, `make -j1`, and a
540 second in-container timeout below the service's 600 second watchdog.

One CLI `asic-start` launched job
`4e1c39ec937cd69f4af32cca2152b4c02a5a5f4563abb87c235efc79910ff162`
with plan digest
`8fa30e423f3fc1527e126b593d86dad3fd04a107173c4064c4e327b1f80dfdb0`.
The [saved plan](phase2d/artifacts/riscv_fpga_plan.json),
[prelaunch inspection](phase2d/artifacts/riscv_fpga_inspection.json) and
[execution receipt](phase2d/artifacts/riscv_fpga_receipt.json) have SHA-256
`5e2ec8aae553b08e43dc73991a53b9d61766c253846c1a2c19be9e5a17218865`,
`57ee315baf62dc37b1f454fb9a435aec79e851622c5074efb202c014b9c9aefb`
and `5157f8decd70f5fefa03c92b6150023c0e349862fa40f90bd8164b82f41fb0f1`.
All eleven staged bytes
and ten expected outputs were independently rehashed against the plan and
receipt. The run succeeded with exit 0, and the final nine-line filelist and
Make configuration are archived under [artifacts](phase2d/artifacts). The
recorded ODB SHA-256 is
`a044fbdc63c165e3a39df39e5849d58aad759eea43968a8ce9fddd882ebd9b07`;
its bytes remain in the local job
state. Compressed raw synthesis log, Yosys area report, `mem.json` and source
inventory are archived with the receipt for later review.

The [ASIC-specific result](phase2d/artifacts/riscv_fpga_asic_result.json)
qualifies synthesis area only: top hierarchical cell area 5056.135216 and
sequential area 626.94 in library area units, eight selected FakeRAM instances,
four separately classified unbound arrays, and no unexpected black boxes.
The generated macro LEF was imported and an ODB was written. Timing, power
and functional equivalence are unavailable for this profile, including the
asynchronous source RAM read, full-word macro write substitution, scratch
Mandelbrot edit and mixed Liberty time units. The generic Phase 1 result may
say `partial` because it has no generic metric observation; the ASIC-specific
`measurement_status=qualified_stage_result` is the area claim.

Independent review rebuilt the catalog plan and prelaunch inspection and
matched the saved raw hashes. CLI `asic-inspect`, `asic-plan`, `asic-status`
and `asic-result` returned the selected job; the installed FastMCP service's
corresponding tools returned the same plan digest and measured area. The
repair classifier's actual missing-macro, frontend and resource diagnostics
remain source-attributed, while one executable fixture demonstrates a reviewed
single-target replay with original and candidate receipts. This closes
P2D-02 for the frozen selected scope without claiming a macro failure replay.

Focused verification: the Phase 2 inspection, ASIC service/repair, report and
directly implicated Phase 1 suites passed; syntax and diff checks were clean.
No extra simulator or ASIC run was used for this service checkpoint.
