# Perf roadmap checklist freeze, version 3

Date: 2026-12-16

## Decision and reason

The user supplied the [repository gap review](perf-gap-review-2026-12-16.md)
and requested that its revised roadmap checks be frozen in a new version.
The review identifies a missing cross-phase rule: numbers from different
design boundaries, implementation stages, constraints, memory models or
tool methods cannot be compared as though they were the same measurement.
This amendment adds a separately identified measurement-quality phase. The
review remains a static, non-normative audit; the Phase 5 checks below are
the accepted, normative extension.

| Item | Version 2 | Version 3 |
| --- | --- | --- |
| Frozen phases | 0–4 | 0–5 |
| Phase 0–4 checks | 61 | 61, unchanged IDs and wording |
| Measurement-quality checks | None | 12, P5A-01 through P5D-03 |
| Total frozen checks | 61 | 73 |

The addition does not mark any prior or new check complete. The Phase 0–4
checks retain their original evidence requirements and denominators; this
extension specifies the typed measurement identity, parser conformance,
methodology and comparison gate applied to results they produce. Work on
Phase 5 may begin with the shared foundation and raw report corpus. Its final
comparison review requires qualified ASIC and FPGA metrics receipts, but does
not depend on a physical FPGA board run.

## Audit-to-check disposition

| Review finding | Frozen home |
| --- | --- |
| R-01, R-02, R-05, R-09: missing/zero report fields, Fmax calculation, partial results and resource coverage | P5B-02, P5B-03; existing P1C-02/P3C-01 still apply |
| R-03, R-07: clock assumptions, constraint coverage and ASIC physical assumptions | P5C-01 through P5C-03; existing P2A-03 still applies |
| R-04: frontend and mapping fallback | P5C-03 and P5D-01 |
| R-06: Gowin report absent | P5A-02 and P5B-01 |
| R-08: flat job and hardware integration | Existing P0, P1A-01 and P4A checks; no new ID |
| R-10: snapshot CLI parity | Existing P1D-02/P3B-02; no new ID |
| R-11: mutable work directories | Existing P1B-02/P1C-01; no new ID |

The review's minimum regression list guides focused evidence, not an
automatic expansion of test count. The selected corpus and one comparable
pair are enough for this freeze; all 202 configurations remain an inventory,
not a required synthesis matrix. Multi-seed variability analysis is deferred
until single-run identity and comparison are qualified. It is outside the
version 3 denominator.

## Evidence and future amendments

Source inspection alone does not qualify any metric or close a check. Existing
raw reports and receipts remain immutable; a result missing required identity
fields is labeled incomplete for comparison rather than silently backfilled
as a measured value. New parser or result evidence links to the relevant
Phase 5 ID. As in earlier versions, a further wording, ID or denominator
change needs a separately committed versioned amendment stating the reason,
affected evidence and user decision. Version 2 remains at commit `77f7f47`.
