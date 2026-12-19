# Selected FPGA metrics service checkpoint

The selected PicoRV32 job uses the Phase 1 neutral job runner through
`FpgaMetricsService`. The CLI operations are `metrics-inspect`, `metrics-plan`,
`metrics-start`, `metrics-status`, `metrics-result`, `metrics-classify`,
`metrics-propose`, and `metrics-replay` under
`python main.py job --catalog <catalog>`. `metrics-repair` remains an alias for
the combined classification and proposal. The optional
MCP tools call those same CLI operations. `python main.py` and the RV-Bench
commands remain available.

The first local catalog was built from `build_picorv32_catalog` with the
published Discover PicoRV32 config and checked source. It is an operator-owned
selection input outside this repository. Initial source and target inspection
returned `supported` and plan digest
`2c54128c4c20d2d258aed2c4c796b089ae59ffaf1f25ae7153ca1b53567a9afb`.
The first bounded neutral run has job ID
`47efc2d9b7980515f5b39794c71205ba8df103831ca1b1ab0bc429bd9bfa796d`.
It exited zero. The pinned flow record selected `read_verilog_sv` with `abc9`
on the first attempt. The report parser returned 1,826 TRELLIS_COMB cells,
573 TRELLIS_FF cells, 0 DP16KD blocks, 32 TRELLIS_RAMW cells, and a 101.55377
MHz out-of-context Fmax for a 25 MHz `clk` objective. The raw nextpnr command,
however, used the built-in `constraints/colorlight_i9.lpf`: `main.py` parsed
`--constraint` but failed to forward it to `run_fpga_flow`. This first run is
**not qualified for the selected clock-only target**, even though its synthesis
and backend report bytes are useful diagnostics. WNS, power, bitstream, board
pin binding, and hardware execution remain unavailable.

The direct service, CLI, and MCP facade returned the same first plan digest
and normalized report before the forwarding defect was found. The saved
inspection is rechecked before result admission;
raw report, PNR, flow, synthesis log, and original command references are
checked against their execution hashes. Inspection now pins the driver script
and verifies its constraint forwarding, while result admission checks the
actual nextpnr command and LPF. The initial receipt will fail current
admission; a fresh placed run is required. A replay requires a separate catalog
selection, one reviewed source or target change, its pinned review receipt,
and a new disposable job ID. No repair replay was launched.

After the forwarding correction, a fresh placed job has ID
`dc2a7824593414d3fffefef3516f1ba3b7562a12a76fc7fca3ad1704759fa8cf`
and plan digest
`7fccba9ec88c2c1f8f54dede5ac01fc83cc0939cba06551f4b71d4fa142ab610`.
The actual nextpnr argv names the clock-only LPF. The Phase 3 service returns
`qualified_stage_result` and `measured_ooc` with the same 1,826 LUT, 573 FF,
and 101.55377 MHz internal-clock result; the [independent review](pico-corrected-placed-checkpoint.md)
checks its raw hashes. The earlier job remains rejected by current inspection.

A separately catalogued, deliberately rejected nextpnr invocation has job ID
`4cab99b2bd11283163c1278a19d4c2bae16025f454581182f0273cecf20508f5`.
It used the same corrected clock-only LPF and selected one successful Yosys
`read_verilog_sv`/`abc9` synthesis before nextpnr rejected the recorded flag.
The typed result is `partial_synthesis`: 1,240 LUT and 573 FF cells, no PNR
report, no Fmax, WNS, power or bitstream. Its absence of implementation timing
is a truthful result of the actual failed nextpnr command. The derived
`metrics_result.json` records the last qualified `synth` stage, attempted
`place` stage, and the first raw `unrecognised option` line with its stdout
hash. The placed result records `route` as its last qualified stage.

For both corrected jobs, the direct service and MCP facade returned identical
plan objects, terminal execution receipts and typed `metrics-result` objects.
The CLI uses the same service and runner; the original `main.py` flow remains
available. The reviewed difference from Phase 0 is the explicit clock-only
constraint and new pinned driver bytes. The placed job and partial job use
separate immutable job IDs and scratch roots. The hardware artifact selector
rejects every `fpga_metrics` result before considering artifact names; the
metrics path exports no bitstream. An independent partial review,
the selected VHDL admission, and remaining Phase 3 closure were pending at
this checkpoint. The subsequent [VHDL service run](neorv32_service_run.md)
records the selected published NEORV32 synthesis-only result and its backend
diagnostic separately.
