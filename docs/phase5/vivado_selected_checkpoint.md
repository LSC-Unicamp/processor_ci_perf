# Selected Vivado 2024.2 raw-report qualification

The registered Vivado ML Standard 2024.2 installation became accessible after
mounting `/dev/nvme0n1p2` at
`/run/media/gabcro/cum_starved_beast`. The [installation probe](vivado_install_probe.json)
records the exact binary and SHA-256 values for its launcher, setup script
and loader. `vivado -version` reported SW Build 5239630, and the selected run
obtained the Synthesis/`xc7a100t` feature license.

The [fixed neutral selection](vivado_selected_catalog.json) uses Discover's
published PicoRV32 config, revision
`87c89acc18994c8cf9a2311e871818e87d304568`, and the one
`picorv32.v` source (SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`).
The [target profile](../../profiles/fpga_metrics/picorv32_vivado_nexys4_ooc.json)
selects `digilent_nexys4_ddr`/`xc7a100tcsg324-1`, the bare `picorv32`
top, and a 10 ns core-clock objective. The legacy Vivado metrics template
creates this clock by matching its name; it does not read the board XDC for
this out-of-context run. The shared configuration contract now admits the
`vivado` frontend name (contract commit `385b71e`) so the selected neutral plan can resolve without
mislabeling it as Yosys.

One neutral `fpga_metrics` job
`35c5421573d1c17f894971601a3cd1de431765583f21f1ff265ad5f59ec401e8`
ran for 42.8 s and exited zero. The [immutable raw corpus](vivado_selected_manifest.json)
pins the plan, execution receipt, generated Tcl, stdout, synthesis and routed
utilization, timing, power, route status, stage marker and legacy CSV by raw
and stored SHA-256. The stage marker is `placed_routed`; the route report
shows 1,268 fully routed nets and zero routing errors.

The version-bound `vivado_selected_2024` parser checks those source fields,
raw hashes, report version, design, device, stage, resource ratios and legacy
CSV agreement. It yields 938 synthesis LUTs, 918 routed LUTs, 575 registers,
and explicitly reported zero block RAM and DSP. The routed timing report has
one 10 ns `clk`, 2.906 ns WNS, 0 TNS and 1,587 endpoints. The derived
internal-clock Fmax is 140.964 MHz, agreeing with the rounded 140.96 MHz
legacy CSV. The timing report also names 34 inputs and 201 outputs without
delay constraints. Therefore this is **internal-clock-only out-of-context
timing**, not board interface timing. The power report gives a 0.011 W
dynamic and 0.084 W device-static **vectorless estimate** at typical process
with no simulation activity file. It is not activity-qualified power.

The generic Phase 1 service still returns a partial result because it does
not attach backend observations. The separate selected parser qualifies this
raw corpus; it does not make unlisted Vivado jobs, other report versions,
bitstream generation or physical board behavior supported. The focused replay
checks real values and rejects changed hashes, stage, version and clock
objective. Phase 5 comparisons remain gated by exact identity and
methodology, so this result cannot be ranked against ECP5 or ASIC metrics.
