# Exact stage candidate proof

`core.config_stage_candidate_proof.prove_candidate` accepts the saved
Discover input, baseline, and triage receipts; the same neutral config and
source root; one stage and one candidate path; and a pinned Yosys launcher.
It returns one `perf-config-stage-candidate-proof` proposal. It does not edit
or publish the config, and `qualification` remains `none`.

The bounded supported case is an unselected, Git-tracked Verilog/SystemVerilog
module proposed for exactly one of `asic` or `fpga_metrics`. The module must
be the unique lexical provider of the missing object. The neutral base,
effective simulation list and current stage list must agree so the returned
`proposed_patch` applies to `source_sets.files` without silently replacing an
existing delta. The proof recomputes the candidate index and diagnostics,
checks the source revision and all source hashes, then calls the existing
`propose_stage_delta` contract for exact include/exclude/order evidence.

One real Yosys or Yosys Slang frontend elaboration includes the proposed
source under the failing stage's exact defines and include order. Its JSON
module witness must identify the candidate's source, show a reachable
instance from the pinned top, and expose every port name, direction and
elaborated width. Every bound cell must connect all ports with those exact
widths. A frontend warning or error stops proof; the tool argv, version,
output hashes and elaborated JSON hash remain in the result. The candidate
index and file pins are rechecked after the frontend run.

The proof intentionally rejects parameterized modules, textual includes,
VHDL and mixed-language candidates, ambiguous providers, same-name
replacements, non-stage-only missing sources, existing source deltas, complex
paths and generated/untracked inputs. A common missing provider in both
stages is routed to Discover for source-list review. These cases need their
own exact interface, library or provenance evidence before any qualification.
An `active_interface_proven` status establishes this one source binding; it
does not establish structural preservation, mapped synthesis, a final job,
functional equivalence, or independent publication review. The frozen Perf
checklist is unchanged.
