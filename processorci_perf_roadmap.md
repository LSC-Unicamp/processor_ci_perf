# ProcessorCI Perf roadmap

## Goal and current boundary

Perf measures ASIC and FPGA implementations from a selected, reproducible
ProcessorCI job. FPGA core metrics, FPGA hardware, and ASIC synthesis are three
different results. Each receives its own MCP phase after a shared job and
execution foundation. LoC is outside Perf's scope.
The general workflow starts with a Discover config validated by simulation
lint, then qualifies stage-specific source selections and synthesis outcomes
without treating either compile result as processor behavior.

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
to be marked. Phase 3 and Phase 4 were subsequently frozen in the
[version 2 extension](docs/phase3-4-freeze-amendment-v2.md); the original
version 1 wording and denominator remain in Git history.

The [version 3 extension](docs/phase5-measurement-quality-freeze-amendment-v3.md)
adds 12 measurement-quality checks without changing the 61 Phase 0–4 check
statements. The current frozen denominator is **73 checks**. The linked
[gap review](docs/perf-gap-review-2026-12-16.md) is an audit appendix, not
completion evidence.

The [version 4 amendment](docs/phase0-4-quality-wording-amendment-v4.md)
adds the review's concrete acceptance details to selected Phase 0–4 checks.
Their IDs and the 73-check denominator remain unchanged; all checks were
unchecked at the version 4 freeze.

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

## ProcessorCI workflow and general source-stage discovery plan

The [simulation-to-synthesis proposal](docs/simulation-to-synthesis-discovery-workflow-proposal.md)
defines the next implementation path. It extends the selected Phase 0 source
checks into a reusable path from a Discover config to ASIC and FPGA jobs. This
section guides implementation; it does **not** change a frozen check, ID,
denominator, or completed representative result. The first
[Discover input and baseline probe slice](docs/discovery/config-to-stage-baseline.md)
and [candidate/diagnostic triage](docs/discovery/config-stage-triage.md) have executable
Yosys/Slang evidence. One [exact candidate proof](docs/discovery/config-stage-candidate-proof.md)
and [generic frontend replay](docs/discovery/config-stage-candidate-review.md) now cover
a bounded stage-only module addition. One synthetic candidate also passed an
independently reviewed [ECP5 target replay](docs/discovery/config-stage-fpga-target.md).
The pinned [e603 ASIC case](docs/phase0/e603-target-qualification-checkpoint.md)
proved an active ASIC RAM relative to the selected FPGA graph and pinned an
inactive target-library member. A later
[Discover publication](docs/phase0/checked-job-source-delta-closure.md)
selected an explicit simulation base and qualified the six-file FPGA frontend
input. The paired check
rechecks mapped ORFS synthesis. Broader backend diagnostic ingestion,
physical target qualification, reviewed neutral publication and general
candidate classes remain open.

Discover first publishes a source-pinned neutral config whose ordered files,
top, includes, language, parameters, defines and generated-source recipe pass
the selected simulation **lint/elaboration** frontend. Lint establishes that
the source set can be compiled for that mode. It does not establish processor
behavior. A lint failure returns to Discover's own source/config repair path.
The shared resolver turns the published config into immutable effective jobs.
RV-Bench coordinates those jobs and collects their receipts.

Perf then qualifies `asic`, `fpga_metrics` and `fpga_hardware` independently.
Each starts with the same Discover base files at the same core top, plus an
explicit versioned stage/target profile. The first attempt is a bounded
frontend, hierarchy and structural probe under that stage's actual defines,
parameters, libraries and include order. A successful probe permits mapped
synthesis; placement, routing and bitstream steps follow only when their
stage requires them. A failed probe or synthesis run enters source-delta
classification or repair. A zero exit still needs checks that the intended
top, state, memories and critical connections survived without unexpected
black boxes, empty logic or undriven signals.

Wrapper supplies qualified integration wiring for FPGA hardware and later
behavioral jobs; its Controller/board files remain integration assets, not
core source deltas. ASIC and standalone FPGA metrics can proceed without a
hardware Wrapper build. Inspector may consume the resolved core and qualified
observation bindings; ProcessorCI Tests subsequently inject programs and
check behavior. Neither lint nor synthesis substitutes for those tests.
Perf reports source/target identity and measurement limits to RV-Bench even
when no valid timing, power or bitstream result exists.

### Implement the general config-to-stage path

1. **Input adapter and candidate universe.** Consume a Discover-published,
   lint-backed neutral config and its source/preparation receipts directly.
   Index in-root HDL declarations, packages, textual includes, ordered
   manifests, generated outputs and known target libraries. Pin candidate
   bytes and provenance. The current checked-job adapter begins with already
   supplied ASIC/FPGA file pools; it cannot find a file absent from every
   supplied pool. Keep an unverified repository scan as candidates, never as
   an automatically accepted source list.
2. **Stage baseline probes.** Plan ASIC and FPGA metrics from the base list
   even when simulation lint passed. Plan FPGA hardware with qualified
   Wrapper/Controller assets. Record frontend, dialect, defines, parameters,
   compile order, target, library and exact argv before launch. Run the cheap
   stage frontend and structural checks first, then bounded synthesis. A
   stage-specific variant can be needed even when the base list parses.
3. **Diagnostic capture and routing.** Normalize Yosys/Slang, GHDL, ORFS and
   supported FPGA backend messages into a versioned record with tool/stage,
   code or message ID, severity, location, implicated object, exit status and
   raw-log hash. Match a message to the active source graph and checked job.
   Missing/duplicate declarations, include order and wrong stage variants
   invite a finite source search; an unsupported construct, memory-size
   limit, missing macro view, clock/constraint error, physical failure or
   environment failure goes to its owner. Multiple causes remain separate.
   No diagnostic string alone authorizes a file substitution.
4. **Candidate selection and proof.** Search only checked in-root sources,
   manifests, generated outputs and versioned target libraries. For a
   same-name alternative, compare declaration kind, ports, widths, parameters
   or generics, package/library identity and stage conditions. Compile one
   implementation at a time under the exact stage profile. Check active
   binding, selected final source order, missing/duplicate definitions,
   black boxes, retained top/state/memory and the final synthesis inputs.
   Distinguish a common missing source (Discover), a core stage include or
   replacement (Perf proposal), and a target-only library or model (target
   profile). Synthesis validity does not assert functional equivalence;
   preserve that obligation for later ProcessorCI Tests or a separately
   reviewed equivalence proof.
5. **MCP-assisted decision and replay.** Use one CLI/MCP engine for early
   inspection and planning, diagnostic reading, candidate search, source
   proposals and non-delta repair proposals. Each proposal names its owner,
   one pinned failing job and one bounded change. Replay in disposable
   scratch, retain both original and new receipts, and return to source
   classification if a repair exposes another missing provider. The agent
   can rank and explain candidates; deterministic gates and independent
   review control promotion.
6. **Publication and rollout.** Review exact include/exclude/order changes,
   path hashes, reasons, final argv, structural results and unresolved
   limitations. Publish an accepted delta as a *new* neutral config version;
   keep external target repairs in their versioned profile. Exercise a small
   pinned matrix with no delta, a stage-only source, a same-declaration
   replacement, a technology or FPGA library, VHDL library/order, and a
   synthesis failure requiring no source delta. Preserve existing commands
   and compare selected final jobs before route promotion.

Each stage probe returns a bounded disposition: `no_delta_candidate`,
`source_delta_candidate`, `repair_candidate`, `blocked_ambiguous`, or
`unsupported`. A candidate becomes `qualified` only after its final stage
inputs, structural result and independent review pass. A repair replay has a
fixed attempt budget and must identify new evidence before another attempt;
neither repeated failures nor a passing parser can silently promote a stage.

Implementation maps to the existing checks: P0A/P1A pin inputs; P0B indexes
and classifies candidate sources; P0C and P2B/P3B/P4B run real stage inputs;
P1C and P2D/P3C/P4D classify and replay repairs; P0D governs reviewed source
publication; Phase 5 qualifies resulting measurements. The selected PicoRV32
Phase 0 closure remains valid for its pinned profile and does not certify the
general simulation-config-to-stage path.

## Source delta discovery and qualification — Phase 0

The current Perf snapshot consumes RV-Bench's flat `files` list for ASIC and
both FPGA variants, with an optional metrics exclusion. This does not establish
that the same list is complete or appropriate for all three stages. Discover's
neutral `source_sets.files` is a validated selected source list, often proven
for simulation only. Perf must establish each synthesis stage independently
before publishing `source_sets.stages.*` changes.

### 0A. Pin the baseline and choose representatives

- [x] **P0A-01** Capture the pinned source revision, preparation recipe,
  generated-file hashes, neutral base list, top, selected parameters, defines,
  include directories and VHDL libraries. Save each selected legacy ASIC,
  metrics and hardware command's final ordered RTL inputs and exact frontend,
  target and argv. Mark unavailable final inputs as unavailable; a dry run does
  not substitute for an executed input receipt.
- [x] **P0A-02** Inventory all 202 selected configs without running all 202
  synthesis jobs. Record the presence and difference of `files`, `sim_files`,
  metrics exclusions, stage defines, memory images, generated files and known
  target-specific inputs. Publish the inventory counts and unresolved entries.
  Evidence: [pinned release inventory](docs/phase0/release_inventory.md).
- [x] **P0A-03** Pin a representative matrix before real-tool work: ordinary
  Verilog/SystemVerilog, VHDL libraries, generated HDL, distinct source lists,
  FPGA metrics exclusions, memory images/primitive models, selected parameter
  variants, and single/dual memory hardware. Record why each case was chosen
  and which of the three stages it exercises. Evidence:
  [seven-case matrix](docs/phase0/release_inventory.md#pinned-representative-candidates).

### 0B. Derive source changes from checked evidence

- [x] **P0B-01** Build the selected stage source graph from manifests,
  declarations, instantiations, imports and textual includes under its actual
  defines and parameters. Map each missing module or package to an exact source
  file; retain ambiguity and duplicate-provider errors in the receipt.
- [x] **P0B-02** Classify every proposed change as a missing common source,
  stage-only core source, stage replacement, order change, target asset or
  generated artifact. Send missing common-source findings to Discover; keep
  Wrapper, Controller, PDK/board libraries and VHDL conversion outputs out of
  core stage deltas.
- [x] **P0B-03** Produce a reviewed proposal for each stage using only exact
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

- [x] **P0C-01** Resolve each proposed neutral stage with the shared contracts
  package. Check that exclusions name base members, additions append without
  duplicates, overrides only reorder the same members, and all selected paths
  and VHDL libraries resolve within the pinned prepared source tree.
- [x] **P0C-02** Run focused real frontend elaboration for the selected ASIC
  core top, FPGA metrics core top and FPGA hardware `fpga_top` with qualified
  Wrapper/Controller assets. Capture exact argv and logs; classify missing or
  duplicate definitions, unexpected black boxes, empty designs and hidden
  memories as unresolved rather than accepting a parser exit alone. Confirm
  the intended top is retained; flag unconnected clocks, optimized-away logic
  and implausible resource ratios with source and report evidence.
- [x] **P0C-03** Compare each selected legacy and neutral stage's final source
  bytes/order, include paths, defines, parameters, libraries, frontend options,
  target assets, command and outcome. Record exact equality, reviewed intended
  drift or unavailable historical equality separately.

### 0D. Publish a source-selection receipt

- [x] **P0D-01** Emit a receipt with base and stage digests, every path's
  provenance and hash, include/exclude/order rationale, target and derived
  artifact hashes, final frontend argv, compile outcome and comparison result.
  An unresolved stage retains its failing log and cannot claim closure.
- [x] **P0D-02** Independently review the selected stage proposals, then
  publish accepted deltas into a new version of the single neutral config.
  Preserve the prior published input and attach its digest; do not edit it in
  place or silently promote a target-specific source as a generic delta.
- [x] **P0D-03** Verify the receipt rejects changed source bytes, an altered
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

- [x] **P1A-01** Load a validated neutral core document and resolve the exact
  `asic`, `fpga_metrics` or `fpga_hardware` effective job through the shared
  configuration-contracts API. Preserve source order, top, selected parameter
  bindings, stage defines/flags, VHDL libraries and field provenance in the
  Perf plan; reject a legacy flat document as an implicit neutral job.
- [x] **P1A-02** Resolve an explicit versioned target profile for PDK or FPGA
  part/board, backend, constraints, timing objective and execution limits. Join
  its digest to the neutral job digest without allowing a request to replace
  source, top or design facts. Report an undeclared target/backend as
  `unsupported` before starting synthesis.
- [x] **P1A-03** Verify source revision, prepared and generated source bytes,
  stage assets and constraints against their receipts before tool launch.
  Reject missing, escaping, duplicate or changed inputs with a stable error
  code and the affected path; retain authored-source provenance separately.

### 1B. Build and execute a reproducible job

- [x] **P1B-01** Create a typed immutable plan containing both digests, final
  ordered paths/hashes, top, clock, frontend and tool versions, exact argv,
  selected environment, cwd, limits and expected outputs. `inspect_job` and
  `plan_job` return this plan without invoking synthesis.
- [x] **P1B-02** Run each job in a private scratch and results directory;
  enforce bounded wall time, memory and worker count. Keep concurrent ASIC,
  metrics and hardware jobs from sharing generated script or report paths.
- [x] **P1B-03** Make `start_job` return a stable job ID and persist queued,
  running and terminal status. `get_job` retrieves progress and the final
  receipt after server restart or client disconnect; a long synthesis call
  does not hold one MCP request open for hours.

### 1C. Normalize results and diagnose failures

- [x] **P1C-01** Save a typed result bound to the plan digest with the last
  reached tool stage, `measured`/`partial`/`failed`/`unsupported` status,
  metric values/units, validity reasons, tool versions, stdout/stderr and
  artifact hashes. Preserve the raw backend report beside normalized values.
  Include design boundary, target, corner, clock and constraint coverage,
  activity source, memory-model fidelity, frontend and mapping provenance;
  leave unknown dimensions null or absent.
- [x] **P1C-02** Reject empty, nonfinite or placeholder measurements and a
  claimed timing value without bound clock and implementation evidence.
  Preserve legitimate synthesis-only utilization as `partial` with timing
  unavailable; a zero exit code cannot change this classification. Use focused
  missing, malformed, truncated and contradictory report controls; distinguish
  an explicit measured zero from an absent field.
- [x] **P1C-03** Classify failures from the exact stage log and command,
  including missing sources, frontend errors, target/physical failures,
  resources and environment. Publish a bounded repair proposal with its owning
  tool, original input digest and required replay gate; do not mutate the
  pinned source or promote a proposal automatically.

### 1D. Share one engine across CLI and MCP

- [x] **P1D-01** Route the existing CLI and optional FastMCP adapter through
  the same inspect, plan, execute, status, result and repair service. MCP
  validates stage and target selections and exposes no arbitrary shell-command
  execution. Missing MCP dependencies do not break the CLI.
- [x] **P1D-02** Preserve selected `python main.py` and RV-Bench invocations
  through compatibility adapters. Compare neutral and legacy final sources,
  argv, environment, reports and outcome on pinned jobs; record every reviewed
  difference before switching a production route. Maintain a per-frontend and
  target parity table covering snapshot read failures, timeouts,
  synthesis-only fallback and Vivado source ordering.
- [x] **P1D-03** Verify pure contracts and fail-closed inputs with focused
  checks, then run only the selected real-tool comparisons needed to establish
  CLI/MCP parity and scratch isolation. Document the commands and raw receipts
  so later phases can reuse them.

Phase 1 evidence and limitations: [shared-foundation checkpoint](docs/phase1/checkpoint.md).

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

- [x] **P2A-01** Resolve an explicit PDK and implemented backend from a
  versioned profile. Check installed tools, cell libraries, platform files and
  resource limits before launch. An unknown or unimplemented selection returns
  `unsupported`; the MCP does not silently choose another PDK or backend.
- [x] **P2A-02** `inspect_asic_job` and `plan_asic` show the Phase 0 ASIC
  source receipt, effective top/parameters, ordered files, includes, defines,
  SLANG or VHDL conversion path, target assets, exact command and hashes.
  Verify the plan matches the selected actual input rather than a flat config
  guess; inspection launches no synthesis.
- [x] **P2A-03** Bind the synthesis clock port to checked source evidence and
  confirm the SDC targets that port and its stated period. Preserve an
  unbound or absent clock as a classified area-only/unsupported timing result;
  `CLK_PORT=clk` alone cannot qualify timing. Record platform utilization,
  placement density, corner and timing margins as measurement assumptions.

P2A-01 through P2A-03 evidence: the pinned
[ASIC inspection checkpoint](docs/phase2a-asic-inspect-checkpoint.md) and
[inspection receipt](docs/phase2/artifacts/picorv32_asic_inspection.json)
verify the installed ASAP7/ORFS image, tools, platform and cell libraries,
source-bound `clk`, SDC binding, 10 ps unit and unbound-clock control. The
completed ordinary job emitted the exact planned `rtl.f` SHA-256
`f572baadd701f47d287ed01baaa2d87b90aaeb92be5722ada9ffba150bbd0cff`;
its terminal receipt pins the 19-byte file and final source order.

### 2B. Execute and qualify ordinary synthesis

- [x] **P2B-01** Execute one pinned ordinary ASIC job in isolated scratch with
  bounded resources. Save the final Yosys/OpenROAD argv, environment, tool
  versions, stage log, raw reports and source/target digests in its receipt.
- [x] **P2B-02** Normalize area, timing and power independently with units,
  backend stage and validity. Reject empty, placeholder, nonfinite, zero-area
  or unbound-clock claims; preserve a reached synthesis stage and its partial
  report when placement or routing fails. Keep standard-cell, sequential-cell,
  macro and physical footprint area distinct, including filler/tap overhead
  where reported. Power requires stated voltage, corner and vectorless
  assumptions or pinned VCD/SAIF activity; otherwise mark it unavailable.
- [x] **P2B-03** Compare the selected existing CLI/RV-Bench job with the
  neutral CLI and MCP job at final source order, options, command and measured
  outcome. Record intentional drift and keep legacy commands usable until the
  selected neutral route passes its comparison gate.

P2B-01 through P2B-03 evidence: the
[ordinary ASIC checkpoint](docs/phase2b-ordinary-asic-checkpoint.md),
[execution receipt](docs/phase2b/artifacts/picorv32_execution.json),
[typed result](docs/phase2b/artifacts/picorv32_normalized.json), and
[legacy comparison](docs/phase2b/artifacts/picorv32_comparison.json).
The isolated run finished with the same saved reports and final filelist;
the 10 ps timing objective failed and power is unqualified. The archived
full image/PDK identity was incomplete and is recorded as unavailable rather
than asserted equal. The current MCP and CLI plan digests agree.

### 2C. Bind and verify ASIC memory macros

- [x] **P2C-01** Probe elaborated memory organizations for one pinned
  memory-bearing core. Compare the actual width, depth, ports and instance
  count with any existing catalog; classify no arrays, hidden arrays,
  unsupported interfaces and incomplete bindings explicitly.
- [x] **P2C-02** Produce a source-bound replacement proposal and generate the
  required FakeRAM LEF/Liberty views and scratch-only synthesis wrapper. Pin
  the generator, platform, memory shape, view hashes, wrapper hash and final
  filelist. Do not modify the prepared source tree.
- [x] **P2C-03** Run the macro job and use a memdiag equivalent to compare
  expected and instantiated macro types/counts, remaining memory cells and
  black boxes. An explicit macro request with missing views or binding returns
  `unsupported`, not a successful no-macro measurement. Check that the top and
  intended memory organization survive synthesis rather than inferring
  correctness from nonzero area or macro count alone.
- [x] **P2C-04** Record read latency, write-mask and other functional
  deviations of the chosen model in the result. The existing FakeRAM
  full-word-write substitution for byte-enabled writes qualifies an area
  estimation profile only; its result cannot claim functional equivalence.

P2C-01 and P2C-02 evidence: the [memory handoff checkpoint](docs/phase2c-memory-checkpoint.md)
and [independent macro inspection](docs/phase2c-macro-inspect-checkpoint.md)
pin Discover's reviewed source preparation, the eight-lane scratch wrapper,
FakeRAM generator and views, ROM, ordered final filelist and corrected ASIC
clock command. The saved Yosys inventory found eight 1,024×8 RAM arrays with
asynchronous memory read ports, two separate clocked output/hold boundaries,
and four other arrays. The selected synchronous macro is therefore an
area-only candidate; measured macro synthesis remains open.

P2C-03 and P2C-04 evidence: the [macro area checkpoint](docs/phase2c-memory-checkpoint.md)
records one reviewed LEF retry with zero synthesis exit, a written ODB, eight
expected FakeRAM instances, four separately classified residual arrays and no
unexpected black boxes. The saved Yosys report gives a top hierarchical area
of 5056.135216 in its own units. The scratch source and macro model change
read and write behavior, so this is an area-estimation result only; timing and
functional equivalence remain unqualified.

### 2D. Expose the ASIC repair loop through MCP

- [x] **P2D-01** Classify actual failure logs by source closure, frontend,
  memory-size limit, missing macro binding, PDN, floorplan, CTS/route,
  resource limit or execution environment. Route source and Wrapper failures
  to their owners, and distinguish a memory-size limit from an absent macro.

P2D-01 evidence: the [ASIC repair classifier](core/phase2_asic_repair.py) and
[service checkpoint](docs/phase2d-asic-service-checkpoint.md) attribute saved
e603, RISCuinho, Pico and riscv_fpga failure lines to source, frontend,
memory-size, macro-binding and execution owners. Physical-stage and resource
rules have bounded controls; those failures did not occur in the selected
jobs.
- [x] **P2D-02** Expose ASIC inspect, plan, start, status, result, repair
  proposal and bounded replay through the shared MCP service. Every proposal
  names the failing job digest and one target/source/memory change; replay
  runs in disposable scratch and retains both the original and new receipts.

P2D-02 evidence: the [ASIC service checkpoint](docs/phase2d-asic-service-checkpoint.md)
records the actual selected macro inspect-to-result CLI/MCP route and its
[private job receipts](docs/phase2d/artifacts). One reviewed target-change
replay through the same service is covered by the isolated executable fixture;
the memory axis is digest-bound and checked source-only. No macro failure
replay or macro functional equivalence is claimed.
- [x] **P2D-03** Independently review one ordinary and one macro-bound
  measured ASIC job, including a fail-closed missing-binding control and a
  failed or unbound clock control. Confirm both qualified jobs have final-job
  and report evidence and that the existing CLI route still works.

P2D-03 evidence: the independent review in the
[ASIC service checkpoint](docs/phase2d-asic-service-checkpoint.md) rehashed
the [ordinary receipt](docs/phase2b/artifacts/picorv32_execution.json) and
the [macro synthesis evidence](docs/phase2c-memory-checkpoint.md), including
the archived [macro logs and reports](docs/phase2c/artifacts). The preceding
missing-LEF-master failure and the bounded unbound-clock control remain
failed controls. Ordinary finish metrics and macro synthesis area have
distinct qualifications; the macro job was not launched through the current
ASIC MCP service.

**Phase 2 closure:** All 13 checks from P2A-01 through P2D-03 are marked with
linked evidence. The ordinary and macro-bound jobs have valid stage-specific
metrics; failed binding and unbound clock cases retain their limitations.

## FPGA core metrics and MCP — Phase 3 (`PERF-02`)

Frozen in version 2 on 2026-12-16: **12 checks**. The metrics path measures
the resolved core top using the `fpga_metrics` source stage and an explicit
FPGA target. It does not assemble a board-level `fpga_top` or publish a
loadable bitstream.

### 3A. Inspect source and measurement target

- [x] **P3A-01** Consume the accepted Phase 0 `fpga_metrics` receipt and
  Phase 1 effective job. Verify the exact core top, ordered source hashes,
  libraries, defines, parameters and frontend flags before planning; reject
  an unreviewed source delta or a substituted Wrapper/Controller asset.
- [x] **P3A-02** Resolve a versioned FPGA target profile with part, backend,
  selected frontend, timing objective, constraints and execution limits.
  Inspect tool availability and supported backend/part combinations; report
  unsupported targets before synthesis. Do not apply board pin requirements
  to the standalone core top. Separate advertised, installed, build-capable,
  metrics-capable, bitstream-capable and board-tested support. Identify
  out-of-context clocks and any name-inferred period as assumptions.
- [x] **P3A-03** Inspect memory image paths and hashes, primitive models,
  latch policy, VHDL conversion/library requirements and target constraints.
  Reject missing or changed assets and incompatible options before launch;
  report each image or model's source and owner.

### 3B. Execute selected metrics jobs

- [x] **P3B-01** Make `inspect_fpga_metrics` and `plan_fpga_metrics` return the
  source and target evidence plus exact planned argv without synthesis.
  Execute through the shared isolated runner, recording actual frontend,
  fallback reason, tool versions, argv, limits and raw logs. Record every
  attempted parser and mapping engine, its version, failure stage and selected
  fallback; do not silently mix `abc9` and classic `abc` results.
- [x] **P3B-02** Execute one selected Verilog/SystemVerilog and one selected
  VHDL core metrics job. Compare each neutral final source order, options,
  command, reports and outcome with its legacy route; record exact equality,
  reviewed drift or unavailable historical evidence separately. Include
  selected snapshot frontend options, fallback behavior and Vivado source
  ordering in the comparison.
- [x] **P3B-03** Exercise one job reaching placement and one bounded job that
  synthesizes but cannot provide valid implementation timing. Record the last
  reached synthesis, place and route stages separately; retain synthesis
  utilization as `partial` where valid and never report an unbuilt bitstream.
  Record out-of-context and unconstrained-path flags and clock, generated
  clock, input/output and asynchronous-group coverage for timing claims.

### 3C. Normalize metrics and diagnose failures

- [x] **P3C-01** Parse raw backend reports into typed utilization and timing
  values with units, source stage, tool stage and validity reason. Check LUT,
  register and memory accounting against the selected backend's report;
  reject empty, nonfinite or placeholder values and timing without a bound
  clock and implementation evidence. Report achieved Fmax and requested clock
  target separately, with a timing-objective outcome; keep Fmax out of
  resource-utilization rows and guard zero denominators. Missing WNS or power
  remains unavailable, and unsupported resource cells are identified.
- [x] **P3C-02** Classify missing assets, frontend/parser incompatibility,
  latch rejection, synthesis failure, no-fit, timing failure, timeout and
  resource exhaustion without conflating a partial metric with success.
  Retain the first failing stage and raw diagnostic in the job receipt.
- [x] **P3C-03** Produce bounded repair proposals for source selection,
  images/models, frontend compatibility and constraints. Name the responsible
  source or target owner, preserve the original receipt and replay only a
  reviewed change in disposable scratch; a failed fit or timing objective
  remains a design result until a reviewed target or design change is made.

### 3D. Qualify the metrics MCP route

- [x] **P3D-01** Expose metrics-specific inspect, plan, start, status, result,
  classify, propose and replay entry points through the shared MCP service.
  Use the same runner and typed result as the CLI; reject a metrics result
  passed to hardware artifact selection.
- [x] **P3D-02** Compare selected CLI and MCP plans, final argv, receipt
  digests, stage results and normalized reports. Preserve existing `python
  main.py` and RV-Bench commands during migration; record intentional
  interface differences rather than silently changing their behavior.
- [x] **P3D-03** Independently review the selected placed and synthesis-only
  partial receipts, their legacy comparisons and a fail-closed changed-source
  or changed-target control. Confirm neither result exposes a loadable
  bitstream or claims board qualification.

**Phase 3 closure:** All 12 checks from P3A-01 through P3D-03 are marked
with linked evidence. At least one placed and one truthful synthesis-only
partial measurement are qualified; neither can be consumed as hardware.

Closed with per-check evidence in [the Phase 3 checkpoint](docs/phase3/closure-checkpoint.md).

## FPGA hardware and MCP — Phase 4 (`PERF-03`)

Frozen in version 2 on 2026-12-16 and amended by the
[version 5 board-availability decision](docs/phase4-board-availability-amendment-v5.md):
**12 checks**. The hardware path builds
the board-level `fpga_top` from the `fpga_hardware` core stage, qualified
Wrapper and Controller inputs, and an explicit board target. Physical board
qualification requires access to the pinned board and communication tools.
When the board is unavailable, Phase 4 may close only as a build-and-handoff
phase with an explicit unsupported physical-board result and no programming or
board-test claim.

### 4A. Qualify the integration graph and board target

- [x] **P4A-01** Consume the accepted `fpga_hardware` source receipt, neutral
  effective job and qualified Wrapper integration report. Pin Controller
  sources, generated assets and their hashes separately from core stage
  sources; reject a missing or mismatched integration report.
- [x] **P4A-02** Inspect the elaborated `fpga_top` graph under actual defines
  and parameters. Verify clock/reset, bus protocol, single/dual request roles,
  Controller-to-Wrapper connections, memory images and every board-facing
  port; route a bad Wrapper binding to Wrapper repair rather than masking it
  with a board constraint.
- [x] **P4A-03** Resolve the exact board/part, backend, clocks, pin constraints,
  loader protocol, communication tools and execution limits from a versioned
  target profile. Reject missing, changed or unsafe assets and unsupported
  backend/board combinations before a hardware build.

### 4B. Build and identify the hardware artifact

- [x] **P4B-01** Make `inspect_fpga_hardware` and `plan_fpga_hardware` return
  the full source/asset graph, target checks and final planned commands without
  synthesis. Run `build_fpga_hardware` through the shared isolated runner and
  preserve the existing CLI route.
- [x] **P4B-02** Execute one selected hardware build through its required
  synthesis, place, route and bitstream stages. Capture actual frontend and
  fallback, tool versions, argv, raw reports and stage status; a failed or
  partial build must not publish a loadable artifact.
- [x] **P4B-03** Publish the successful bitstream with its content hash,
  build ID, effective-job and target digests, source/asset hashes and board
  identity. Compare selected neutral and legacy final inputs/commands/outcome,
  recording reviewed differences or unavailable historical evidence.

### 4C. Hand off to the board and run the workload

- [x] **P4C-01** Extend RV-Bench `run-fpga` and the MCP board entry point to
  select a successful artifact by explicit build ID and matching bitstream
  hash. Remove newest-file-by-mtime selection for the qualified route; reject
  stale, wrong-board, wrong-variant and hash-mismatched artifacts.
- [x] **P4C-02** Verify the pinned board lock and qualified volatile-loader
  contract before any load. If the board is unavailable, record an explicit
  `unsupported` board receipt with the selected build and board identity;
  do not program hardware or claim board qualification. Keep `--no-load` as
  a separate diagnostic receipt that cannot claim programming.
- [x] **P4C-03** Select a nonempty ProcessorCI Tests workload for the pinned
  artifact and verify the runner/Controller command and typed result parser
  with bounded source-only controls. If the board is unavailable, report
  test execution as `unsupported`, with zero executed tests and no serial
  result; distinguish build, programming, Controller, communication and test
  failures without inventing a passing board run.

### 4D. Qualify the hardware MCP route and release boundary

- [x] **P4D-01** Expose hardware-specific inspect, plan, start, status,
  result, classify, propose and bounded replay through the shared MCP service.
  Compare selected CLI and MCP plans, final commands, artifact identity and
  the board handoff or `unsupported` receipt; the MCP adapter must not
  duplicate build or loader logic.
- [x] **P4D-02** Classify missing board/tools, bad Wrapper binding, unsafe
  loader, wrong artifact, build-stage failure, board/programming failure and
  zero-test outcome with stable codes. Proposed fixes name the owner and
  failing digest; replay preserves original and revised receipts and cannot
  silently replace source, target or hardware identity.
- [x] **P4D-03** Independently review the selected build and board handoff
  or `unsupported` receipts plus fail-closed wrong-variant, stale-artifact,
  missing-board, unsafe-loader, bad-binding and zero-test controls. Confirm
  every handoff names the built hash, metrics-only results cannot enter this
  path, and no absent-board result claims physical qualification.

**Phase 4 closure:** All 12 checks from P4A-01 through P4D-03 are marked
with linked evidence, including a selected full bitstream build and an exact
artifact handoff. On hosts without the board, a pinned `unsupported` board
receipt and source-only workload controls replace the physical run for Phase
4 closure; they do not qualify programming, communication or board tests.

Closed for the amended build-and-handoff scope with per-check evidence in
[the Phase 4 checkpoint](docs/phase4/closure_checkpoint.md). Physical board
qualification remains unavailable.

## Measurement quality and comparability — Phase 5 (`PERF-QUALITY`)

Frozen in version 3 on 2026-12-16: **12 checks**. This cross-phase gate makes
ASIC area, FPGA utilization, timing and power claims interpretable before any
core comparison. It can start while Phases 1–3 are implemented; it does not
require the Phase 4 physical board run. All 202 configurations are inventory
scope, not a real-tool execution requirement.

### 5A. Define measurement identity and qualification levels

- [x] **P5A-01** Add a versioned `measurement_profile/v1` section to typed
  results, bound to the source/parameter and target digests. Record design
  boundary (bare core or full FPGA integration), implementation stage,
  backend and tool versions, part or PDK, PVT corner, clock objective and
  constraint coverage, activity source, memory-model fidelity, frontend,
  mapping method and validity reason. Unknown dimensions remain null or
  absent, never fabricated numeric zeros.
- [x] **P5A-02** Publish a target capability matrix that distinguishes
  advertised, installed, build-capable, metrics-capable, bitstream-capable and
  board-tested status per backend and target. Define area-only,
  timing-qualified, vectorless-power and activity-qualified-power result
  levels. Return `unsupported` for a missing report implementation, including
  current Gowin metrics, instead of treating a successful build as a metric.
- [x] **P5A-03** Verify each selected measured design retains its intended
  top, clock and memory organization. Flag unexpected black boxes,
  unconnected clocks, optimized-away logic or memories, and implausible
  resource ratios against elaboration and raw reports. A nonzero area or a
  compiler exit alone cannot establish design preservation.

### 5B. Qualify raw-report parsers

- [x] **P5B-01** Pin a small corpus of real raw reports and parser/tool
  versions for the selected ORFS, Yosys/ECP5, nextpnr and Vivado routes.
  Qualify each parser against source fields, units and stage markers; add
  Gowin only after a reporting implementation exists. A new backend report
  format or version requires renewed parser qualification.
- [x] **P5B-02** Check missing, malformed, truncated and stale reports,
  unrecognized resource cells, zero achieved frequency, empty utilization,
  absent power and synthesis-only fallback. Keep a missing field unavailable
  rather than using `0.0`; accept a genuine zero only when the raw field and
  reached stage explicitly support it. Retain valid partial utilization
  without inventing placed or routed timing.
- [x] **P5B-03** Report `fmax_mhz` and `clock_target_mhz` as separate typed
  dimensions with a timing-objective outcome. Keep Fmax out of generic
  resource-utilization rows, guard derived ratios against zero or invalid
  inputs, and reconcile WNS/TNS and achieved frequency with the raw report,
  clock coverage and implementation stage.

### 5C. Record timing, area and power methodology

- [x] **P5C-01** Record which clocks, generated clocks, input/output paths
  and asynchronous groups are constrained at the measured stage. Label
  out-of-context and unconstrained-path results as such; a clock period
  inferred from a port name is a measurement assumption, not verified timing
  intent. Unbound clocks qualify only area or utilization, not timing.
- [x] **P5C-02** Keep standard-cell, sequential-cell, macro and physical
  footprint area separate, including filler/tap overhead where reported.
  Power names the voltage, corner and vectorless assumptions or a pinned
  VCD/SAIF activity source. An unsupported or incomplete power flow reports
  `unavailable`; a substituted memory model cannot claim functional
  equivalence without independent behavioral evidence.
- [x] **P5C-03** Version method choices in the target profile and receipt:
  optimization effort, placement density, hierarchy, seed, frontend and
  mapping engine. Preserve every attempted parser, fallback reason, reached
  stage and selected `abc9` or classic `abc` mapping with tool/plugin version.
  A fallback that changes method identity cannot silently join an existing
  comparison cohort.

### 5D. Gate comparisons and review the selected evidence

- [x] **P5D-01** Provide a typed comparison operation that returns compatible
  only when both source/parameter identities are known and design boundary,
  target, stage, metric kind/units, constraints, corner, memory fidelity,
  power-activity level and tool method support the requested comparison.
  Different core identities are allowed for a qualified cross-core
  comparison. Return an explicit reason for every incompatible dimension
  instead of a combined ranking.
- [x] **P5D-02** Exercise one selected directly comparable result pair and
  focused incompatibility controls for bare-core out-of-context versus full
  hardware, `abc9` versus `abc`, and changed ASIC memory model or activity.
  Preserve the raw receipts and check source/target digests; no cross-target
  ranking is inferred from a common metric name.
- [x] **P5D-03** Independently review a selected ASIC and FPGA metrics result,
  the comparable pair, incompatibility reasons, raw-report parser evidence
  and legacy snapshot command parity. Verify missing and extra source files,
  failed or partial runs, and unavailable historical equality retain their
  limitations. Optional multi-seed variability work follows single-run
  qualification and is outside this freeze.

**Phase 5 closure:** All 12 checks from P5A-01 through P5D-03 are marked
with linked evidence. No comparison or ranking may use a result with missing
identity, invalid metrics or incompatible methodology.

Current status: **12/12** checks have selected evidence; Phase 5 is closed
for the selected jobs and labeled metric scopes.
See the [Phase 5 status checkpoint](docs/phase5/status_checkpoint.md).

## MCP interface and release rules

Shared MCP operations are `inspect_job`, `plan_job`, `start_job`, `get_job`,
`classify_failure`, `propose_repair`, and `replay_repair`, parameterized by a
validated stage. ASIC, FPGA metrics, and FPGA hardware expose separate named
entry points with their own target and result schemas; a caller cannot turn a
metrics result into a hardware result by changing one flag. Read-only inspect
and plan tools run before synthesis and are useful even when no repair is
needed. The MCP adapter never has independent synthesis logic.

The proposed general source-discovery extension adds read-only candidate
inspection and a bounded source-delta proposal/replay surface to that same
engine. Its tool names and schemas must be versioned before implementation;
this roadmap addition does not add a frozen MCP check. These tools expose
diagnostics and candidate provenance before synthesis as well as after a
failed run.

Phase 2 and Phase 3 can proceed in parallel after Phases 0 and 1. Phase 4
requires the stage source receipt, shared foundation, a qualified
Wrapper/Controller interface, and a board profile; it does not require a
metrics run for the same core. Release requires
the selected CLI/MCP comparisons, a documented unsupported result for absent
tools or boards, and versioned results that RV-Bench can index without parsing
free-form console output. The selected fixture set should exercise distinct
source roles, one VHDL conversion, memory images, one ASIC memory binding,
one partial FPGA metrics result, and one hardware build and board handoff.

Phase 5 parser and profile work may begin alongside the shared foundation;
its comparison closure uses qualified Phase 2 and Phase 3 results and is
independent of Phase 4 board availability. Preserve the RV-Bench snapshot's
selected CLI behaviors for read failures, timeouts, synthesis-only fallback,
frontend choice and Vivado source order. Do not expand to 202 synthesis runs,
new PDKs or automatic patching before the selected source, metric and receipt
gates are qualified.

No phase adds LoC to Perf. The earlier cross-tool `PERF-04` LoC proposal is
superseded by the user's scope decision and must be updated when that index is
next maintained.
