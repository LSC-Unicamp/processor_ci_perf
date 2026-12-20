# Commands

Run from the Perf repository root. Tool-dependent commands need their selected
tools, source checkouts and target profiles; see the linked evidence before
replaying a pinned job.

| Task | Current command | Retained command |
| --- | --- | --- |
| Legacy synthesis | `python main.py --help` | unchanged |
| Selected neutral jobs | `python main.py job --help` or `python -m scripts.job_cli --help` | `python -m scripts.phase1_cli --help` |
| Optional MCP server | `python mcp_server.py --catalog CATALOG` | `python phase1_mcp.py --catalog CATALOG` |
| Release inventory | `python scripts/inventory.py --help` | `python scripts/phase0_inventory.py --help` |
| Selected ASIC catalog | `python -m scripts.asic_catalog --help` | `python -m scripts.phase2_asic_catalog --help` |
| Selected real-core ASIC repair catalogs | `python -m scripts.build_selected_corpus_catalog --help` | direct script form also works |
| VHDL metrics runner | `python -m scripts.vhdl_metrics_job --help` | `python -m scripts.phase3_vhdl_metrics_job --help` |

The other scripts already have role-based names, including
`probe_config_stage_baselines.py`, `discover_verilog_stage_deltas.py`,
`qualify_config_stage_candidate.py`, and `verify_final_compile_inputs.py`.
They keep their existing arguments and output formats.
The runnable `scripts/*.py` commands also accept direct `python scripts/name.py`
invocation from the repository root; module and direct forms use the same
implementation.
