# Phase 5 selected methodology and structural preservation

This checkpoint covers frozen P5A-03 and P5C-01 through P5C-03. It adds a
conservative method extractor and three source-bound preservation checks.
They annotate selected results; they do not change raw receipts or infer
behavioral equivalence from synthesis success.

## Selected structural reviews

| Design | Pinned evidence and result | Limit |
| --- | --- | --- |
| PicoRV32 ASIC bare core | The [source graph](../phase0/artifacts/picorv32_metrics_graph_receipt.json) and [Phase 2 inspection](../phase2/artifacts/picorv32_asic_inspection.json) agree on the exact one-source SHA. The [final netlist](../phase0/artifacts/picorv32_asic_highmem_final.v.gz), [run receipt](../phase0/artifacts/picorv32_asic_highmem_receipt.json) and [Yosys check](../phase0/artifacts/picorv32_asic_highmem_synth_check.txt) verify one `picorv32` top, a `clk` input, 1,597 flops with clock-tree leaf connections, all 1,024 `cpuregs` bit wires and zero reported structural problems. | Same selected source bytes; cell mapping does not prove functional equivalence or signoff. |
| PicoRV32 FPGA bare core | The same source graph and [selected synthesis JSON](../phase3/artifacts/pico_partial_diagnostic/synth.json.gz) verify one `picorv32` top, `clk` driving all 573 mapped FFs and 32 distributed RAM write clocks, and no unexpected active cell type. The original source graph records a 32×32 `cpuregs` memory and zero black boxes/check problems. | Structural mapping only. Partial fixture timing is unavailable; placed timing requires its separate completed implementation report. |
| NEORV32 FPGA bare core | The [accepted 20-source Discover receipt](artifacts/neorv32_selected_source_receipt.json) matches all ordered file hashes and VHDL library assignments in the [saved inspection](artifacts/neorv32_selected_inspection.json). The [compressed mapped synthesis JSON](artifacts/neorv32_selected_synth.json.gz) decompresses to the exact 4,469,953-byte report SHA `8186c4d8edbe4dc8c3d2cad7f339614d13d9ce680a3b1a86fce1bcb267d97ab9` in the [run checkpoint](../phase3/artifacts/neorv32_service_run_checkpoint.json). It retains one `neorv32_cpu` top, all 716 FF and 41 distributed RAM write clocks connected to `clk_i`, and no unexpected active cell type. | Synthesis-only 1,455 LUT, 716 FF and 41 distributed RAM mapping; nextpnr crashed without a place-route report, so timing stays unavailable. |

The exact source graph SHA is
`a4ea254cf974a6c94ffe0640a218652281c42fb90e6188124028818c02bd1e02`.
The copied NEORV32 inspection SHA is
`5f87b7bf5d10a992b53bb505748d9ebf6047f419cf230664bcbda85c0b5716b9`;
its source receipt SHA is
`8ee334d5afc9e4bc39664ab3a664262cbc6a2c82873b8c3bac4e9da05ba4769b`.
The deterministic compressed netlist SHA is
`01a3e8b56bc4ce3d6766c9caae921d29fd6c0ec94ab73df586216c898eedf29e`.
The copied artifacts are immutable source evidence, not a new synthesis run.

The Phase 2 `riscv_fpga` macro-area candidate is outside this selected
comparison corpus. It substitutes a fake RAM for synthesis and explicitly
leaves functional equivalence unqualified. Its cell area cannot be treated as
the same memory-fidelity class as these native RTL jobs.

## Constraint, area, power and method identity

`core.phase5_methodology.derive_methodology` binds normalized result digests to
the inspected plan and rejects changed assumptions or an unmatched selected
frontend. The selected ASIC `clk` has a source and SDC binding, but generated
clocks, I/O path coverage and asynchronous groups are not independently
verified. Its finish timing is a primary-clock measurement with a failed
10 ps objective, not timing signoff. The selected ECP5 `clk`/`clk_i` LPFs are
clock-only out-of-context constraints; port-name inference is recorded as an
assumption and never promoted to board timing. Synthesis-only utilization has
no achieved-frequency claim.

The ordinary ASIC result keeps 1,529.52948 library area units of standard
cells and 582.1065 sequential units separate. Macro, footprint and filler/tap
values are unavailable in that raw report. The raw finish report's 1.02 W
number remains **unavailable power** because no activity source is pinned;
the selected voltage 0.77 V and BC corner alone do not qualify it. FPGA power
is likewise unavailable. A genuine null stays null, never numeric zero.

The selected Pico FPGA flow records one `read_verilog_sv`/`abc9` attempt,
selected mapping, exact argv digest and pinned tool hashes/versions. Existing
targets specify no numeric optimization effort, hierarchy policy or seed.
The typed method records these choices as `tool_default_unrecorded` only when
the inspected argv and pinned tool bytes match; it does not invent numeric
values or multi-seed stability. ASIC inspection records the selected Slang
frontend and place density 0.1, while its mapping engine remains null unless
an exact selected flow supplies it. Any fallback attempt remains in the
method identity and cannot silently share a comparison cohort with `abc9`.

The profile's native-memory value requires source-bound ordered RTL plus
explicitly empty selected primitive/image assets, or ASIC source and target
assets with no macro model and no reported macro area. It states that no
memory *substitution* was selected. Structural checks above establish the
observed mapped memory organization; neither statement proves functional
equivalence. Unknown fidelity remains null.

## Focused verification

Five focused pure tests passed. They replay the pinned Pico ASIC/FPGA and
NEORV32 artifacts and reject changed mapped clocks, changed source identity,
changed selected mapping and changed ASIC assumptions. Python syntax and
`git diff --check` passed. No synthesis, placement, conversion or board run
was added for this checkpoint.
