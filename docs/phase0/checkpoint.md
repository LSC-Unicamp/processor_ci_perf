# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
P0A-02 and P0A-03 are marked complete after independent review. The other
ten remain open. This checkpoint indexes evidence; it does not replace the
check wording or authorize publication of a synthesis stage.

| Check | State | Current evidence and next required step |
| --- | --- | --- |
| P0A-01 | Open | [Pico/Ibex source pins](selected-baseline-source-pins.md) and [Pico legacy baseline](compile-path-baseline.md) identify checkout revisions, preparation rules and archived executed commands. Provenance is incomplete, archived config bytes drift and ASIC final `rtl.f` is absent. Fresh complete final inputs remain required. |
| P0A-02 | Done | [202-config pinned inventory](release_inventory.md) has exact selected keys, all synthesis input fields, counts and unresolved-key groups. |
| P0A-03 | Done | [Seven-case matrix](release_inventory.md#pinned-representative-candidates) spans the three stages and distinct source/preparation risks. |
| P0B-01 | Open | [Ibex Verilator lint](ibex-active-define-source-graph-probe.md) resolved the 58 legacy inputs under one selected define/parameter set without missing declarations, but reported three combinational-loop warnings. The full ASIC/FPGA active graph, conditional include closure and extra neutral include-dir effect remain unproved. |
| P0B-02 | Open | [Candidate helper](source-delta-candidate-boundary.md) separates core, common, target and generated roles, but no selected real stage change is fully classified. |
| P0B-03 | Open | The helper validates exact proposed deltas; no active-graph and compile-reviewed ASIC, metrics or hardware patch exists. |
| P0C-01 | Open | [Unpublished candidate resolution](stage-candidate-contract-resolution.md) checks order, libraries and includes through the shared contracts, but no accepted stage proposal exists. Ibex has an unresolved six-versus-five include-dir difference. |
| P0C-02 | Open | [Pico core Yosys probe](compile-path-baseline.md#one-current-frontend-elaboration-probe) retained the top and memory; [Ibex lint](ibex-active-define-source-graph-probe.md) resolved one SV top with warnings. The [first Pico hardware elaboration](hardware-elaboration-negative.md) found 35 undriven Controller nets; the [Controller wiring rerun](hardware-elaboration-wiring-rerun.md) removed those failures, and the [PCPI-width rerun](hardware-elaboration-pcpi-rerun.md) resolves `fpga_top` with zero `check -assert` problems and zero warnings. Selected ASIC, metrics and full hardware design-preservation checks remain open. |
| P0C-03 | Open | Archived Pico jobs are provenance-incomplete and no selected neutral final job has been executed for equality comparison. |
| P0D-01 | Open | [Pre-promotion snapshot](source-snapshot-boundary.md) pins file bytes, source-list digest, order and assets, but explicitly records compilation and include closure as unverified. Full source-selection receipts are pending. |
| P0D-02 | Open | No reviewed synthesis-stage delta has been published into the single neutral config. |
| P0D-03 | Open | Focused source/order/asset drift controls pass for the preliminary snapshot. Repeat the gate on a complete selected receipt before a final job. |

No new Phase 0 check IDs or denominator changes were made. The selected
legacy commands remain available while stage source closure is unresolved.
