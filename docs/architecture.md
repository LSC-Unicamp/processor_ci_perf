# Source layout

`main.py` remains the legacy synthesis CLI and dispatches `main.py job` to the
selected-job CLI. `mcp_server.py` exposes the same selected service over the
optional FastMCP transport. It does not alter the selected catalog or accept
arbitrary synthesis commands.

| Directory | Responsibility |
| --- | --- |
| `core/discovery/` | Check Discover input, replay synthesis baselines, classify diagnostics, propose and prove source deltas, qualify stage inputs. |
| `core/jobs/` | Resolve and pin neutral inputs, form selected plans, launch durable jobs, normalize results, check source receipts. |
| `core/backends/asic/` | Inspect ASIC jobs and memory, select reviewed macro plans, classify and replay bounded repairs. |
| `core/backends/fpga/` | Inspect FPGA metrics and hardware jobs, choose target assets, classify and replay bounded repairs. |
| `core/measurement/` | Compare measurements, validate methodology and capability profiles, parse vendor reports. |
| `core/qualification/` | Retain exact e603 source and target qualification against pinned receipts. |
| `core/asic.py`, `core/fpga.py` | Legacy synthesis flow implementations, retained at stable paths because selected jobs and evidence pin them. |
| `scripts/` | Runnable inventory, discovery, catalog and selected-job commands. |
| `profiles/` | Versioned ASIC, FPGA and measurement target choices. |

The source move changes import paths only. Existing catalog schemas, frozen
check IDs, target profiles, raw receipts and report formats have not been
redefined. Phase-named script files are compatibility launchers for earlier
commands; new integrations should use the role-named scripts.

Python test modules use role names such as `test_job_runner.py` and
`test_fpga_metrics_inspect.py`. The [HDL fixture path map](../tests/fixtures/README.md)
records the renamed testbench files. Their bytes and HDL module names remain
pinned by selected hardware receipts.
