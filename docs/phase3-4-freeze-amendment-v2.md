# Perf roadmap checklist freeze, version 2

Date: 2026-12-16

## Decision and scope

The user requested that the remaining Perf roadmap phases receive the same
subphase breakdown, markable checks, implementation detail and freeze as
Phases 0–2. This amendment freezes Phase 3 (FPGA core metrics) and Phase 4
(FPGA hardware). It changes planning criteria only; no check is marked done
and no implementation or qualification is claimed.

## Change from version 1

| Item | Version 1 | Version 2 |
| --- | --- | --- |
| Frozen phases | 0–2 | 0–4 |
| Phase 0–2 checks | 37 | 37, unchanged IDs and wording |
| Phase 3 checks | Prose proposal, outside freeze | 12, P3A-01 through P3D-03 |
| Phase 4 checks | Prose proposal, outside freeze | 12, P4A-01 through P4D-03 |
| Total frozen checks | 37 | 61 |

The old freeze said, “Phase 3 and Phase 4 are still roadmap proposals; their
checks are outside this freeze.” The new roadmap points to this extension.
Phase 3's old exit required selected SV/VHDL comparisons, one placed result,
one synthesis-only partial result and no bitstream; those requirements now
appear in P3B, P3D and its closure statement. Phase 4's old exit required a
source-bound bitstream, a board test receipt naming its hash and fail-closed
controls; those requirements now appear in P4B–P4D and its closure statement.
Physical board qualification is explicit: an unavailable board gives an
honest unsupported result but cannot mark the real board checks complete.

## Evidence and review effect

Version 1 check evidence, IDs and denominator remain valid. No existing
receipt or result is promoted by this amendment. Future Phase 3/4 work must
attach source reviews, receipts or focused executable evidence to the new
IDs. A reviewer records actual unsupported tools, missing board access and
historical comparison gaps without treating them as passing measurements.
The original version 1 text remains available at commit `afc1773`.

Changing any frozen wording, ID or denominator again requires a separately
committed versioned amendment with the reason, affected evidence and user
decision. Small reversible edits need no new tests; compiler, synthesis and
board runs are reserved for claims that need them.
