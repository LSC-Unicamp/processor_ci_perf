# PicoRV32 current FPGA metrics final job

This bounded run projects the [unpublished no-delta PicoRV32 neutral candidate](artifacts/picorv32_unpublished_neutral_candidate.json)
through its resolved `fpga_metrics` effective job: one ordered
`picorv32.v` source, top `picorv32`, no added stage file, include directory,
define or parameter. The [local Colorlight i9 metrics target candidate](artifacts/picorv32_colorlight_i9_metrics_target_candidate.json)
selects the Yosys backend, an explicit 60-second nextpnr limit, and
out-of-context placement without a bitstream. The candidate and target are
not published production contracts; this is an explicit projection into the
existing Perf CLI.

The [final-job receipt](artifacts/picorv32_metrics_final_receipt.json) pins
the effective source-list digest, source/config/target/constraint and tool
hashes, working directory, environment, exact outer and Perf argv, generated
script and output hashes. The prepared source matches PicoRV32 commit
`87c89acc18994c8cf9a2311e871818e87d304568`, SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
Its byte hash and the constraint hash were checked after the run. At launch,
`MemAvailable` was 12,664,296 KiB and `/tmp` free was 4,452,288 KiB, both
above the team's 12 GiB and 4 GiB thresholds.

The one fresh Perf CLI job exited **0** in 4.80 seconds at 245,496 KiB peak
RSS. Its [generated Yosys script](artifacts/picorv32_metrics_final_yosys.tcl)
read the selected source with `read_verilog -sv` and mapped the `picorv32`
top through `synth_ecp5 -abc9`. The [flow record](artifacts/picorv32_metrics_final_flow.json)
shows one successful frontend attempt and no fallback. Nextpnr completed
out-of-context placement and routing; the [place-and-route report](artifacts/picorv32_metrics_final_pnr_report.json)
records a 25 MHz `clk` constraint and 101.55 MHz achieved Fmax. The
[CSV report](artifacts/picorv32_metrics_final_report.csv.gz) records 1,826
TRELLIS_COMB, 573 TRELLIS_FF, 32 TRELLIS_RAMW and zero DP16KD. The mapped
netlist retains `picorv32` as top and contains only expected ECP5 primitive
cell types under that top. The [compressed synthesis netlist](artifacts/picorv32_metrics_final_synth.json.gz),
[post-placement netlist](artifacts/picorv32_metrics_final_pnr.json.gz),
[tool stdout](artifacts/picorv32_metrics_final_stdout.log.gz),
[stderr](artifacts/picorv32_metrics_final_stderr.log.gz),
[synthesis log](artifacts/picorv32_metrics_final_synthesis.log.gz), and
[GNU Time record](artifacts/picorv32_metrics_final.time) preserve the run.

The archived executed metrics job used Synlig/Surelog, a different Yosys and
nextpnr build, and older config bytes. Its one-file source and core top agree,
but its reported 1,852 LUTs, 574 flip-flops, zero BRAM and 109.45 MHz Fmax
are not exact final-job equality with this run. The current utilization is
within roughly 1.4% for LUTs and 0.2% for flip-flops; this supports a
plausibility check only. Nextpnr warns that many core ports are unconstrained
by the board LPF, as expected for the out-of-context core metrics variant;
this result is not a board bitstream or hardware integration claim.

This supplies one current executable `fpga_metrics` final job and mapped
design-preservation evidence. Historical equality remains unavailable, the
neutral and target candidates are unpublished, and ASIC and hardware stage
criteria still require their own review. Phase 0 remains open; no frozen check
was changed.
