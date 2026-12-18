# Phase 1C result receipt checkpoint

`core.phase1_results` provides a pure normalization boundary for the frozen
P1C-01 through P1C-03 checks. It consumes one canonical `perf-job-plan/v1`
and matching terminal `perf-job-execution/v1` receipt. The plan digest, job
identity, command, and saved stdout, stderr, and selected report hashes must
match before a result is returned. The returned `perf-job-result/v1` retains
the exact plan digest, terminal status, last stage, metric values and units,
validity reasons, nullable context, log/report references, and all execution
artifact references. The caller persists that result beside the raw report.

Backend parsers supply an `observations` mapping with `metrics`, each metric's
value, unit and report SHA-256, `raw_report_sha256`, `report_complete`, and
optional context. This layer checks provenance, finite nonnegative values,
explicit zero versus absent values, expected metric names, and stage. An
implementation-stage timing claim additionally needs a bound positive clock
and an implementation-evidence hash present in the execution artifacts. A
successful synthesis-only job remains `partial`; an exit code of zero or an
empty expected metric list cannot make it `measured`. Unknown design boundary,
corner, constraint coverage, activity, memory fidelity, and mapping
provenance are null. Backend-specific parsing and report-to-value derivation
remain the backend parser's responsibility; a caller-supplied observation is
not independently extracted from a non-JSON tool report here.

Failure classification scans the saved, hash-checked stderr and stdout lines
in order, retains the first matching line and exact command, and offers only a
`candidate_only` proposal. The proposal names Discover, Perf, Wrapper, or the
execution profile as owner, binds the original neutral-input and plan digests,
and states a replay gate. Unknown failures stay unclassified. No source,
target, job, or report is changed by this module.

The focused pure tests cover explicit zero, synthesis-only partial status,
timing without bound evidence, placeholder/nonfinite/missing measurements,
changed report and plan hashes, exact missing-module attribution, and
unsupported status. No synthesis or simulator ran for this checkpoint.
