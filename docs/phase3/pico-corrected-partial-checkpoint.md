# Corrected PicoRV32 synthesis-only metrics checkpoint

This source-only review covers deliberate partial job
`4cab99b2bd11283163c1278a19d4c2bae16025f454581182f0273cecf20508f5`
under `.perf-phase3-partial-fixed-state/`. Its plan digest is
`330aecf5efb23b342d8208c84b104ce1b598653c0b9e8aef9f4923a9508523c1`.
The saved plan, inspection and execution receipt have SHA-256 values
`169fec16e87701095a7a0d1336dcd7a834ce39857bfa6a746d98a7cdc23bc3b3`,
`337ea3f14596d8e1dae968dadfd1dcc9d74dbe64516ec21e8c29f318211d4d82`,
and `aac85c1d37d4c9a900c6a54d812b01d14abadcd00a9b0b14d7018fcda9f2975d`.
The five outputs in that receipt were rehashed independently:

| Output under `results/` | SHA-256 |
| --- | --- |
| `processor_ci_defines.vh` | `3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d` |
| `reports/colorlight_i9_flow.json` | `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad` |
| `reports/colorlight_i9_synthesis.log` | `26b2ae876b2f7b9ef42abe16255501ed9fee890027c3d13bb9687ae891966bfa` |
| `reports/colorlight_i9_report.csv` | `f3d105222557c09cfc6f75c080e407479d06ebfa585c3d99044bfebab0e35fa6` |
| `build/colorlight_i9.synth.json` | `6fbca86633e2ceee0c653d056904b6096ebfb82b74e9604be541e5dcc910ade9` |

The selected source/config and current driver pins match the placed Pico
job: one checked `picorv32.v`, top `picorv32`, Yosys 0.69+274,
`read_verilog_sv` with `abc9`, and the Perf clock-only LPF
`profiles/fpga_metrics/picorv32_core_clock25.lpf` (SHA-256
`d3e79b97ea359ca98eb8a32e2cef62e3b415fb8794a242856552ee69b637352c`).
The plan's source digest is
`a9d855392055f24a1cadeae02a6b877abf160ea688ea0f34a5383c1ced9ee043`.
Its target digest `d4f0ba3db5a6d11e05a5ad992bd4f25742592c9a6ce6d901bc3fe2adf7a8975b`
is distinct because inspection pins an intentional nextpnr failure flag.
The current driver SHA pins are `main.py` at
`e8d84d73ab7225dee44369c1bb0290d72601d5fececee5c7f7197825ec9341d0`
and `core/fpga.py` at
`45aafa864bed306a5ac02c0114f9865ef42928a1dabb2b01793ad6148bfecdbb`.

The outer command adds `--nextpnr-args=--processorci-partial-probe-unsupported`
to the ordinary core-only metrics argv. Saved stdout (SHA-256
`0bd4068be9c9b2df4be03a0e5563761e064898c9c7eb4c0c5f46b90c8e63aa55`)
shows the *actual* nextpnr command using the clock-only LPF, then the raw
diagnostic `unrecognised option '--processorci-partial-probe-unsupported'`.
The Yosys frontend flow records one successful `read_verilog_sv`/`abc9`
attempt; its synthesis JSON retains `picorv32` as top and matches the placed
job's synthesis netlist byte for byte. No place-route report or PNR JSON was
produced. The outer process exits 0 because Perf intentionally falls back to
its synthesis report; that exit is not a successful implementation.

The 92-byte fallback CSV reports `TRELLIS_COMB=1240` and
`TRELLIS_FF=573`. Source-only replay through the pinned-report normalizer
returns `partial_synthesis`: those two cell counts are measured at synthesis,
while memory counts are unavailable because the CSV omits them. The synthesis
netlist has 32 `TRELLIS_DPR16X4` cells, so missing memory rows cannot be
interpreted as zero. Achieved Fmax, timing-objective outcome and WNS are
unavailable; power, bitstream and board behavior are also unavailable. The
25 MHz `clk` setting is a requested target, not a measured result.

This test preserves the intended negative boundary after the LPF forwarding
correction. It shares the byte-pinned source and flow selection with the
Phase 0 Pico final job, whose receipt hash is
`5c2faf9b704239d396265700cfd030cdc0f179450353831cd42eef07ac729f1d`.
The injected flag makes its target/argv and outcome intentionally different.
The captured `result.json` still has `partial/no_backend_observations`; the
metrics service must attach this normalized partial result before consumers
can see the measured synthesis cells. This review launched no tool, made no
bitstream or board claim, and left the frozen checklist unchanged.
