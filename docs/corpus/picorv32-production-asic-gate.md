# PicoRV32 production ASIC gate run

On 2026-12-19, the selected PicoRV32 ASAP7 ORFS job ran through Perf commit
`eb8004aa7c56abf04661dfb863760f3249a647ed`. The catalog reused the
checked PicoRV32 source, target profile, manifest, and Phase 0 evidence, but
mounted this committed Perf checkout at `/perf` and used a fresh state root.
The selected inspection returned `supported`. The exact command and output
declarations are in [the plan](picorv32-production-asic-gate/plan.json).

| Result | Evidence |
| --- | --- |
| Job ID | `17807601d2b905c4d287e407b6556a7735741b199917f437a2c9601d893969d5` |
| Plan digest | `4ce1c5933e49092c49901e6833f5c309a7d3297f58d98ff677e7336248c874e0` |
| Execution | `succeeded`, exit 0, 1,445.781 seconds; [execution receipt](picorv32-production-asic-gate/execution.json) |
| Live gate | `live`: 8,118 optimized cells, 27 top ports, zero structural problems; [gate receipt](picorv32-production-asic-gate/live_design.json) |
| Stage receipt | Canonicalization, live design, cell mapping, structural check, and mapped report all `completed`; `stopped_at=null`; [stage receipt](picorv32-production-asic-gate/synthesis_stages.json) |
| ASIC service | `measurement_status=qualified_stage_result`, `final_filelist_qualified=true`, `synthesis_stages.qualified=true` |
| Resource record | 24:05.33 tool wall time, 14,047,584 KiB maximum resident set size, exit 0; [GNU Time record](picorv32-production-asic-gate/time.txt) |

The canonical RTLIL, gate receipt, and mapped netlist were written in that
order at Unix times 1797718167.079, 1797718167.548, and 1797718173.792.
The copied gate receipt SHA-256 is
`a1e1273407dc4d72fa5a9ed0ee3fa21d18120542f12558fca455aff5c4036321`;
the stage receipt SHA-256 is
`254185a57fc3b41bdb4431826d5737a2d9b6e55a22978c9914ac06ca47f84b2b`.
The production service verified these and all other declared stage artifact
hashes against the execution receipt, then recomputed the stage record.

The full raw output remains under
`/home/gabcro/.cache/processorci-perf/asic-production-gate-20261219-current/17807601d2b905c4d287e407b6556a7735741b199917f437a2c9601d893969d5`.
An initial attempt with job ID `8beef0a068851cecedc9e80b4f3ffee36e0e0d52c9500ea72bac58cfd6d346b5`
still mounted the archived pre-gate Perf checkout. It was stopped and does
not contribute to this qualification.

This is one real-core production run. It verifies the gate and receipt path
for the selected PicoRV32 job; it does not qualify other cores or physical
behavior.
