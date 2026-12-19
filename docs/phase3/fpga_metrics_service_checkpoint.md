# Selected FPGA metrics service checkpoint

The selected PicoRV32 job uses the Phase 1 neutral job runner through
`FpgaMetricsService`. The CLI operations are `metrics-inspect`, `metrics-plan`,
`metrics-start`, `metrics-status`, `metrics-result`, `metrics-repair`, and
`metrics-replay` under `python main.py job --catalog <catalog>`. The optional
MCP tools call those same CLI operations. `python main.py` and the RV-Bench
commands remain available.

The local catalog was built from `build_picorv32_catalog` with the published
Discover PicoRV32 config and checked source. It is an operator-owned selection
input outside this repository. Source and target inspection returned
`supported` and plan digest
`2c54128c4c20d2d258aed2c4c796b089ae59ffaf1f25ae7153ca1b53567a9afb`.
The one bounded neutral run has job ID
`47efc2d9b7980515f5b39794c71205ba8df103831ca1b1ab0bc429bd9bfa796d`.
It exited zero. The pinned flow record selected `read_verilog_sv` with `abc9`
on the first attempt. The report parser returned 1,826 TRELLIS_COMB cells,
573 TRELLIS_FF cells, 0 DP16KD blocks, 32 TRELLIS_RAMW cells, and a 101.55377
MHz out-of-context Fmax for the 25 MHz `clk` objective. WNS, power, bitstream,
board pin binding, and hardware execution remain unavailable. The clock-only
LPF is an intentional target difference from the Phase 0 board LPF, so the
new run is a selected job comparison rather than byte-identical final-job
equality.

The direct service, CLI, and MCP facade returned the same plan digest and
normalized result. The saved inspection is rechecked before result admission;
raw report, PNR, flow, synthesis log, and original command references are
checked against their execution hashes. A replay requires a separate catalog
selection, one reviewed source or target change, its pinned review receipt,
and a new disposable job ID. No repair replay was launched.

Focused verification: eight Phase 1 and Phase 3 tests passed, Python syntax
checks and `git diff --check` passed. Independent raw receipt review,
synthesis-only partial evidence, a qualified VHDL metrics job, and broader
Phase 3 closure remain pending.
