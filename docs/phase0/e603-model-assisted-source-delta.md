# e603 ASIC parser boundary and fixed-top source delta

The original eight-file ASIC candidate list includes
`syn/techlib/library/std_lvt/verilog/std_lvt.v`. Its user-defined `mux`
primitive is valid for the pinned Slang frontend but Yosys `read_verilog`
rejects it at line 36. The original source is unchanged. A [discovery-only
model](artifacts/e603_std_lvt_discovery_model.v) provides the exact ports of
the two reachable library cells as blackboxes, allowing Yosys to select the
active module providers. It does not model cell behavior or qualify ASIC
synthesis.

The [replay command](../../scripts/replay_e603_source_delta.py) verifies the
original eight source hashes, the consumed header hash, and the model hash
before building an isolated graph tree. It verifies that the graph reaches
both modeled cells, then runs Slang on the **unchanged original** eight-file
ASIC list and Yosys on the original FPGA metrics list. Both frontend receipts
must consume the same pinned `design/core/global.v` bytes. To replay the
prepared checkout:

```text
python -m scripts.replay_e603_source_delta /tmp/perf-e603-stage /tmp/e603-replay.json
```

The [pinned inputs](artifacts/e603_pinned_discovery_inputs.json) identify
upstream revision `b246aaa5343b195c0e73ab0776871a3a60b29e0d`, the
RV-Bench config hash, preparation patch, candidate bytes, stage defines,
FPGA-eligible pool and model. The
[result](artifacts/e603_model_assisted_delta_result.json) records this run:

| Fixed top `e603_core_rams` | ASIC | FPGA metrics |
| --- | --- | --- |
| Reachable sources | 8 | 6 |
| Stage-only sources | `design/tech/e603_gnrl_tech_ram.v`, original `std_lvt.v` | none |
| Checked frontend | Slang passed on original sources | Yosys passed on original sources |
| Consumed header | `design/core/global.v` | Same bytes |

This establishes a **model-assisted candidate source delta** at one fixed
top. The blackbox graph cannot prove technology-cell behavior, and the Slang
compile is not a physical ASIC synthesis job. Any published neutral source
list still needs review against the final ASIC job and its actual technology
library. The prior raw-Yosys parse failure remains a valid boundary record.
The frozen Phase 0 checklist is unchanged.

The later [pinned ORFS/asap7 job](e603-final-asic-job-source-review.md)
confirms the original eight-file ASIC compile-input list and consumed header,
then stops at the flow's default memory-size limit before mapping.
