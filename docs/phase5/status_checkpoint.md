# Phase 5 frozen-check status

The frozen denominator remains 12 checks. All **12/12** now have selected
evidence. The [mounted Vivado 2024.2 installation](vivado_install_probe.json)
completed a [selected neutral PicoRV32 run](vivado_selected_checkpoint.md)
and its raw reports passed a version-bound parser replay. Phase 5 is closed
for the selected jobs and explicitly labeled metric scopes. No cross-target
ranking is released.

| Check | Status | Evidence |
| --- | --- | --- |
| P5A-01 | Complete | [Versioned typed profile and service attachment](identity_capability_checkpoint.md) |
| P5A-02 | Complete | [Seven-target capability matrix](../../profiles/measurement_capabilities/v1.json), including the selected Vivado report scope and explicit Gowin unsupported decision |
| P5A-03 | Complete for selected measured designs | [Pinned Pico ASIC/FPGA and NEORV32 structural reviews](methodology_checkpoint.md) |
| P5B-01 | Complete | [Real ORFS/ECP5 corpus](parser_checkpoint.md), [selected Vivado 2024.2 raw corpus and parser](vivado_selected_checkpoint.md), plus the historical external Vivado 2021.2 partial example |
| P5B-02 | Complete | [Parser corpus and focused missing/stale/zero/partial controls](parser_checkpoint.md) |
| P5B-03 | Complete | [Separate target/Fmax and raw timing reconciliation](parser_checkpoint.md) |
| P5C-01 | Complete within labeled clock scopes | [Clock and path-coverage methodology](methodology_checkpoint.md); board and full-path timing unqualified |
| P5C-02 | Complete for selected reports | [Separate area categories and unavailable power/memory limits](methodology_checkpoint.md) |
| P5C-03 | Complete for pinned method identity | [Exact argv, selected mapping and attempt provenance](methodology_checkpoint.md); unset numeric defaults stay `tool_default_unrecorded` and cannot support broader method claims |
| P5D-01 | Complete | [Typed fail-closed comparator](../../core/measurement/comparison.py) and [focused controls](../../tests/test_measurement_comparison.py) |
| P5D-02 | Complete | [Two fresh selected, directly comparable Pico ECP5 results and mutation controls](comparison_checkpoint.md) |
| P5D-03 | Complete | [Independent raw ASIC/FPGA, archive, source/target and historical-drift review](comparison_checkpoint.md) |

The selected Vivado clock is inferred from the bare-core port name. Its
report explicitly leaves 34 input and 201 output ports without delay
constraints; the timing result covers internal clock paths only. Power is a
vectorless estimate, and the generic Phase 1 result route still returns
`partial` without backend observations. These limits remain on any future
comparison or consumer.
