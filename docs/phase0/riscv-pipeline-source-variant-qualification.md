# riscv_pipeline source variant qualification

The [earlier duplicate-module receipt](artifacts/riscv_pipeline_same_name_receipt.json)
identified two `dmem` providers in the configured simulation list. RV-Bench
commit `8df114c` now selects coherent variants in
`config/cores/riscv_pipeline.json`:

| Selection | Source list | Memory providers |
| --- | --- | --- |
| Default `files` | Eight `vivado/` files | Patched `vivado/xgriscv_imem.v`; `vivado/xgriscv_mem.v` |
| `sim_files` | Seven `modelsim/` files | Both `imem` and `dmem` from `modelsim/xgriscv_mem.v` |

The patch splits out the Vivado instruction memory without changing its
ModelSim implementation. It also corrects the Vivado data memory's 128-word
index from byte-address bits `a[6:0]` to word-address bits `a[8:2]`. The
ModelSim data memory remains 1,024 words indexed by `a[11:2]`. Thus the two
variants still have different capacities, but address `4` selects word `1` in
both. The patch also fixes malformed replication syntax in each variant's
`xgriscv_muxs.v` so the full top can elaborate in Icarus. Both directory-local
`xgriscv_defines.v` files have identical SHA-256
`17cc0b09b97d1899193e7c4b78d01ef8517b7bd1c2a2d0f979c88bcc33720536`.

The [qualification receipt](artifacts/riscv_pipeline_variant_qualification.json)
pins upstream revision `f511e8751506fe2766a52e5ae14de06c62906fa5`,
flat-config SHA-256 `8397f513cf637c520e4d1d39f6d682e4c6749d70ab639ba437f50cb7dab6381b`,
patch SHA-256 `bd38102f53a1465930b82c0166e627020f39ee69fbce846f964cd779124f3798`,
and every selected source hash. A fresh clone accepted the patch with strict
whitespace checks. Each list had exactly one provider of each memory module.
`verilator --lint-only -Wno-fatal --top-module xgriscv_480` and full-top
`iverilog -g2012` elaboration returned zero for both lists. Each Verilator
run emitted 32 warnings, including implicit nets, width issues, incomplete
cases and a latch; each Icarus run emitted two width warnings. The receipt
records the categories and counts.
A focused `iverilog -g2012` and `vvp` memory probe passed for each list: a
write at byte address `4` updated `dmem.RAM[1]`, and `imem.RAM[1]` was read
at byte address `4`.

The Vivado and ModelSim RTL retain the compiler warnings above. These checks
qualify source closure and the focused memory semantics; they do not
establish complete CPU behavior, synthesis, timing, or an ASIC versus FPGA
source-delta release. The frozen Phase 0 checklist is unchanged.
