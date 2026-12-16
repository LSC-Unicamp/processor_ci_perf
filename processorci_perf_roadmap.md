# ProcessorCI Perf roadmap

## Goal and current boundary

Perf measures ASIC and FPGA implementations from a selected, reproducible
ProcessorCI job. FPGA core metrics, FPGA hardware, and ASIC synthesis are three
different results. Each receives its own MCP phase after a shared job and
execution foundation. LoC is outside Perf's scope.

This roadmap starts from the RV-Bench pinned Perf snapshot `0f2c24a`. Today
`main.py` and `core/asic.py`/`core/fpga.py` run the synthesis flows. RV-Bench's
`synth-asic` and `synth-fpga` adapters select the core and assemble inputs; its
`run-fpga` adapter loads a hardware bitstream and runs the serial test corpus.
Perf does not yet consume a neutral effective job or offer an MCP server. The
older RV-Bench `mcp-server` branch is an interface reference, not a compatible
implementation drop: its FPGA tool exposes neither target nor metrics/hardware
variant, has no `run-fpga` endpoint, and its ASIC macro code is absent from the
current pinned adapter.

Existing `python main.py` invocations and RV-Bench commands remain usable during
the migration. A neutral route is promoted only after comparing its exact final
source order, options, command, reports, and outcome with the selected legacy
route. A difference can be accepted with a recorded reason; parsing a neutral
document alone is not an execution certificate.

## Frozen Phase 0–2 checklist

Frozen on 2026-12-16 as version 1: **37 checks** with stable IDs, comprising
Phase 0 (12), Phase 1 (12), and Phase 2 (13). All begin unchecked. A check may
be marked `[x]` only with a linked source review, receipt, or focused test that
shows its stated outcome. An unavailable tool, ambiguous source, failed run,
or unsupported profile stays unchecked unless that check explicitly asks for
an honest unsupported result. Phase closure requires every check in that phase
to be marked. Phase 3 and Phase 4 are still roadmap proposals; their checks
are outside this freeze.

Implementation may be split across workers, but a reviewer integrates changes
and records evidence against the existing IDs. No worker may add a new check,
change an ID, or change the denominator as a routine implementation step. A
necessary scope correction requires a separately committed versioned amendment
that states the old and new wording/count, reason, affected evidence, and user
decision. The original version 1 checklist remains readable in Git history.
Small reversible edits need no new tests; selected compiler or synthesis runs
are reserved for behavior and final-job claims in the checks below.

## Configuration and ownership

The neutral `core-config/v1.1` document has the common ordered
`source_sets.files`, `source_sets.include_dirs`, `elaboration.top`, selected
design values, and stage deltas under `source_sets.stages.asic`,
`fpga_metrics`, and `fpga_hardware`. Stage defines and frontend flags live in
the matching `tool_options` entry. Discover publishes source and top evidence;
it does not fill a synthesis stage that it has not validated. The shared
configuration-contracts resolver produces the immutable effective job and its
provenance. Perf consumes it and records final tool invocations separately.

| Value | Owner and treatment |
| --- | --- |
| Base RTL, source revision, top, include directories, selected design parameters | Discover publication and neutral resolver; Perf verifies selected bytes before execution. |
| ASIC/FPGA stage include and exclude rules, synthesis defines, frontend flags, memory images | Perf proposes and qualifies stage-specific selections against the source graph and final tool inputs. Reviewed selections may enter the neutral document. |
| PDK, FPGA part/board, backend, timing target, resource budget | Versioned target catalog and explicit job request; these are not intrinsic core properties. |
| Clock port and constraint binding | Source-backed selection plus target constraint check; timing is unavailable until both bind to the implemented design. |
| ASIC memory organization, replacement binding, FakeRAM views and deviations | Perf synthesis asset/report with source and tool hashes; only reviewed intrinsic memory facts belong in a core config. |
| FPGA hardware Wrapper and Controller files and dual-memory role | Versioned Wrapper integration evidence and Controller/board assets; record their hashes in the final hardware job. |
| Board loading and serial tests | RV-Bench board scheduler, Controller and ProcessorCI Tests; Perf publishes the exact bitstream build receipt they consume. |

The neutral request cannot silently override source, top, or selected design
facts. The target profile joins the neutral effective job in a Perf run plan;
both digests are retained. A new authored neutral field requires a versioned
schema change and a comparison with the selected legacy job.

## Source delta discovery and qualification — Phase 0

The current Perf snapshot consumes RV-Bench's flat `files` list for ASIC and
both FPGA variants, with an optional metrics exclusion. This does not establish
that the same list is complete or appropriate for all three stages. Discover's
neutral `source_sets.files` is a validated selected source list, often proven
for simulation only. Perf must establish each synthesis stage independently
before publishing `source_sets.stages.*` changes.

### 0A. Pin the baseline and choose representatives

- [ ] **P0A-01** Capture the pinned source revision, preparation recipe,
  generated-file hashes, neutral base list, top, selected parameters, defines,
  include directories and VHDL libraries. Save each selected legacy ASIC,
  metrics and hardware command's final ordered RTL inputs and exact frontend,
  target and argv. Mark unavailable final inputs as unavailable; a dry run does
  not substitute for an executed input receipt.
- [ ] **P0A-02** Inventory all 202 selected configs without running all 202
  synthesis jobs. Record the presence and difference of `files`, `sim_files`,
  metrics exclusions, stage defines, memory images, generated files and known
  target-specific inputs. Publish the inventory counts and unresolved entries.
- [ ] **P0A-03** Pin a representative matrix before real-tool work: ordinary
  Verilog/SystemVerilog, VHDL libraries, generated HDL, distinct source lists,
  FPGA metrics exclusions, memory images/primitive models, selected parameter
  variants, and single/dual memory hardware. Record why each case was chosen
  and which of the three stages it exercises.

### 0B. Derive source changes from checked evidence

- [ ] **P0B-01** Build the selected stage source graph from manifests,
  declarations, instantiations, imports and textual includes under its actual
  defines and parameters. Map each missing module or package to an exact source
  file; retain ambiguity and duplicate-provider errors in the receipt.
- [ ] **P0B-02** Classify every proposed change as a missing common source,
  stage-only core source, stage replacement, order change, target asset or
  generated artifact. Send missing common-source findings to Discover; keep
  Wrapper, Controller, PDK/board libraries and VHDL conversion outputs out of
  core stage deltas.
- [ ] **P0B-03** Produce a reviewed proposal for each stage using only exact
  `include`, `exclude`, or order-only `ordered_override` entries. Give every
  added or removed path a source hash, reason and compile dependency; reject
  an ambiguous variant or unexplained exclusion. Keep target-dependent inputs
  in a versioned target profile unless a reviewed schema extension is needed.

The proposal disposition is fixed by this table:

| Difference | Disposition |
| --- | --- |
| RTL required in every selected stage but missing from Discover's base | Return the source-closure finding to Discover for a new reviewed base publication. |
| Core RTL or model required only for ASIC, metrics, or hardware | Propose an exact `source_sets.stages.<stage>.include` entry with source and compile evidence. |
| Base RTL replaced by a synthesis or board variant | Propose the exact stage `exclude` and `include` pair; prove that the excluded implementation does not remain instantiated. |
| Same members, different required compile order | Use `ordered_override` with its required reason, evidence reference and review target. The resolver permits it to reorder, not change membership. |
| Wrapper, Controller, board library, PDK cell, or generated VHDL conversion output | Record a pinned final-job asset or derived artifact outside the core source delta; hash it alongside the effective job. |
| Change required only by one board, PDK, or backend | Put it in the versioned target profile. If it changes core-stage semantics, propose a reviewed neutral schema extension instead of making a generic stage delta target-dependent. |

### 0C. Verify the three actual compile paths

- [ ] **P0C-01** Resolve each proposed neutral stage with the shared contracts
  package. Check that exclusions name base members, additions append without
  duplicates, overrides only reorder the same members, and all selected paths
  and VHDL libraries resolve within the pinned prepared source tree.
- [ ] **P0C-02** Run focused real frontend elaboration for the selected ASIC
  core top, FPGA metrics core top and FPGA hardware `fpga_top` with qualified
  Wrapper/Controller assets. Capture exact argv and logs; classify missing or
  duplicate definitions, unexpected black boxes, empty designs and hidden
  memories as unresolved rather than accepting a parser exit alone.
- [ ] **P0C-03** Compare each selected legacy and neutral stage's final source
  bytes/order, include paths, defines, parameters, libraries, frontend options,
  target assets, command and outcome. Record exact equality, reviewed intended
  drift or unavailable historical equality separately.

### 0D. Publish a source-selection receipt

- [ ] **P0D-01** Emit a receipt with base and stage digests, every path's
  provenance and hash, include/exclude/order rationale, target and derived
  artifact hashes, final frontend argv, compile outcome and comparison result.
  An unresolved stage retains its failing log and cannot claim closure.
- [ ] **P0D-02** Independently review the selected stage proposals, then
  publish accepted deltas into a new version of the single neutral config.
  Preserve the prior published input and attach its digest; do not edit it in
  place or silently promote a target-specific source as a generic delta.
- [ ] **P0D-03** Verify the receipt rejects changed source bytes, an altered
  stage membership/order or an unpinned target asset before a final job runs.
  One focused negative per distinct boundary is sufficient; preserve the
  selected legacy command while a stage remains unresolved.

The Phase 0 output is a reviewed source-selection receipt for each selected
stage: base digest, proposed include/exclude/order, per-path reason and hash,
target asset and generated-file digests, final ordered inputs, frontend argv,
compile outcome and equality disposition. Only accepted deltas enter the
next version of the single neutral config through a reviewed publication; Perf
does not mutate Discover's published input in place. The same receipt is the
starting evidence for the relevant ASIC, metrics or hardware MCP inspect tool.

**Phase 0 closure:** All 12 checks from P0A-01 through P0D-03 are marked with
linked evidence. Unknown source closure remains unsupported for that stage.

## Shared foundation — Phase 1

### 1A. Resolve the neutral input and target profile

- [ ] **P1A-01** Load a validated neutral core document and resolve the exact
  `asic`, `fpga_metrics` or `fpga_hardware` effective job through the shared
  configuration-contracts API. Preserve source order, top, selected parameter
  bindings, stage defines/flags, VHDL libraries and field provenance in the
  Perf plan; reject a legacy flat document as an implicit neutral job.
- [ ] **P1A-02** Resolve an explicit versioned target profile for PDK or FPGA
  part/board, backend, constraints, timing objective and execution limits. Join
  its digest to the neutral job digest without allowing a request to replace
  source, top or design facts. Report an undeclared target/backend as
  `unsupported` before starting synthesis.
- [ ] **P1A-03** Verify source revision, prepared and generated source bytes,
  stage assets and constraints against their receipts before tool launch.
  Reject missing, escaping, duplicate or changed inputs with a stable error
  code and the affected path; retain authored-source provenance separately.

### 1B. Build and execute a reproducible job

- [ ] **P1B-01** Create a typed immutable plan containing both digests, final
  ordered paths/hashes, top, clock, frontend and tool versions, exact argv,
  selected environment, cwd, limits and expected outputs. `inspect_job` and
  `plan_job` return this plan without invoking synthesis.
- [ ] **P1B-02** Run each job in a private scratch and results directory;
  enforce bounded wall time, memory and worker count. Keep concurrent ASIC,
  metrics and hardware jobs from sharing generated script or report paths.
- [ ] **P1B-03** Make `start_job` return a stable job ID and persist queued,
  running and terminal status. `get_job` retrieves progress and the final
  receipt after server restart or client disconnect; a long synthesis call
  does not hold one MCP request open for hours.

### 1C. Normalize results and diagnose failures

- [ ] **P1C-01** Save a typed result bound to the plan digest with the last
  reached tool stage, `measured`/`partial`/`failed`/`unsupported` status,
  metric values/units, validity reasons, tool versions, stdout/stderr and
  artifact hashes. Preserve the raw backend report beside normalized values.
- [ ] **P1C-02** Reject empty, nonfinite or placeholder measurements and a
  claimed timing value without bound clock and implementation evidence.
  Preserve legitimate synthesis-only utilization as `partial` with timing
  unavailable; a zero exit code cannot change this classification.
- [ ] **P1C-03** Classify failures from the exact stage log and command,
  including missing sources, frontend errors, target/physical failures,
  resources and environment. Publish a bounded repair proposal with its owning
  tool, original input digest and required replay gate; do not mutate the
  pinned source or promote a proposal automatically.

### 1D. Share one engine across CLI and MCP

- [ ] **P1D-01** Route the existing CLI and optional FastMCP adapter through
  the same inspect, plan, execute, status, result and repair service. MCP
  validates stage and target selections and exposes no arbitrary shell-command
  execution. Missing MCP dependencies do not break the CLI.
- [ ] **P1D-02** Preserve selected `python main.py` and RV-Bench invocations
  through compatibility adapters. Compare neutral and legacy final sources,
  argv, environment, reports and outcome on pinned jobs; record every reviewed
  difference before switching a production route.
- [ ] **P1D-03** Verify pure contracts and fail-closed inputs with focused
  checks, then run only the selected real-tool comparisons needed to establish
  CLI/MCP parity and scratch isolation. Document the commands and raw receipts
  so later phases can reuse them.

Diagnosis runs after every attempt, including partial reports. It uses the
actual stage log and effective command before proposing a change. Deterministic
resolution handles known source and target facts; an agent may propose a
binding, option, or patch when evidence is ambiguous. A proposal changes only
disposable job inputs until the owning tool reviews it. Failed attempts and
their input hashes remain available for comparison.

| Failure evidence | Repair owner |
| --- | --- |
| Missing or duplicate RTL declarations and wrong source variant | Discover source selection and a new neutral publication. |
| Incorrect core-to-standard interface, reset, or dual-memory wiring | Wrapper integration report and its behavioral check. |
| Unsupported frontend construct, missing synthesis image, constraint, memory macro, or stage report | Perf's selected ASIC or FPGA path. |
| Board loader, transport, or serial test failure | RV-Bench board operation, Controller, Communication, or Tests according to the recorded failing step. |
| Process crash, resource exhaustion, or missing installed tool | Execution profile and environment; no core correction is inferred. |

**Phase 1 closure:** All 12 checks from P1A-01 through P1D-03 are marked with
linked evidence. Equivalent CLI/MCP plans have identical digests, invalid
inputs fail before tool launch, and selected existing commands still run.

## ASIC synthesis and MCP — Phase 2 (`PERF-01`)

The ASIC MCP uses the shared Phase 1 service from the first inspection through
measurement and repair. The older RV-Bench memprobe/FakeRAM/memdiag work is an
input to adapt and verify against the current Perf and neutral job contract.

### 2A. Select and inspect the ASIC job

- [ ] **P2A-01** Resolve an explicit PDK and implemented backend from a
  versioned profile. Check installed tools, cell libraries, platform files and
  resource limits before launch. An unknown or unimplemented selection returns
  `unsupported`; the MCP does not silently choose another PDK or backend.
- [ ] **P2A-02** `inspect_asic_job` and `plan_asic` show the Phase 0 ASIC
  source receipt, effective top/parameters, ordered files, includes, defines,
  SLANG or VHDL conversion path, target assets, exact command and hashes.
  Verify the plan matches the selected actual input rather than a flat config
  guess; inspection launches no synthesis.
- [ ] **P2A-03** Bind the synthesis clock port to checked source evidence and
  confirm the SDC targets that port and its stated period. Preserve an
  unbound or absent clock as a classified area-only/unsupported timing result;
  `CLK_PORT=clk` alone cannot qualify timing.

### 2B. Execute and qualify ordinary synthesis

- [ ] **P2B-01** Execute one pinned ordinary ASIC job in isolated scratch with
  bounded resources. Save the final Yosys/OpenROAD argv, environment, tool
  versions, stage log, raw reports and source/target digests in its receipt.
- [ ] **P2B-02** Normalize area, timing and power independently with units,
  backend stage and validity. Reject empty, placeholder, nonfinite, zero-area
  or unbound-clock claims; preserve a reached synthesis stage and its partial
  report when placement or routing fails.
- [ ] **P2B-03** Compare the selected existing CLI/RV-Bench job with the
  neutral CLI and MCP job at final source order, options, command and measured
  outcome. Record intentional drift and keep legacy commands usable until the
  selected neutral route passes its comparison gate.

### 2C. Bind and verify ASIC memory macros

- [ ] **P2C-01** Probe elaborated memory organizations for one pinned
  memory-bearing core. Compare the actual width, depth, ports and instance
  count with any existing catalog; classify no arrays, hidden arrays,
  unsupported interfaces and incomplete bindings explicitly.
- [ ] **P2C-02** Produce a source-bound replacement proposal and generate the
  required FakeRAM LEF/Liberty views and scratch-only synthesis wrapper. Pin
  the generator, platform, memory shape, view hashes, wrapper hash and final
  filelist. Do not modify the prepared source tree.
- [ ] **P2C-03** Run the macro job and use a memdiag equivalent to compare
  expected and instantiated macro types/counts, remaining memory cells and
  black boxes. An explicit macro request with missing views or binding returns
  `unsupported`, not a successful no-macro measurement.
- [ ] **P2C-04** Record read latency, write-mask and other functional
  deviations of the chosen model in the result. The existing FakeRAM
  full-word-write substitution for byte-enabled writes qualifies an area
  estimation profile only; its result cannot claim functional equivalence.

### 2D. Expose the ASIC repair loop through MCP

- [ ] **P2D-01** Classify actual failure logs by source closure, frontend,
  memory-size limit, missing macro binding, PDN, floorplan, CTS/route,
  resource limit or execution environment. Route source and Wrapper failures
  to their owners, and distinguish a memory-size limit from an absent macro.
- [ ] **P2D-02** Expose ASIC inspect, plan, start, status, result, repair
  proposal and bounded replay through the shared MCP service. Every proposal
  names the failing job digest and one target/source/memory change; replay
  runs in disposable scratch and retains both the original and new receipts.
- [ ] **P2D-03** Independently review one ordinary and one macro-bound
  measured ASIC job, including a fail-closed missing-binding control and a
  failed or unbound clock control. Confirm both qualified jobs have final-job
  and report evidence and that the existing CLI route still works.

**Phase 2 closure:** All 13 checks from P2A-01 through P2D-03 are marked with
linked evidence. The ordinary and macro-bound jobs have valid stage-specific
metrics; failed binding and unbound clock cases retain their limitations.

## FPGA core metrics and MCP — Phase 3 (`PERF-02`)

The metrics path uses the core's resolved top and `fpga_metrics` source stage.
`inspect_fpga_metrics` exposes board/part, backend, selected frontend,
frontend flags, defines, memory images, latch policy, constraints, and source
order before synthesis. `plan_fpga_metrics` and `run_fpga_metrics` use the
shared operations and produce utilization and timing reports without a
bitstream. An FPGA target is selected for the measurement; its board pin
requirements are not silently applied to the standalone core top.

The result identifies synthesis, placement, and routing separately. A design
that synthesizes but does not fit or meet timing may provide usable synthesis
utilization with timing marked unavailable. Parser fallback and frontend
selection are recorded as actual executed choices. Diagnostic proposals can
address source selection, images, frontend compatibility, and constraints;
a failed fit or timing objective remains a reported design result until a
reviewed target or design change is made.

**Exit:** Selected Verilog/SystemVerilog and VHDL jobs reproduce their legacy
effective inputs or record reviewed differences. One placed measurement and
one synthesis-only partial outcome carry truthful metrics and stage status.
No metrics result can be consumed as a hardware bitstream.

## FPGA hardware and MCP — Phase 4 (`PERF-03`)

The hardware path starts from `fpga_hardware` core sources plus a qualified
Wrapper integration report, pinned Controller files, selected board profile,
constraints, and memory images. `inspect_fpga_hardware` shows the full
`fpga_top` graph and checks clock/reset, protocol, single/dual memory roles,
controller connections, pins, and loader support. A missing or incorrect
wrapper is referred to Wrapper repair; a board or image issue stays with the
hardware job. `plan_fpga_hardware` and `build_fpga_hardware` compile the exact
source and asset set and publish a bitstream hash with the successful build ID.

The board phase consumes that explicit build ID and hash. Extend RV-Bench's
existing `run-fpga` orchestration and MCP entry point to select the exact
successful hardware artifact, retain its board lock and volatile-only loader,
and run the chosen ProcessorCI Tests workload. Replace newest-file-by-mtime
selection with identity-checked artifact lookup. `--no-load` remains an
explicit diagnostic mode and cannot claim that the selected bitstream was
programmed during that run. Board, serial, Controller, and test outcomes remain
separate from synthesis success.

**Exit:** A selected hardware job yields a source-bound bitstream and a board
test receipt naming that hash. Wrong variant, stale artifact, missing board
profile, unsafe loader, bad Wrapper binding, and zero-test reports fail
closed. Physical board qualification is recorded as unavailable on hosts
without the pinned board and communication tools.

## MCP interface and release rules

Shared MCP operations are `inspect_job`, `plan_job`, `start_job`, `get_job`,
`classify_failure`, `propose_repair`, and `replay_repair`, parameterized by a
validated stage. ASIC, FPGA metrics, and FPGA hardware expose separate named
entry points with their own target and result schemas; a caller cannot turn a
metrics result into a hardware result by changing one flag. Read-only inspect
and plan tools run before synthesis and are useful even when no repair is
needed. The MCP adapter never has independent synthesis logic.

Phase 2 and Phase 3 can proceed in parallel after Phases 0 and 1. Phase 4
requires the stage source receipt, shared foundation, a qualified
Wrapper/Controller interface, and a board profile; it does not require a
metrics run for the same core. Release requires
the selected CLI/MCP comparisons, a documented unsupported result for absent
tools or boards, and versioned results that RV-Bench can index without parsing
free-form console output. The selected fixture set should exercise distinct
source roles, one VHDL conversion, memory images, one ASIC memory binding,
one partial FPGA metrics result, and one hardware build and board handoff.

No phase adds LoC to Perf. The earlier cross-tool `PERF-04` LoC proposal is
superseded by the user's scope decision and must be updated when that index is
next maintained.
