# Perf roadmap checklist freeze, version 4

Date: 2026-12-16

## Decision and scope

The user asked whether the [gap review](perf-gap-review-2026-12-16.md)
had been incorporated into the existing frozen checks. Version 3 had added
only Phase 5. This version adds the review's concrete acceptance details
directly to 12 existing Phase 0–4 checks. It changes no ID, phase ownership,
check state or denominator. The added details are acceptance criteria, not
evidence that the checks have passed.

| Item | Version 3 | Version 4 |
| --- | --- | --- |
| Frozen checks | 73 | 73 |
| Existing IDs changed | None in version 3 | 12 check descriptions extended |
| Check state | 73 unchecked | 73 unchecked |
| Version 3 source | `e664f96` | Preserved in Git history |

## Exact wording delta

For each ID below, the old wording is the full check text at `e664f96`.
The new wording is that unchanged text followed by the exact appended
sentence or sentences below. Whitespace wrapping is not normative.

| Check | Wording appended in version 4 |
| --- | --- |
| P0C-02 | Confirm the intended top is retained; flag unconnected clocks, optimized-away logic and implausible resource ratios with source and report evidence. |
| P1C-01 | Include design boundary, target, corner, clock and constraint coverage, activity source, memory-model fidelity, frontend and mapping provenance; leave unknown dimensions null or absent. |
| P1C-02 | Use focused missing, malformed, truncated and contradictory report controls; distinguish an explicit measured zero from an absent field. |
| P1D-02 | Maintain a per-frontend and target parity table covering snapshot read failures, timeouts, synthesis-only fallback and Vivado source ordering. |
| P2A-03 | Record platform utilization, placement density, corner and timing margins as measurement assumptions. |
| P2B-02 | Keep standard-cell, sequential-cell, macro and physical footprint area distinct, including filler/tap overhead where reported. Power requires stated voltage, corner and vectorless assumptions or pinned VCD/SAIF activity; otherwise mark it unavailable. |
| P2C-03 | Check that the top and intended memory organization survive synthesis rather than inferring correctness from nonzero area or macro count alone. |
| P3A-02 | Separate advertised, installed, build-capable, metrics-capable, bitstream-capable and board-tested support. Identify out-of-context clocks and any name-inferred period as assumptions. |
| P3B-01 | Record every attempted parser and mapping engine, its version, failure stage and selected fallback; do not silently mix `abc9` and classic `abc` results. |
| P3B-02 | Include selected snapshot frontend options, fallback behavior and Vivado source ordering in the comparison. |
| P3B-03 | Record out-of-context and unconstrained-path flags and clock, generated clock, input/output and asynchronous-group coverage for timing claims. |
| P3C-01 | Report achieved Fmax and requested clock target separately, with a timing-objective outcome; keep Fmax out of resource-utilization rows and guard zero denominators. Missing WNS or power remains unavailable, and unsupported resource cells are identified. |

## Evidence effect

All 12 affected checks were unchecked before this amendment. Future linked
receipts must satisfy the expanded acceptance details; source inspection in
the gap review does not close them. The Phase 5 comparison gate remains a
separate cross-phase requirement. The review's suggested regressions are
focused examples, not a mandate to add one test for every sentence or run
all 202 configurations through synthesis.

Any later change to frozen wording, IDs or denominator requires another
versioned amendment with its reason, affected evidence and user decision.
