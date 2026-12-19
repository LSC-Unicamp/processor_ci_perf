# Phase 5 frozen-check status

The frozen denominator remains 12 checks. Eleven have selected evidence; **P5B-01 remains open** because the only genuine Vivado raw report available here is an external EQY example, not a selected neutral Perf Vivado route. [Vivado 2024.2 is registered](vivado_install_probe.json) on an unmounted volume, so its binary cannot currently be run. Phase 5 is not closed, and no cross-target ranking is released.

| Check | Status | Evidence |
| --- | --- | --- |
| P5A-01 | Complete | [Versioned typed profile and service attachment](identity_capability_checkpoint.md) |
| P5A-02 | Complete | [Seven-target capability matrix](../../profiles/measurement_capabilities/v1.json) and explicit Gowin/Vivado unsupported decisions |
| P5A-03 | Complete for selected measured designs | [Pinned Pico ASIC/FPGA and NEORV32 structural reviews](methodology_checkpoint.md) |
| P5B-01 | **Open** | [Real ORFS/ECP5 and partial Vivado report corpus](parser_checkpoint.md); the Vivado example is outside a selected neutral Perf job |
| P5B-02 | Complete | [Parser corpus and focused missing/stale/zero/partial controls](parser_checkpoint.md) |
| P5B-03 | Complete | [Separate target/Fmax and raw timing reconciliation](parser_checkpoint.md) |
| P5C-01 | Complete within labeled clock scopes | [Clock and path-coverage methodology](methodology_checkpoint.md); board and full-path timing unqualified |
| P5C-02 | Complete for selected reports | [Separate area categories and unavailable power/memory limits](methodology_checkpoint.md) |
| P5C-03 | Complete for pinned method identity | [Exact argv, selected mapping and attempt provenance](methodology_checkpoint.md); unset numeric defaults stay `tool_default_unrecorded` and cannot support broader method claims |
| P5D-01 | Complete | [Typed fail-closed comparator](../../core/phase5_comparison.py) and [focused controls](../../tests/test_phase5_comparison.py) |
| P5D-02 | Complete | [Two fresh selected, directly comparable Pico ECP5 results and mutation controls](comparison_checkpoint.md) |
| P5D-03 | Complete | [Independent raw ASIC/FPGA, archive, source/target and historical-drift review](comparison_checkpoint.md) |

The immediate need is access to the registered Vivado binary or another verified installation. Once mounted, a selected neutral job with implementation reports can be attempted for P5B-01 as frozen. An explicit scope amendment remains an alternative if that installation is unavailable; the external example alone cannot claim placed Vivado timing.
