# Simulation config to synthesis-stage discovery: proposed workflow

This is a proposal for the ProcessorCI workflow. It does not amend the frozen
Perf checklist or claim that the current discovery runner implements the full
sequence.

## Contract and ownership

Discover publishes one immutable neutral config whose base source set, top,
language, include paths, defines, parameters, generated-source recipe and
source revision passed the selected **simulation lint/elaboration** frontend.
This is compile evidence, not processor behavior. The neutral resolver gives
each consumer an effective job and a digest. Perf discovers and qualifies
ASIC, FPGA metrics and FPGA hardware source selections at the **same core
top**. A PDK, FPGA device, memory macro library, Wrapper/Controller integration
and board constraints belong to versioned target or integration profiles,
not to the intrinsic core source list. Discover owns corrections needed by
every stage; Perf proposes stage-specific deltas; Wrapper owns generated
integration wiring. ProcessorCI Tests later inject workloads and check
behavior. Inspector consumes qualified observations and reports.

## Stage decision sequence

1. **Pin the input.** Resolve the Discover config and prepared tree. Hash the
   complete simulation source list, includes, generated outputs and target
   profile. Index the repository's HDL declarations, packages, manifests,
   includes and generated-file recipes into a bounded candidate universe.
   Preserve source order and any authored library boundaries.
2. **Plan each stage independently.** Keep the core top fixed. Select the
   stage's frontend, dialect, defines, parameters, target, clock, memory
   policy and required external libraries. Record the exact planned argv.
   ASIC, FPGA metrics and FPGA hardware may have different target assets;
   the hardware job also needs qualified Wrapper/Controller inputs.
3. **Probe the simulation source set first.** Run an inexpensive stage
   frontend and hierarchy/structural check with the stage settings. Attempt
   mapped synthesis only after this passes; place, route and bitstream work
   are later qualification steps. A passing exit still needs a retained top,
   expected instances, no unexpected black boxes or undriven critical nets,
   and plausible memories/resources.
4. **Classify failures and suspicious passes.** Parse tool-specific diagnostics
   into a versioned record: stage, command, exit, message ID if available,
   severity, source location, object/instance, tool version and raw-log hash.
   Combine that record with the active source graph and checked job inputs.
   A message is a lead, not a source-substitution decision.
5. **Search for a finite source delta.** For a missing or incompatible
   declaration, locate in-tree candidates from manifests and declaration
   indexes. Distinguish a source absent in all stages (return to Discover),
   a stage-only source, a same-declaration replacement, an order change, a
   generated artifact, and an external target library. Keep ambiguous matches
   unresolved; never take the first filename match.
6. **Prove a proposed delta.** In isolated scratch, compile exactly one
   candidate implementation of each declaration. Verify interface shape,
   selected parameters/defines, imports/includes, source provenance and
   active-hierarchy binding. Re-run the stage frontend and structural check,
   then the final synthesis input. Confirm that the excluded implementation
   is absent, the intended top and required state/memories survive, no new
   black box appears, and the observed tool inputs match the proposal.
   A synthesis-valid replacement is not automatically functionally
   equivalent; record that separate obligation for later tests or a formal
   equivalence check where the claim requires it.
7. **Route non-delta failures to repair.** Unsupported HDL, memory-size
   limits, missing macro views, clock/constraint errors, tool crashes and
   physical-flow failures go to the owning repair service. The service can
   propose one bounded change against the pinned failed job, replay it in
   scratch, and compare receipts. If the replay exposes a newly missing
   source, return to step 5. Preserve every failed attempt.
8. **Review and publish.** Emit an exact include/exclude/order proposal with
   file hashes, reasons, final argv, logs, structural outcome and unresolved
   limits. Independent review promotes an accepted source delta into a new
   neutral config version. A target-only repair remains in its target profile
   or job recipe. No stage silently edits Discover's published base.

## Diagnostic routing

| Observed boundary | First interpretation and next check |
| --- | --- |
| Unknown module/entity/package, missing include, or duplicate declaration | Search the pinned source universe and active hierarchy; distinguish missing common source, stage variant, wrong define/order and ambiguous candidates. |
| Parser or unsupported synthesis construct | Check language/frontend settings and source syntax. A legal simulation construct may need a synthesis variant or an owned RTL repair; the log alone does not choose one. |
| Undriven, empty or optimized-away design despite exit 0 | Inspect the netlist and source binding before accepting the file set. |
| Memory limit, missing macro or black box | Separate job capacity and target library/view binding from a core RTL variant. e603's memory threshold was a job repair, while its original `std_lvt.v` was a checked ASIC input. |
| Missing clock/constraint or placement/route failure | Keep source selection fixed until target binding and physical reports identify a source issue. |
| Tool crash, timeout or missing installation | Classify as environment/tool coverage; do not infer an RTL delta. |

## MCP shape and implementation order

MCP should use the same engine as the CLI. Read-only `inspect_config`,
`plan_stage`, `read_diagnostics` and `search_source_candidates` are useful
before a repair. `propose_delta`, `propose_repair` and `replay_candidate` work
on pinned disposable jobs; `result` exposes both original and replay receipts.
The agent may rank candidates and explain diagnostics, but deterministic
validation and review decide publication.

Implementation should proceed in bounded slices: (1) common diagnostic
schema and parsers trained on saved Yosys/Slang/GHDL/Vivado/ORFS logs;
(2) Discover-to-Perf input adapter from one linted neutral config and a
checked repository candidate index; (3) same-list stage probes and structural
oracles; (4) declaration-compatible candidate search and one-variant replay;
(5) MCP proposal/replay service; (6) representative cross-tool qualification
covering no delta, stage-only file, same-name replacement, macro library,
VHDL library and a non-delta synthesis repair. Keep final-job comparisons
and review receipts separate from the initial diagnostic probe.

The current Perf runner starts later in this sequence: it requires a supplied
candidate pool and stage settings or checked stage jobs. Its
[e603 library replay](phase0/e603-technology-library-provenance.md) and
[other parser reruns](phase0/remaining-discovery-algorithm-gaps.md) support
individual decisions, but they do not yet turn a simulation config into an
autonomous search of unlisted stage files.
