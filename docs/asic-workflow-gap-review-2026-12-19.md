# ASIC workflow check after the FPGA corpus

This review exercised the current selected ASIC CLI against two existing,
byte-pinned real-core jobs. It did not launch another Docker synthesis or alter
core RTL. The frozen Phase 2 checklist and its selected closure stay unchanged.

The previously cached PicoRV32 catalog returned `missing_asic_evidence`
because it predates the manifest and Phase 0 receipt hash fields now required
by `AsicService`. Rebuilding the operator-owned catalog from the unchanged
selected plan with `python -m scripts.asic_catalog` produced catalog SHA-256
`21497cd891db02da54fc35570de1bb757cec9c245df5ba334bf5e0702dfd5a43`.
The current `asic-inspect` and `asic-plan` commands then succeeded with the
original plan digest
`c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6`.
This is a stale local catalog, not a failed source or PDK job.

The saved riscv_fpga macro catalog passed `asic-inspect`, `asic-plan`, and
`asic-result`. The result still qualifies synthesis area only: eight selected
FakeRAM instances, four separately classified arrays, no timing or functional
equivalence claim. A fresh result call exposed a metadata error: the attached
measurement profile said `implementation_stage=process`, even though the
verified ASIC result said `stage=synth`. The profile now prefers a recognized
normalized ASIC stage over the shared runner's generic process stage. The
same saved job now reports `implementation_stage=synth` and retains only
`area_only` qualification.

Two limits remain visible in that result. The selected macro service's
prelaunch inspection does not carry its earlier source-backed clock proof into
the measurement profile, so `constraint_coverage.reason` is `unbound_clock`.
The macro and standard-cell Liberty units also differ, and timing remains
unqualified regardless of that metadata gap. `design_preservation` remains
`unavailable` in the generic measurement profile: the specific macro count,
top area and zero-problem Yosys check do not constitute a reviewed whole-core
structural-preservation receipt. Neither unknown was promoted to a claim.

The executable ASIC service is still selected-job scoped: ordinary PicoRV32
and the riscv_fpga macro area profile. The FPGA 30-core corpus did not exercise
ASIC final jobs for the other cores. A broader ASIC check needs a finite
selection of additional Discover-neutral configs, pinned PDK/clock and memory
profiles, and bounded final-job receipts before attributing new failures to
Perf, source RTL, libraries or resource limits. This review found no new ASIC
frontend or physical-stage tool failure because it ran no new synthesis.
