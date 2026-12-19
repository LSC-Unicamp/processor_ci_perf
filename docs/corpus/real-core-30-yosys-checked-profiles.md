# Yosys replay of five checked FPGA profiles

The [first 30-core Yosys pass](real-core-30-fpga-first-pass.md) and its
receipts remain unchanged. This follow-up replays only the five source and
configuration profiles from the [Vivado follow-up](real-core-30-vivado-source-repair-followup.md)
on the Colorlight i9 ECP5-45F metrics route. The common, byte-pinned choices
are in [checked_corpus_profiles.json](../../profiles/fpga_metrics/checked_corpus_profiles.json).
Both corpus runners verify those source pins and use the same source
projection, image staging, defines, and typed parameter values before launch.
For the four direct-source profiles, the projected ordered-source digest was
independently compared with the accepted Vivado receipt; ReonV uses its
separately pinned VHDL conversion receipt and `clk2x=0` generic.

Yosys now receives quoted Verilog string literals as one Tcl argument.
The primary read script and both Verilog fallback scripts apply the same
reviewed `chparam` arguments; the Slang script receives the equivalent `-G`
argument. A direct minimal Yosys/Slang probe accepted
`MEMORY_FILE="fpga_test.hex"`, and the Pequeno real-core run exercises that
path. Integer parameter commands remain supported.

| Core | Yosys result | Boundary |
| --- | --- | --- |
| Pequeno-Risco-5 | Placed | The pinned FPGA image and string top parameter retain a nonempty mapped core. |
| NF5 | Placed | The source-authored `SIMULATION` branch exposes external memory ports and bypasses the internal Dcache. |
| Anfield | Synthesis rejected | Yosys reports an inferred latch at `CrsRegFile.v:100` with the selected default latch policy. Vivado's SystemVerilog route does not waive this Yosys source-policy result. |
| NOEL-V | Timed out in mapping | The checked `busw=32` and techmap source projection converts through GHDL with `-fsynopsys --no-formal`; Yosys read and synthesis reached ABC9, which did not finish within 600 seconds. The converted netlist is identified after replacing source-root paths in GHDL location comments. |
| ReonV | Placed | Its checked `clk2x=0` conversion and source-backed clock profile remain accepted. |

An additional direct NOEL-V synthesis probe used the generated
`yosys_project_noabc9.tcl` script. That script specifies `synth_ecp5 -noabc9`,
but the installed Yosys still reached `ABC9_EXE` and extracted 362,712 AND
gates. The redundant probe was stopped after about eight minutes, before a
mapped JSON existed. It does not demonstrate a classic ABC alternative.
The historical fallback's `abc` label therefore cannot support a cross-engine
comparison. The later [mapping provenance correction and pinned Synlig
replay](real-core-30-synlig-followup.md) record the engine observed in each
new execution log; old receipts remain unchanged.

The exact rerun locations, outcomes, and receipt hashes are in the
[follow-up CSV](real-core-30-yosys-checked-profiles.csv). A compressed copy of
their JSON receipts is [committed here](real-core-30-yosys-checked-profiles-receipts.json.gz)
with SHA-256 `e0e5d0467628cd7f738191695ec92e9ab6db1a9fcf24f639e87632d112f842e2`.
Raw logs and generated projects remain in isolated directories under
`~/.cache/processorci-perf/corpus30-yosys-checked-20261219/`.

These are bare-core, out-of-context runs without a bitstream or physical
board. Except where a clock is bound by checked source evidence, timing is
exploratory. A route does not prove instruction execution or behavior.
