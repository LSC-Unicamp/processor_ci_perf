# Phase 3C FPGA result and diagnostic boundary

The selected ECP5 PicoRV32 Phase 0 receipt supplies a 552-byte decompressed
utilization CSV (SHA-256 `54d169652a036128fdce7c7435971ef0117e2b1f3fa7a1a48adb0ae15f59777f`)
and its checked PNR JSON (SHA-256
`b79cd6a745b54eb2c4bf527394ed3dc4b729db68c20568170b8645bcad41513a`).
The focused source-only replay verifies exact CSV/PNR cell counts and returns
1,826 combinational cells, 573 registers, zero `DP16KD` block RAMs and 32
`TRELLIS_RAMW` write ports. The CSV's `FMAX` row is treated as a legacy timing
encoding and never a resource. The source-bound `clk` request is 25 MHz; the
PNR achieved value is 101.55377197265625 MHz. WNS, power, bitstream and
board timing remain unavailable. The same CSV without PNR evidence is a
synthesis-only partial utilization result with unavailable timing. Nonfinite
values, changed bytes and unbound clock evidence fail closed.

The selected Riscuinho frontend stderr archive decompresses to 44 bytes
(SHA-256 `0172072e38061ae2229ea4ed7f1f27f4cb8ca88e38ee40689d4b2717d7417999`)
and contains `ERROR: Found 1 problems in 'check -assert'.` The classifier
retains that line and the caller-supplied first failed synthesis stage, with
no speculative repair proposal. Synthetic missing-image, no-fit, timing and
memory-exhaustion controls exercise ownership distinctions. The classifier
does not reconstruct cross-stream chronology; it checks stderr before stdout
and records the selected stream and line number.

`core.phase3_fpga_results.normalize_fpga_metrics` accepts absolute raw CSV
and optional PNR paths with SHA-256 pins, plan source/target digests, selected
clock request and source/constraint binding. Its return is a typed
`perf-fpga-core-metrics` result with a validity reason, resource cells and
groups, timing outcome, and raw report hashes. This is an ECP5 core metrics
profile only. Other targets require their own report contract.

`core.phase3_fpga_repair.classify_fpga_failure` takes pinned stdout/stderr
and plan/execution identity and returns the first selected diagnostic,
failure category and accountable owner. Only source or target asset and
frontend/constraint categories receive candidate repair proposals. No-fit
and timing failures remain design results. `validate_fpga_replay` checks the
original receipt, a separate reviewed-change receipt, exactly one changed
source or target digest, and disposable candidate paths. The shared service
is responsible for actually executing any replay.

No new synthesis, placement, routing, model, or board test ran for this
checkpoint. It does not qualify generated-clock, input/output, asynchronous
group or board timing coverage, and it does not close the Phase 3 gate alone.
