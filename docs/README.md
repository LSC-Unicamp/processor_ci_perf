# Perf documentation

Start with [architecture](architecture.md), [commands](commands.md), and
[limitations](limitations.md). The [roadmap](../processorci_perf_roadmap.md)
contains the frozen check IDs and their scope.

The [30 real-core config audit](corpus/real-core-30-audit.md) selects a
diverse next evidence corpus without changing the frozen checks.

| Role | Current source | Design and evidence |
| --- | --- | --- |
| Discover config to synthesis source selection | `core/discovery/`, `scripts/probe_config_stage_baselines.py` and related CLI probes | [Discovery documents](discovery/config-to-stage-baseline.md), [candidate proof](discovery/config-stage-candidate-proof.md), [qualification](discovery/config-stage-qualification.md) |
| Selected neutral jobs and durable results | `core/jobs/`, `scripts/job_cli.py`, `mcp_server.py` | [Selected-job checkpoint](phase1/checkpoint.md), [ASIC service checkpoint](phase2d-asic-service-checkpoint.md) |
| ASIC synthesis, memory and repair | `core/backends/asic/`, `core/asic.py` | [ASIC inspect](phase2a-asic-inspect-checkpoint.md), [production stage gate](asic-production-stage-gate.md), [macro service](phase2d-selected-macro-service-checkpoint.md) |
| FPGA metrics and hardware | `core/backends/fpga/`, `core/fpga.py` | [FPGA metrics](phase3/closure-checkpoint.md), [hardware](phase4/closure_checkpoint.md) |
| Measurement comparison and parsing | `core/measurement/` | [Methodology](phase5/methodology_checkpoint.md), [Vivado checkpoint](phase5/vivado_selected_checkpoint.md) |

The `docs/phase*` directories and the other dated checkpoint documents are
historical evidence. Their raw artifacts, source hashes, recorded commands,
and outcomes remain at their original paths. A recorded command may use an old
script name; [compatibility launchers](commands.md) keep those commands usable.
