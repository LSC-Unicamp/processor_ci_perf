# Phase 0B source-delta candidate boundary

The frozen P0B checks require a stage graph under the actual defines and
parameters, then a reviewed exact source delta. `core/source_proposal.py`
implements only the structural proposal gate. It cannot infer live HDL
instantiation or certify a synthesis source set by itself. Every result has
status `candidate_requires_graph_and_frontend_review`.

## Evidence procedure

1. Pin the prepared source tree and the published neutral document. Use the
   configuration-contracts resolver to obtain the ordered base
   `source_sets.files` paths and VHDL libraries. Capture the executed
   frontend's final ordered core RTL inputs, active defines, parameters,
   include paths, top and source-graph diagnostics. Keep Wrapper,
   Controller, PDK/board and generated conversion files in a separate
   hashed asset receipt.
2. Map each path added to or removed from the core list to one
   `ChangeEvidence` with byte hash, reason, compile dependency and evidence
   reference. An addition is `stage_core` or a `replacement` naming exactly
   one excluded base file. An exclusion is `stage_exclusion`. A missing common
   source requests a new Discover publication; target assets and generated
   conversion outputs cannot enter the core delta. VHDL additions name their
   library. An order change requires a reviewed `OrderEvidence`.
3. Run `propose_stage_delta` against the pinned source tree. Its `patch`
   contains only exact `include`, `exclude` and, when needed,
   `ordered_override` fields compatible with `core-config/v1.1`. Its
   `input_hashes`, `classifications`, `change_evidence` and
   `final_core_files` form candidate receipt inputs. Hashes cover the
   complete base and added core paths, not external assets.
4. Independently review the active-define graph, ambiguous providers,
   included headers, generated variants and frontend elaboration. Resolve
   the candidate through configuration-contracts and compare final source
   order, libraries, options, command and outcome to the executed legacy
   job. Only then may a reviewed neutral document version be published.

## Pinned Ibex source-only checkpoint

The Discover Wrapper-qualified neutral Ibex document at
`processor_ci_discover/published/core-config/wrapper/v1/ibex.json` has SHA-256
`abf1559d35ea892f6723ffc17fb4e58df56b5cc8f2e5e32674503d0281254a85`
and 58 base files. The RV-Bench legacy config at
`RV-Bench/config/cores/ibex.json` has SHA-256
`4bd90ca5fcb2b824fa41ce89616d113f8dcf261daa4e0c873edca06c55b12216`
and lists the same 58 files in the same order. The prepared Ibex checkout is
at `19592a1fc7ba7e85427906cd4d86b8356b91a45d`. Treating the legacy
list as a *source-only candidate* yields empty `include` and `exclude`,
58 hashed core inputs and the candidate status. It does not prove that an
executed ASIC or FPGA frontend used these exact inputs or that they elaborate
under synthesis defines. The neutral document has six include directories
while the legacy flat config lists five; this source-only file comparison
does not resolve that final-job difference.

Discover's pinned static `order_sources` planner at SHA-256
`17d391e44a18cdfce8a17c9e4d370a686bafcd53457a63a35489c95a09d63196`
reports three missing `formal_tb_frag.svh` includes in this candidate list.
Those textual references can be conditionally inactive; a static scan
without the actual defines cannot settle them. This is a concrete reason to
leave P0B-01 unresolved until a frontend source graph and log are captured.

## Current disposition

The focused candidate controls pass for a replacement with reviewed order,
common-source and external-asset refusal, changed bytes, and a VHDL library
addition. P0B-01 through P0B-03 remain unchecked: no selected active-define
graph or reviewed stage-specific source change has been qualified. The
helper does not modify a published neutral config or a prepared source tree.
