# Selected Phase 3 timing coverage

The corrected [PicoRV32 placed receipt](pico-corrected-placed-checkpoint.md)
is the one qualified implementation measurement. Its saved nextpnr command
uses `--out-of-context`, `--lpf-allow-unconstrained`, and
`--timing-allow-fail`. The selected LPF contains only
`FREQUENCY PORT "clk" 25.0 MHz;`. The source clock name and LPF are pinned by
the inspection receipt; the 40 ns objective is an out-of-context assumption.
The PNR report binds exactly one named clock, `clk`, with requested 25 MHz and
achieved 101.55377197265625 MHz. It reports no WNS or power.

| Coverage item | Selected evidence and permitted claim |
| --- | --- |
| Internal clock | `clk` is source and constraint bound; its reported Fmax meets the selected 25 MHz out-of-context objective. |
| Generated clocks | No generated-clock constraint or separate generated-clock timing report was selected. Coverage is unavailable. |
| Input and output paths | The clock-only LPF has no pin locations or IO delays, and nextpnr permits unconstrained ports. Board IO timing is unavailable. |
| Asynchronous groups and crossings | The LPF names no groups or false-path exceptions. Cross-domain and asynchronous-path coverage is unavailable. |
| Board and bitstream | The job uses the standalone core top and `--no-bitstream`. No board pin or loadable hardware claim follows. |

The corrected [PicoRV32 partial receipt](pico-corrected-partial-checkpoint.md)
uses the same clock-only target. It reaches synthesis, then nextpnr rejects
the intentionally invalid option before producing a PNR report. Its last
qualified stage is `synth`, its attempted implementation stage is `place`,
and all implementation timing is unavailable. The selected
[NEORV32 VHDL receipt](neorv32_published_selected_run.md) also reaches
synthesis, then nextpnr aborts after routing with `std::invalid_argument:
stoi`. Its last qualified stage is `synth` and its attempted stage is
`route`; the printed estimate cannot substitute for a completed report.

The previous Pico placed and partial attempts used an unintended board LPF
because the CLI did not forward `--constraint`. They remain diagnostic and
are excluded from the selected timing claim. These coverage limits apply to
the selected Phase 3 jobs only.
