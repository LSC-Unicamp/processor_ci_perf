# Phase 5 typed comparison and independent selected review

This checkpoint covers P5D-01 through P5D-03. The comparison operation
consumes two typed service results with `measurement_profile/v1`; it does not
rank cores. A missing or mismatched source/parameter identity, target,
boundary, stage, backend, clock/constraint scope, memory fidelity, frontend,
mapping, method, tool or parser provenance, structural preservation,
qualification level, metric or unit returns explicit reasons and no values.
Different known core identities are allowed when every requested measurement
dimension is compatible. Power additionally requires matching pinned activity
and a known corner. No missing value is converted to numeric zero.

## Selected directly comparable pair

Two serial PicoRV32 ECP5 core-only metric jobs ran through the current neutral
service in distinct isolated state roots. Each passed the 12 GiB available
memory and 4 GiB scratch launch gates and has a separate terminal receipt:

| Run | Job ID | Outcome |
| --- | --- | --- |
| A | `6442e2df71b73a04d2a7a758bfd7b3f1f3a0f2cd85721b3ca8909cd98562e4a8` | Exit zero; synthesis, place and route; qualified typed result |
| B | `e4054e03238726cebfef8a78df4111c8ee9772cef723ce1d1fdd2b7628b02c3a` | Exit zero; synthesis, place and route; qualified typed result |

Both [archived plans and receipts](artifacts/comparable_pair/archive_manifest.json)
bind the same one-source `picorv32.v` SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`,
source/parameter digest
`a9d855392055f24a1cadeae02a6b877abf160ea688ea0f34a5383c1ced9ee043`,
target digest
`5844551bef113ba0297ee0bb61ea219b958d53e7c034b1c556a2b9a6f534eb38`,
and exact planned argv SHA-256
`f179c0a0f18ee0986e772fd1eaf8ad215de449e0926c022c8ad5f0c9f7e3b749`.
Both select `read_verilog_sv` and `abc9` with the same byte-pinned Yosys and
nextpnr versions. Their profiles report `native_rtl_no_substituted_memory`,
verified structural top/clock/mapped memory, and the same clock-only 25 MHz
out-of-context objective. Numeric seed, hierarchy and optimization effort
were not specified by the target; their method identity records the same
`tool_default_unrecorded` choice and exact tool/argv pins. This is a
single-method comparison, not a claim about multi-seed variability.

Independent archive replay verified all **30** stored records against raw
size and SHA-256, re-ran the typed comparator on the archived result JSON,
and matched the saved [comparison](artifacts/comparable_pair/comparison.json).
Each plan has exactly one ordered source and all seven expected outputs, with
no missing or extra artifact. Both measured 1,826 `TRELLIS_COMB` cells and
101.55377197265625 MHz internal-clock Fmax. The comparator admits those two
specific dimensions. The timing value is out-of-context internal-clock
timing; I/O, generated and asynchronous path coverage and board timing remain
unqualified. WNS and power are unavailable.

## Incompatibility and other selected evidence

The focused [comparison checks](../../tests/test_measurement_comparison.py) reject
bare-core versus full-integration boundary, `abc9` versus `abc`, altered
memory-model fidelity and changed ASIC power activity, returning each reason
without exposing values. Missing identity and unavailable power fail closed.
The selected [ASIC raw report parser review](parser_checkpoint.md) independently
replayed the pinned Phase 2 Pico area CSV and finish report: 1,529.52948
library area units of standard cells, 1,135.66 MHz reported Fmax, failed
10 ps objective, and unavailable power. The selected
[FPGA methodology review](methodology_checkpoint.md) checks the Pico and
NEORV32 mapped top, clock and memory structures; the NEORV32 result remains
synthesis-only without placed timing. The substituted-memory `riscv_fpga`
macro-area candidate is outside this selected comparison cohort.

The selected FPGA pair uses the exact source and target inputs in its two
plans. The [legacy final-job comparison](../phase3/final-job-comparison.md)
records the older Pico clock-constraint and driver drift; exact historical
command equality is unavailable. No failed or partial run entered the selected
pair, and the capability matrix prevents a metrics-only result from being
treated as a board artifact. The genuine Vivado example in the parser corpus
is an optimized utilization format check, not a selected neutral Perf job;
that separate P5B-01 scope remains open.
