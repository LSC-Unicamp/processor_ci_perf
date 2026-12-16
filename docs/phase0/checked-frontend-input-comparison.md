# Checked ASIC and FPGA frontend inputs

The checked-job discovery command now runs the graph-selected file list
through each effective job's named frontend. Slang `--Minclude` records the
headers actually opened during compilation. Yosys `read_verilog -ppdump`
emits `file_push` records. The receipt pins selected source and consumed
header bytes, the executed argv, tool version and hash, and output hashes.
The verifier rejects later byte changes. The fixed-top ASIC/FPGA comparison
reports common and stage-only inputs. The older candidate-only command is
unchanged.

```text
python -m scripts.discover_verilog_stage_deltas INPUTS SOURCE_ROOT OUTPUT --checked-jobs
```

`INPUTS` contains the checked effective jobs and source snapshots. Optional
`--yosys` and `--slang` paths select the installed frontends. Each stage
must name one of those frontends. Unsafe, missing, external or symlinked
inputs, malformed include records, compilation failures, changed bytes, or
different top modules fail closed. Source snapshots remain separate from
the include receipts.

## Pinned RISCuinho replay

A fresh preparation applied the previously reviewed RISCuinho patch and
program image in a temporary tree, then recaptured the two saved effective
jobs against those exact bytes. Both frontend runs completed. They used the
same `RISCuin` top and `src` include directory. ASIC used Slang without an
extra define; FPGA metrics used Yosys with `SIMULATION`.

| Input | ASIC | FPGA metrics |
| --- | --- | --- |
| Selected Verilog sources | 8 | 6 |
| Common sources | 6 | 6 |
| Stage-only sources | `src/DataBusControl.v`, `src/ProgramMemory.v` | none |
| Consumed headers | 4 | 4 |
| Stage-only headers | none | none |

Both frontends opened the same four header bytes:

| Header | SHA-256 |
| --- | --- |
| `src/BranchControlUnit_OpCodes.vh` | `831bc3e82d8f707655eab3becd81a9b6e75292039f73be6932e64d284c21207c` |
| `src/IntegerBasicALU_OpCodes.vh` | `338a410f4974eac7f350fd860e6ad73fc8157c4eef8c27d3be8eadb865b049f1` |
| `src/MemoryMap.vh` | `79f9bfaa27c787ca09ffa5554d33651b6195c2605ee8f326f6abb708f4e62e99` |
| `src/config.vh` | `2c1c02fb48b813212ca2165297cd0c5439611cc9776b4b069547539d91c22951` |

This is an executable comparison of checked frontend inputs. The later
[final-input verification](riscuinho-final-compile-input-comparison.md)
checks the retained ASIC ORFS config, filelist, mapped outputs, source-backed
Slang command construction and replay against the FPGA generated script and
execution log. It also records which part of the historical ORFS argv was
not printed by that run.
The eight ASIC sources match the ordered files in the saved
[`ASIC synthesis receipt`](artifacts/riscuinho_discovered_asic_synth_receipt.json),
and the six FPGA sources match the saved
[`FPGA metrics argv`](artifacts/riscuinho_discovered_metrics_argv.json).
The saved ASIC synthesis receipt has no complete
Slang argv or consumed-header manifest, so exact final ORFS equality remains
unavailable. The FPGA metrics argv records its selected files, define and
include directory; a separate FPGA hardware job needs its own receipt. The
fixed-top restriction and frozen Phase 0 checks are unchanged.
