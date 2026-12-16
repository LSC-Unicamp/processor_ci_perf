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

1. Freeze the source revision, preparation recipe and generated outputs,
   neutral base list, top, selected parameters, defines, include directories,
   VHDL libraries and source hashes. Capture the existing RV-Bench command's
   **final ordered RTL inputs** for ASIC, FPGA metrics and FPGA hardware,
   including the actual frontend, target and options. Dry-run plans and flat
   config values are candidates, not proof of what a tool read.
2. Inventory all selected configs cheaply, then investigate a stratified set
   with real frontends. The audit includes cases with distinct `files` and
   `sim_files`, the existing FPGA metrics exclusions, generated HDL, VHDL
   libraries, memory images, FPGA primitives, parameter variants and
   single/dual memory wrappers. Avoid a full 202-core synthesis sweep while
   deriving the rules.
3. Build a source graph from authored manifests, declarations, instantiations,
   imports and textual includes using the **effective stage defines and
   parameters**. Compare that graph with the captured compile list. For each
   missing declaration, identify its exact owning file and reason; reject
   ambiguous duplicate providers or incompatible source variants. Recheck the
   proposed list with the same frontend path used by the production flow.
4. Classify each observed difference before editing a neutral document:

   | Difference | Disposition |
   | --- | --- |
   | RTL required in every selected stage but missing from Discover's base | Return the source-closure finding to Discover for a new reviewed base publication. |
   | Core RTL or model required only for ASIC, metrics, or hardware | Propose an exact `source_sets.stages.<stage>.include` entry with source and compile evidence. |
   | Base RTL replaced by a synthesis or board variant | Propose the exact stage `exclude` and `include` pair; prove that the excluded implementation does not remain instantiated. |
   | Same members, different required compile order | Use `ordered_override` with its required reason, evidence reference and review target. The resolver permits it to reorder, not change membership. |
   | Wrapper, Controller, board library, PDK cell, or generated VHDL conversion output | Record a pinned final-job asset or derived artifact outside the core source delta; hash it alongside the effective job. |
   | Change required only by one board, PDK, or backend | Put it in the versioned target profile. If it changes core-stage semantics, propose a reviewed neutral schema extension instead of making a generic stage delta target-dependent. |

5. Resolve the proposed neutral stage through the shared contracts package.
   Its `exclude` entries must name base members; `include` entries append to
   the retained base; a reviewed override may only reorder that resulting
   set. Compare absolute resolved paths, source bytes, order, libraries,
   include directories, defines, frontend flags and final tool arguments with
   the captured legacy job. Record each exact match or reviewed difference.
6. Elaborate the selected top with the real ASIC or FPGA frontend and inspect
   unresolved modules/packages, duplicate definitions, unexpected black boxes,
   an empty design and missing memory. ASIC validates its core top and memory
   policy; FPGA metrics validates the core top and stage images; FPGA hardware
   validates `fpga_top` plus qualified Wrapper/Controller assets and board
   constraints. A successful parser exit with a hollow design does not prove
   source closure. Preserve failures as `unresolved` with their logs.

The Phase 0 output is a reviewed source-selection receipt for each selected
stage: base digest, proposed include/exclude/order, per-path reason and hash,
target asset and generated-file digests, final ordered inputs, frontend argv,
compile outcome and equality disposition. Only accepted deltas enter the
next version of the single neutral config through a reviewed publication; Perf
does not mutate Discover's published input in place. The same receipt is the
starting evidence for the relevant ASIC, metrics or hardware MCP inspect tool.

**Exit:** The inventory identifies candidate differences for the 202-config
selection; selected representatives have actual final-input comparisons and
frontend outcomes for all three stages. Every promoted delta has a source
reason and a successful or explicitly limited compile check. Unknown source
closure remains unsupported for that stage.

## Shared foundation — Phase 1

1. Consume accepted Phase 0 source selections and resolve each of `asic`,
   `fpga_metrics`, and `fpga_hardware` through the shared
   configuration-contracts API. Apply stage deltas in their declared
   order and fail on missing, duplicate, or escaping paths. Retain VHDL library
   assignments, selected parameters, and distinct authored-source provenance.
2. Define a typed Perf plan: core/effective-job digest, target profile digest,
   final ordered inputs and hashes, top, clock/constraints, frontend, exact
   command and environment selections, tool versions, limits, and expected
   outputs. Resolve all paths before launching a tool. An isolated scratch
   directory belongs to each run.
3. Define a typed result with stage reached, `measured`/`partial`/`failed`/
   `unsupported` status, metric values and units, validity reasons, raw logs,
   artifact hashes, and the plan digest. An exit code alone cannot mark a
   measurement valid. One job ID names one immutable result and its artifacts.
4. Extract inspect, plan, launch, status, result, diagnostic classification,
   repair proposal, and repair replay operations into one service used by the
   existing CLI and an optional FastMCP adapter. Execution is asynchronous or
   queued for long synthesis jobs. MCP clients receive job IDs and structured
   errors; they do not wait on a multi-hour tool call.
5. Preserve existing CLI flags and RV-Bench adapter behavior through a
   compatibility entry point while migrating selected jobs. Record exact
   final-job comparisons rather than assuming the old dry-run plan is equal.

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

**Exit:** The three stage resolvers are deterministic on pinned fixtures;
equivalent CLI/MCP plans have identical digests; invalid source or target
inputs fail before a tool starts; selected old commands still run. Use pure
contract checks and a small number of real-tool comparison jobs. Avoid tests
that repeat implementation branches without testing a meaningful failure.

## ASIC synthesis and MCP — Phase 2 (`PERF-01`)

The ASIC path starts with `inspect_asic_job` and `plan_asic`, then runs and
diagnoses a selected PDK/backend flow. The MCP entry points call the Phase 1
service. The initial target profile records PDK, frontend, clock/SDC binding,
timing target, memory policy, and flow limits. Area, timing, and power are
reported independently; absent or unbound clock evidence cannot yield valid
timing. The actual OpenROAD/Yosys reports, argv, and source hashes travel with
the result.

The memory repair path reuses the older RV-Bench memprobe/FakeRAM/memdiag
concepts after adapting them to the current job contract. It classifies an
observed memory failure or missing-memory measurement, inventories elaborated
organizations, proposes a source-bound interface replacement, generates the
required LEF/Liberty and scratch-only synthesis wrapper, runs synthesis, and
checks expected versus instantiated macros. The plan records memory shape,
macro model, generated view hashes, and any functional deviation. An explicit
macro request that cannot bind returns `unsupported`; it does not silently
produce an ordinary no-macro area result. The known FakeRAM full-word-write
substitution for masked writes limits those measurements to the declared
estimation profile.

Diagnostics route missing source declarations to Discover, integration
failures to the owning Wrapper, frontend settings and memory bindings to the
ASIC path, and floorplan/PDN/CTS/route errors to the physical target profile.
Environment crashes, timeouts, and invalid metrics have distinct statuses.
A proposed repair is replayed in disposable scratch with bounded attempts;
the original failure remains attached to the result.

**Exit:** One pinned ordinary ASIC job and one memory-bearing job have
source/target/command receipts and valid stage-specific metrics or precise
unsupported outcomes. A failed macro binding and an unbound clock cannot be
reported as successful PPA. Existing ASIC CLI commands remain available.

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
