# PicoRV32 FPGA metrics inspection checkpoint

This is the bounded Phase 3A source and target inspection for one selected
PicoRV32 metrics job. It does not run synthesis or qualify a bitstream.

## Accepted source and earlier evidence

- Discover published `published/core-config/perf/v1/picorv32.json` at SHA-256
  `71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`.
- The checked nested PicoRV32 repository is at revision
  `87c89acc18994c8cf9a2311e871818e87d304568`. Its sole selected
  `picorv32.v` has SHA-256
  `0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
- The accepted Phase 0 metrics final-job receipt is
  `docs/phase0/artifacts/picorv32_metrics_final_receipt.json`, SHA-256
  `5c2faf9b704239d396265700cfd030cdc0f179450353831cd42eef07ac729f1d`.
  It executed a one-source `picorv32` job with empty includes, defines and
  frontend flags, Yosys Verilog frontend with ABC9, a 25 MHz named `clk`
  objective, and nextpnr ECP5 out-of-context placement. Its board LPF was
  selected implicitly; this checkpoint does not claim identical target inputs.

## Phase 3A target

The versioned target profile is
`profiles/fpga_metrics/picorv32_ecp5_45f.json` and its review manifest is
`profiles/fpga_metrics/picorv32_ecp5_45f_manifest.json`. The ECP5 45F,
CABGA381, speed-6 part follows the checked `colorlight_i9` mapping. The
explicit LPF contains only `FREQUENCY PORT "clk" 25.0 MHz;`; its SHA-256 is
`d3e79b97ea359ca98eb8a32e2cef62e3b415fb8794a242856552ee69b637352c`.
The 40 ns period is an out-of-context assumption inferred from the source
clock name. There are no core-top board pin requirements.

The exact selected source has no image, primitive-model or VHDL-conversion
asset in this metrics job. The reviewed latch policy is reject. The manifest
records the Discover source owner, Perf constraint owner, two installed tool
wrappers and their exact hashes and versions. Its support distinction is:
advertised, installed, build-capable and metrics-capable for this selected
profile; bitstream capability is unverified for the core-only job, and no
board execution has been tested. Missing tools produce an unsupported
inspection result. Changed source, config, manifest, tool or target bytes are
rejected before any synthesis launch.

`inspect_fpga_metrics(inputs, plan, manifest_path=..., phase0_receipt_path=...)`
checks the Phase 1 receipt and exact plan digest and returns the selected
source, target, tool, clock, asset and support evidence. A plan using the
board LPF is unsupported. One focused source-only test passes, including
selected acceptance, a source-hash mutation rejection, and a board-LPF plan
rejection. Python syntax and diff checks pass.

NEORV32 VHDL is an inventory candidate, with no separately accepted
`fpga_metrics` source-stage and effective-job receipt. It remains unsupported
by this inspector. Actual Phase 3 execution, metric interpretation, frontend
fallback recording, VHDL conversion and hardware testing are subsequent
checks; this checkpoint does not close Phase 3A or Phase 3.
