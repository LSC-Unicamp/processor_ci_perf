# PicoRV32 FPGA hardware MCP repair probe

This probe exercised the FPGA hardware MCP inspect, plan, build, status,
result, classify, propose and replay path on the selected PicoRV32 Colorlight
i9 integration. The checked core, Wrapper, Controller, communication sources,
LPF, tools and split-reset evidence are the same as the previously qualified
build. The raw disposable state is
`/home/gabcro/.cache/processorci-perf/fpga-mcp-hardware-20261219/`.

The test fixture `tests/fixtures/fpga_hardware_invalid_nextpnr_target.json`
sets one target execution option,
`--processorci-hardware-repair-probe-invalid`. Inspection accepts only that
explicitly labelled probe and binds its profile value to the final argv;
the normal selected target keeps its exact baseline profile and argv.
The failing MCP build ID is
`c2f1965834dc2e0d842fdc53d465d04b8b053506771f268ed781d4deaa1568da`
with plan digest `b3a52e1ee75974223ee1eddeb5f704b74db07272ee2fabf77a8396c70e90d97b`.
Yosys synthesis completed, then nextpnr rejected the option before placement.
The build exited 1, had no loadable artifact, and its typed stages show only
synthesis complete. The execution receipt SHA-256 is
`ea6dfd50ba471e77293096c696814d02663c0483d6d9e5e73b5c4505264022ee`.

The first classification exposed a parser gap: nextpnr's raw
`unrecognised option` line lacks the generic error words previously searched
by the hardware classifier. After the narrow diagnostic correction, MCP
classified that same hashed stdout line as `backend_option_rejected` at
place, with owner `target_owner` and a candidate-only target proposal. The
saved failure boundary receipt SHA-256 is
`278a61b0d3aefc4a7fa07f274eb052fe4f50971fea0f4aa86e85e5f9f309bfc1`;
the classification receipt SHA-256 is
`f31ecefcbc7785434a8ec031d1bd0aad0635320d03aa417dac6e8481cb5888b1`.

The reviewed candidate removes only that target option. The source-axis
digest is equal in both plans:
`8a538590a7b21fe35fc824bb51b097c78781172e09c4d8bffd24fc188fa698b4`.
The target-axis digest changes from
`908778ea1c9c7b5058a80b536c14c9d18736a5a10720c9e85efa1320823b4dc0`
to `41d4c050e7e9827686bd6f823a1899fa1587ca6bcacd53f5674cc9262a9ac924`.
The axis calculation checks source bytes and provenance separately from
target execution defaults, which also affect the neutral effective-job
digest. The review receipt SHA-256 is
`615aa10575b0f85bfcdc24319d305e2ec35fba84ac1671007eb68a696ced0be1`.
MCP admitted the candidate from a separate catalog into unused scratch; its
admission receipt SHA-256 is
`59fade4fbf376a382491ce8fe6922202c003f6f0401acf393c5b44d0ed6bddfd`.

The replay build ID is
`9e51fb4454b81453f7f7eb7b8b8c88318bd085d2d52fdf881398d5022e3ad8cb`.
It completed synthesis, place, route and pack in 30.17 seconds and returned
`qualified_build`. The 286,809-byte bitstream has SHA-256
`4a3a6a69adb9b8a2232967eb361d8edb9ffec5478276a5d2a33eabf2e6a5ccb0`,
equal to the previously selected hardware build. Its execution and artifact
receipt SHA-256 values are
`513f792829440286894d3137288bf03eed6e13c227b10f59fdeb415ba68fcf77`
and `739d3cd5e5441d6df78d630bf87275778d60f8eb62df78ce917148e4b88b4fda`.
MCP classification of the replay returns `no_failure`.

The board was not present or programmed; no Controller serial workload was
run. This qualifies the build repair loop and bitstream receipt only. The
frozen roadmap, selected core and Wrapper sources were unchanged.
