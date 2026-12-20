# Selected real-core ASIC MCP repairs

The ASIC CLI and MCP facade now admit two additional finite synthesis jobs. Each selection pins a neutral config, prepared source revision and bytes, target profile, selected runner, ordered RTL, and the ORFS image. A client selects a catalogued target ID; it cannot supply synthesis argv. The jobs use separate state directories, one ORFS worker, and a resource preflight.

| Core | Selected failure | Reviewed single-axis candidate | Current result |
| --- | --- | --- | --- |
| RISCuinho | `ProgramMemory.v` cannot open `../memory/prog_32.hex` | Target asset adds the pinned 743-byte program image at `/memory/prog_32.hex` | Failed job classified `readmem_image`; MCP replay admitted and synthesis passed with zero structural problems and 129,130 mapped cells |
| e603_hbird | `SYNTH_MEMORY_MAX_BITS=4096` rejects a synthesized memory | Memory profile alone raises the cap to 1,048,576 bits | Failed job classified `memory_size_limit`; MCP replay admitted and synthesis passed with zero structural problems and 3,632,868 mapped hierarchy cells |

The RISCuinho job uses a private checkout at upstream `02ec99a` with its reviewed three-file patch. The selected config records that patch as an exact diff and file hash set; its eight selected RTL hashes independently match the earlier successful exploratory job. e603 uses the published Discover config and its reviewed one-file patch in a separate private checkout at `b246aaa`. The old exploratory corpus logs remain separate from these selected MCP jobs.

Create an operator catalog with `python -m scripts.build_selected_corpus_catalog <variant> --state-root <absolute-state-directory> --output <catalog.json>`. The variants are `riscuinho_missing_image`, `riscuinho_with_image`, `e603_hbird_low_limit`, and `e603_hbird_reviewed_limit`. The shared `scripts.job_cli` operations `asic-inspect`, `asic-start`, `asic-repair`, `asic-replay`, and `asic-result` consume that catalog; `mcp_server.py` exposes the same operations. Replay requires a separate candidate catalog, a pinned `perf-asic-reviewed-change` receipt, and exactly one matching digest axis.

The local state root is `/home/gabcro/.cache/processorci-perf/mcp-selected-corpus-state`. Its RISCuinho failure and replay IDs are `44e2e424c9fd9be4f605e6fe328c82dcba47aa97b5f3c91171bfadcadf2ccd53` and `886735ada8382fd8a4677750e01b222ec785cfbe1ea1fbd23803ebb3e4173751`. The e603 failure and replay IDs are `6a23b43c58f294fa358a3952e6b783596f381931481144828c30183bea391eda` and `4262a0c6751e296aa5b0a2c5a462a1feef4abc7f7d48177b6a6a51e29846932c`. Each job directory retains its plan, inspection, execution receipt, raw `synth.log`, GNU Time record, and output hashes; replay jobs also retain admission receipts.

The successful RISCuinho synthesis took 1:05.38 with 1,151,504 KiB maximum process RSS. The e603 synthesis took 22:57.62 with 9,191,968 KiB maximum process RSS. Both used one ORFS Make worker. The reported cell counts include mapped hierarchy; they are not physical area or functional checks.

After completion, the shared CLI and in-process FastMCP facade independently returned `readmem_image` and `memory_size_limit` from the pinned failures, and `qualified_stage_result` with the respective mapped-cell counts from both replays. The focused selected-catalog and repair suites passed 26 tests; syntax and staged diff checks were clean.

These outcomes establish selected synthesis and repair attribution only. They do not qualify physical placement, timing, power, core correctness, or general repair of arbitrary RTL. The local private source worktrees and ORFS image must be available for replay; missing or changed inputs fail closed.
