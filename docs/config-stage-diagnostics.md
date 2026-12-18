# Baseline diagnostic routing

`classify_stage_diagnostics(baseline, candidate_index=None)` consumes the
`perf-config-stage-baselines` receipt. It returns versioned, per-stage records
for Yosys and Yosys Slang messages: severity, category, source location when
reported, implicated object, probe phase, stream, line number and raw log hash.
The saved gzip/base64 streams are decoded and checked against their SHA-256
before parsing. Older receipts with only tails are marked `tail_only`; their
first visible error cannot establish the first error in the full run. Even
with complete per-stream logs, stdout/stderr interleaving is unknown.

Missing modules or packages, duplicate declarations and missing includes
request a candidate search. An exact, source-pinned candidate index with one
unselected declaration hint can produce a `source_delta_candidate` proposal.
Multiple providers, absent providers, conflicting error categories and a
message without a matching index stay `blocked_ambiguous`. A lexical hint is
not proof of active binding, synthesis suitability or equivalence. The index
must be independently rechecked against source bytes before a later stage
replay uses it.

Memory limits, target-library and clock errors route to their target/resource
owner as `repair_candidate` only when they are the sole parsed failure class.
Syntax, dialect, unsupported constructs and unknown errors remain blocked
pending source and tool-profile review. Tool environment errors or timeouts
report `unsupported`. All results retain `qualification: none`; the frozen
roadmap's candidate proof, final-input comparison and review gates are still
required before source publication.
