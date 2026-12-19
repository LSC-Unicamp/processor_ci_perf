# Config stage candidate triage

Run the [baseline command](config-to-stage-baseline.md) first, then classify
its saved result without launching another HDL tool:

```bash
python -m scripts.triage_config_stage_baselines BASELINE_RECEIPT CONFIG SOURCE_ROOT OUTPUT
```

The command checks the same config, source revision, selected input hashes and
source root; indexes a bounded set of tracked in-root HDL files; verifies the
complete compressed baseline logs; and records per-stage diagnostics and
candidate hints. `--max-files` and `--max-bytes` bound the scan. Exceeding a
bound fails closed. Source filenames absent from the selected simulation list
remain search candidates only. Duplicate providers remain ambiguous.

The [pinned PicoRV32 triage receipt](../phase0/artifacts/picorv32_config_stage_triage_receipt.json)
contains 41 tracked HDL candidates (248,405 bytes) around its one selected
simulation source. ASIC and FPGA metrics have no baseline errors, so both
remain unqualified `no_delta_candidate` outcomes. A focused real frontend
fixture also exercises a stage-only missing provider: the classifier links
the diagnostic to one tracked unselected module and returns only
`source_delta_candidate`. It does not add that file to a job.

This phase classifies the Yosys and Yosys Slang baseline path. The candidate
index supplies lexical Verilog/SystemVerilog and VHDL hints, not active
bindings. The next stage must validate one proposed source under exact target
defines, include order, parameters and libraries; check final compile inputs
and design preservation; and obtain independent review. GHDL, ORFS and
target-backend diagnostic ingestion, generated source provenance and external
target libraries remain open. No frozen checklist check or denominator changed.
