# Selected PicoRV32 legacy and neutral final-job comparison

The [archived three-job excerpt](artifacts/picorv32_legacy_excerpt.json)
comes from `results.zip` SHA-256
`665f635d3e0b72bee985cfb7159a842bb02c61e65f1866b5f1915e990c8695a3`.
The [selected-stage receipt](artifacts/picorv32_selected_stage_selection_receipt.json)
(SHA-256 `6b5f7502292bb2b8f44a46ff96d7573f44a8119f4a550124de2c56930d4e6811`)
combines the published neutral source digest, ordered source provenance,
target/derived asset hashes, actual frontend argv, outcomes and comparison
disposition for each of the three stages. All current jobs selected the
same pinned core source, but the archived receipts do not establish complete
final-input byte equality.

| Stage | Source and input comparison | Frontend, target, command and outcome |
| --- | --- | --- |
| ASIC/asap7 | Both receipts pin PicoRV32 revision `87c89acc` and core source SHA-256 `08360509…`. The archived `rtl.f` is missing, so final membership/order, include/define/parameter expansion and target bytes cannot be compared exactly. The current filelist contains only that source. | Both executed Perf ASIC/asap7 and reported success. The current image pins ORFS/asap7 and completed route and final report; historical ORFS/PDK bytes are missing. Paths, container limits and host environment differ. Exact historical equality is **unavailable**. Current timing fails its selected target. |
| FPGA metrics/Colorlight i9 | The archived command and current resolved job select the same single core path and source SHA. The current command uses no include directory, define, parameter or library; the archived receipt lacks complete external input pins. | The archived command used Synlig/Surelog and older Yosys/nextpnr. The current job explicitly uses Yosys `read_verilog_sv`, ABC9, `--fpga-frontend yosys`, and a 60-second nextpnr limit. Both passed, with distinct reported utilization and Fmax. This is reviewed **intended frontend/tool drift**, not byte equality. |
| FPGA hardware/Colorlight i9 | The archived command and current job list 16 inputs in the same core, Wrapper, Controller, and shared-adapter roles; only the core byte pin is established in both. The current 15 external inputs, constraint and generated header have hashes in its receipt. Historical hashes for those inputs are unavailable. | Both reported a bitstream. The current v2 job uses corrected Wrapper/Controller sources and explicit Yosys frontend; its reset path is structurally connected, while board reset behavior is untested. The historical command included `--include-dirs .`; the current selected argv omits it. This is reviewed **integration/command drift**; exact historical equality is **unavailable**. |

The table distinguishes the one exact core-source pin from command and
target differences. The historical archive does not support a claim that
legacy and neutral final jobs used identical complete inputs or had equal
outcomes beyond their reported process success. The current final jobs and
their limitations are preserved separately.
