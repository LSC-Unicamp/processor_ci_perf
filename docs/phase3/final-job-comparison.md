# Phase 3 selected final-job comparison

| Selected job | Source order and options | Historical comparison | Outcome |
| --- | --- | --- | --- |
| PicoRV32 SV core, ECP5-45F metrics | Published Discover `picorv32.json`; one byte-pinned `picorv32.v`, top `picorv32`, no includes, defines or parameters. Current Perf `main.py` uses `--fpga-frontend yosys --no-bitstream --constraint` with the explicit 25 MHz out-of-context LPF. Saved flow has one successful `read_verilog_sv`/`abc9` attempt and no fallback. | The accepted [Phase 0 final job](../phase0/picorv32-current-metrics-final-job.md) used the same source hash, top, frontend and mapping, but its command selected the default board LPF and an earlier candidate/config path. The corrected placed job uses a different driver hash, explicit LPF and neutral runner environment. CSV and flow bytes, and PNR utilization/Fmax maps, match. Raw command, PNR path leaves, netlists and logs are different bytes. Exact final-job equality is unavailable; the target and path drift is reviewed. | The corrected [placed receipt](pico-corrected-placed-checkpoint.md) exits zero, reaches route, and returns measured out-of-context utilization and internal-clock Fmax. The [partial receipt](pico-corrected-partial-checkpoint.md) uses the same source and clock with one reviewed nextpnr rejection after successful synthesis; it returns partial utilization and no timing. Neither has a bitstream. |
| NEORV32 VHDL core, ECP5-45F candidate | The [source-stage review](neorv32-independent-source-stage-review.md) checks 20 ordered VHDL-2008 files in library `neorv32`, top `neorv32_cpu`, no stage delta, one GHDL-plugin conversion, then one `read_verilog_sv`/`abc9` mapping attempt on the converted Verilog. The nested metrics command names the explicit 25 MHz `clk_i` LPF and no bitstream. | Phase 0 retained only an inventory candidate, not a VHDL FPGA metrics final-job capture. Historical command, generated conversion bytes, report and outcome equality are **unavailable**, not assumed. The current run is a new, pinned candidate and requires Discover publication and an accepted effective-job receipt before it counts as a selected neutral VHDL route. | Conversion and synthesis pass. Nextpnr aborts after routing without a report, so only 1,455 LUT and 716 FF synthesis counts are valid. The 41 mapped distributed RAM cells are absent from the fallback CSV and remain unavailable as a reported metric. Printed Fmax is invalid without the completed report. |

The selected ECP5 route does not use Vivado. The current Vivado generator
iterates its configured `project_files` in order; the template emits each
`read_verilog` or `read_vhdl` command in that same order. The existing
[Phase 1 parity matrix](../phase1/legacy-parity-matrix.md) retains its
source-only ordering and synthesis-only fallback controls. There is no
selected neutral Vivado job or historical final capture to compare in Phase
3, so Vivado command/report equality is unavailable. The selected Pico run
also records each parser and mapping attempt in `colorlight_i9_flow.json`;
the absence of a fallback is explicit. A later Yosys `abc` fallback would be
a separate recorded attempt and cannot be silently compared as `abc9`.
