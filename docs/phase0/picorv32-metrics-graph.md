# PicoRV32 FPGA metrics frontend graph

This is a bounded `fpga_metrics` source-graph and design-preservation probe for
P0B-01 and P0C-02. It uses the selected one-file PicoRV32 config and the
prepared source from core commit
`87c89acc18994c8cf9a2311e871818e87d304568`. The config is SHA-256
`5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1`;
the sole RTL input is `work/picorv32/src/picorv32.v`, SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The config specifies top `picorv32`, no include directories, no stage defines,
and no selected parameters. The archived executed metrics command also named
this one source and top, but its actual frontend used Synlig and a different
Yosys version. Historical toolchain equality is unavailable here.

The [Yosys script](artifacts/picorv32_metrics_yosys.ys) runs `read_verilog`,
`hierarchy -check -top picorv32`, `proc`, `check -assert`, `stat`, then writes
a JSON graph. The exact invocation, input/output hashes and graph summary are
in the [receipt](artifacts/picorv32_metrics_graph_receipt.json). The
[compressed raw log](artifacts/picorv32_metrics_yosys.log.gz),
[compressed JSON graph](artifacts/picorv32_metrics_yosys_netlist.json.gz),
[GNU Time record](artifacts/picorv32_metrics_yosys.time), and
[stderr](artifacts/picorv32_metrics_yosys.stderr) are retained.

Yosys `0.69+274` exited 0. `hierarchy -check` retained `picorv32` as the sole
active module; `check -assert` found zero problems. The graph has no black-box
module, 1,599 process-level cells, and the 32 × 32-bit `cpuregs` memory.
All 155 `$dff` cell clock inputs and the memory write clock connect to the
top-level input `clk` net. No required declaration or submodule was missing
under this selected parameter and define set.

This is frontend elaboration, not technology mapping or placement. The
archived metrics job reported 1,852 LUTs, 574 flip-flops and zero BRAM after
mapping; its counts cannot be compared directly with Yosys process-level
cells. The currently inspected host lacks Synlig, so this probe does not
establish equivalence to the archived frontend or a final metrics job. No
neutral `fpga_metrics` stage has been published, and P0B-01/P0C-02 remain
open for the full representative matrix and final-job comparison.

At launch, `/proc/meminfo` reported 11,457,064 KiB `MemAvailable`, below
the team's 12 GiB launch threshold, while `/tmp` had 4,462,852 KiB free.
The run should have been deferred; it completed in 0.10 seconds at 34,144
KiB peak RSS. This resource-gate deviation is retained in the receipt and
does not justify another launch under the threshold.
