# Vivado follow-up for five source and configuration failures

This follows the [30-core target pass](real-core-30-vivado-target-pass.md). It
replays only its five remaining source/configuration rows against the same
Digilent Nexys4 DDR `xc7a100tcsg324-1` target. The first-pass receipts remain
unchanged. The opt-in `--repair-checked-failures` mode in
[`run_real_core_vivado_corpus.py`](../../scripts/run_real_core_vivado_corpus.py)
pins the source and configuration evidence before each run. All runs are bare
core, out of context, without a bitstream or physical board. A successful
route is an implementation result, not a behavioral or timing qualification.

| Core | Original blocker | Checked follow-up | Result |
| --- | --- | --- | --- |
| Pequeno-Risco-5 | Empty mapped top | Stage the authored `software/memory/fpga_test.hex` and set `MEMORY_FILE=fpga_test.hex` | Routed; 20 LUTs, 18 FFs |
| NF5 | Empty mapped top | Define the source's `SIMULATION` interface branch | Routed; 3,881 LUTs, 2,084 FFs |
| Anfield | Output-variable connection error in Verilog mode | Compile the same 43 selected source files as SystemVerilog | Routed; 11,098 LUTs, 7,155 FFs |
| NOEL-V | Simulation transactors in the selected set | Exclude two unreferenced transactors, set source-backed `busw=32`, and include the two GRLIB implementations missing behind black-box components | Routed; 40,296 LUTs, 17,946 FFs |
| ReonV | Simulation transactors and simulation PLL in direct Vivado VHDL | Reuse the previously verified, source-pinned GHDL conversion with `clk2x=0` | Routed; 2,711 LUTs, 1,445 FFs |

The Pequeno image is byte-pinned by SHA-256
`83939b8be4d13142409849b5afb2d542e12d962bedfab090c29b289bd7e0ea45`.
The NF5 top is pinned by SHA-256
`80b13ea83904b5355e0818dd98cee84ec917f0bcae4c714132e8babde97480de`.
Its `SIMULATION` branch exposes external instruction and data ports **and
bypasses the internal Dcache**. The NF5 route therefore qualifies that
source-authored external-memory profile; it is not equivalent to the
original clock/reset-only top, which has no observable functional outputs.
Anfield's original selected source bytes were unchanged; provisional local
RTL edits from earlier diagnostic attempts were discarded.

For NOEL-V, the GRLIB configuration declares `CFG_AHBDW=32`, while the
selected `noelvcpu` generic defaults to 64. The two removed transactors have
no references in the remaining selected files. The additional
`memrwcol.vhd` and `mul_inferred.vhd` are checked by exact hashes and assigned
to the `techmap` library; they implement the components Vivado previously
left as black boxes. Each step has a distinct prior failed receipt in the
external run cache, so a later failure cannot be attributed to the original
transactor diagnostic.

For ReonV, the GHDL conversion receipt binds the same 109 original VHDL
source paths and hashes, source revision, `clk2x=0` generic, GHDL binary hash,
and converted Verilog SHA-256
`c08d9133740892b3177a6bdbebc3864b46d773fbcf6077f83b2fe0fc9e51dd21`.
The Vivado result qualifies this derived Verilog input. It does not claim
that Vivado directly accepts the original VHDL set.

The [follow-up CSV](real-core-30-vivado-source-repair-followup.csv) records
the five receipt locations and hashes. A compressed copy of the five JSON
receipts is [committed here](real-core-30-vivado-source-repair-receipts.json.gz).
The isolated raw logs and reports are under `~/.cache/processorci-perf/`; no
prior receipts were overwritten.
