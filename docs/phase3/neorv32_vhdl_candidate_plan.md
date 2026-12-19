# NEORV32 VHDL metrics candidate and bounded execution plan

This is a candidate for P3B-02, not an accepted Phase 0 source-stage receipt or
a qualified FPGA result. Discover has no published NEORV32 `fpga_metrics`
neutral config. The previous inventory line was a flat-config candidate only.

The local [neutral candidate](artifacts/neorv32_fpga_metrics_unreviewed_candidate.json)
pins source revision `352535060d629fe2d268020e85b7959b83774581`,
top `neorv32_cpu`, the exact 20 ordered VHDL files from the checked RV-Bench
config, and default library `neorv32`. Its SHA-256 is
`9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c`.
The [source manifest](artifacts/neorv32_fpga_metrics_source_candidate_manifest.json),
SHA-256 `91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007`,
pins each file hash and size. A source-only Phase 1 inspection resolved all 20
files and 20 library entries with source-list digest
`2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3`.
The current flat config SHA is
`9077b2f91b1e5d154ed38bf36a9b173d4c19cc15c3b3a9529a7e9d720705efba`;
the older inventory config SHA is
`ad10a5c0ee6c4495931137c37816c0008f761fe711fd376cab870f9f68bafc87`.
The selected order, top and VHDL-08 library match across those flat revisions.

The local candidate target
[`neorv32_ecp5_45f_candidate.json`](../../profiles/fpga_metrics/neorv32_ecp5_45f_candidate.json)
uses the checked Colorlight i9 ECP5-45F/CABGA381/speed-6 part and a separate
clock-only LPF (`FREQUENCY PORT "clk_i" 25.0 MHz;`, SHA-256
`a2fb7587696727c0dd202a49afa0a5d039a521e4991bcd4b506f741cef6b3c29`).
The 40 ns timing objective is an out-of-context assumption, not verified core
timing intent. The target profile has SHA-256
`91205a96e90eeab6dc1e626f2d90d722cec01846c5d3040c2f853eaacb306ab6`.

`core.phase3_vhdl_catalog.inspect_neorv32_candidate` produces the Phase 1
effective-job plan and an exact nested plan without synthesis. The shared
runner stages [the VHDL job script](../../scripts/phase3_vhdl_metrics_job.py)
and manifest by SHA, then bounds one conversion to 90 seconds and the whole
process to 180 seconds / 2 GiB / one worker. The nested converter argv is
`<RV-Bench yosys> -m ghdl -l <scratch>/vhdl_conversion.log -p <script>`, where
the exact `-p` token is `ghdl --std=08 --work=neorv32` followed by the 20
absolute files in manifest order, `-e neorv32_cpu; flatten; write_verilog
<scratch>/vhdl_converted.v`. On successful conversion, the exact metrics argv
is `<python> <Perf main.py> --flow fpga --technology colorlight_i9 --top
neorv32_cpu --files <scratch>/vhdl_converted.v --fpga-frontend yosys
--no-bitstream --constraint <Perf>/profiles/fpga_metrics/neorv32_core_clock25.lpf
--reports --report-path reports --nextpnr-timeout 60`. The complete absolute
argv arrays are returned by `inspect_neorv32_candidate`, before a run.

The runner verifies source revision, all 20 source hashes, Yosys launcher
SHA-256 `7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6`,
GHDL plugin SHA-256 `27f9f681707a69c2383ff6f85368060fc00ed4ef0b59a2ed7c1876c55ef0123c`,
nextpnr launcher SHA-256
`ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836`,
the clock LPF, and the planned Perf `main.py` byte hash. It preserves the
conversion command, logs and netlist separately from the Perf frontend flow,
metrics CSV, synthesis netlist and place-and-route report. The Phase 1 runner
also retains stdout, stderr, status and resource bounds. One source-only
inspection and two focused pure tests passed; no GHDL conversion or FPGA
synthesis ran while the shared heavy slot was occupied.

The installed RV-Bench Yosys 0.69+274 loads its `ghdl` plugin, and standalone
GHDL 6.0.0 is present. This proves tool availability only. The first bounded
conversion must establish that the checked NEORV32 design elaborates into a
Verilog module named `neorv32_cpu`; a subsequent Perf run must establish
actual synthesis and any placement outcome. The current Perf CLI constraint
forwarding fix must be integrated before either result can qualify the
clock-only target. No historical selected NEORV32 final-job report was found,
so equality with a legacy run is unavailable until one is captured. The
candidate must be reviewed and published by Discover before being treated as
an accepted Phase 0 source-stage receipt. The frozen checklist is unchanged.
