# Selected FakeRAM MCP repair replay and cross-core errors

On 2026-12-19, the selected riscv_fpga ASIC job ran in two separate private
job directories under
`/home/gabcro/.cache/processorci-perf/asic-mcp-fakeram-replay-20261219/state`.
The first job was started through the selected ASIC CLI, which uses the same
service as the MCP facade; failure classification and reviewed replay were
invoked through the MCP tools.
The source effective-job digest stayed
`737aa782331e9fd1ea56a461e04df67f2d63a6d54aa040351022b4e292b5240f`
and the target digest stayed
`343e5ed3be91f0813be027d8412de9045a9078934552b040b4c30a0a8bd54cec`.
The only selected input change was the memory manifest and its LEF view. The
deliberate failing LEF is a valid library declaration with no FakeRAM master;
the replay restored the reviewed 46,974-byte FakeRAM LEF. The runner, source,
clock, target, Liberty, and other staged input pins were unchanged.

| Service step | Result | Pinned receipt |
| --- | --- | --- |
| CLI `asic-start` with missing master | Failed, exit 2, OpenROAD `ORD-2013` at `synth.log:616` | job `5b65741ac70792eeefbaf9425c49d1c4ddcc04ef17a26c0b683c0604b5a2bd80`; plan `dc4c36c6279e24af35d289ea32439a03bc72b18ff022b1d180c08dfa9af8f4cb`; receipt SHA-256 `ddc9f3d5ddd32599729624f521a025ce567a73e0634bf7743d61c2ea12c98962` |
| `repair_asic` | `missing_macro_binding`, owner Perf, change kind `memory`, gate `macro_binding_and_memdiag_replay`; fatal error attributed to receipt-pinned `synth.log` SHA-256 `10776c6d8d0ff0235791ca28489bcd9150aa779a7467eac08a68580493373b32` | failing memory digest `42c7160cdb37b2fe9974139ad05b6314319ed792fe5d04fd3e1bcd0d3b6e4189` |
| `replay_asic` with reviewed candidate catalog | Admitted for disposable replay and started a distinct job | review receipt SHA-256 `b53e49de526947dd85683b078056843c5ac2590d1e1b7c14b3a9434b4d1d085f`; admission SHA-256 `67e3c3ebf46e18940d86a07a3b1004d3820111bf9f5fa561e8dc8da95bec1888` |
| Candidate `result_asic` | Succeeded, exit 0, `qualified_stage_result`, final filelist qualified, eight FakeRAM instances; synthesis area only | job `f5dbb393885d82da30768e8961fe2edb53462d1f0e4d4d0039e4e5a9522c85bd`; plan `9f3be6beab1357a43fd758fc06a13e30859dd8de2036643f4d6b84861f6625a1`; receipt SHA-256 `d9e1744adb61dfbd9075816d61b4ac368ebf525dbd77e4550eddda2eb6d98ebf` |

The good memory manifest digest is
`4d6799998f48c511b1d8cd5ab93674831124f13da874d4f9890de0edc4823c95`.
The failing and candidate catalog SHA-256 values are respectively
`af92cb85d9c14cd5b90cafee41d11e40a2b1e4d18b0a4d3d0c62205819b807f8`
and `2513016cf20bad3732fbd8ee57a91553b916565fadb43bc45f4e530a4a8d0bbe`.
Changing only the candidate review SHA to zero was rejected by the MCP as
`changed_review_receipt` before a launch. The catalog builder itself admits
only the two reviewed memory manifests and otherwise exact selected inputs.

## Other real-core ASIC diagnostic classes

The following raw logs came from the earlier 30-core ASIC corpus. Their full
SHA-256 values are pinned in
[the immutable first-pass CSV](real-core-30-asic-first-pass.csv) and verified
against local logs before classification. These are classifier checks on
exploratory synthesis receipts, not newly selected MCP jobs or repair replays.

| Core | First classified failure | Owner |
| --- | --- | --- |
| e603_hbird | `memory_size_limit`: synthesized memory exceeded the 4,096-bit policy | Perf |
| RV12 | `frontend`: internal Slang frontend error | Perf |
| RV32IC-CPU | `filelist_encoding`: a whitespace path was split in the source list | Perf |
| Aquila | `frontend_profile`: unknown compiler macro | Perf |
| TinyRV | `resource`: bounded synthesis timeout | execution profile |
| PipyV | `frontend_profile`: unknown compiler macro | Perf |

The selected ordinary PicoRV32 MCP job separately passed without an external
macro, as recorded in the [two-config check](asic-mcp-repair-two-config-check.md).
This replay qualifies only one source-backed FakeRAM area job. It does not
establish place-and-route, timing, functional equivalence, a universal memory
repair, or MCP admission for the other six cores.
