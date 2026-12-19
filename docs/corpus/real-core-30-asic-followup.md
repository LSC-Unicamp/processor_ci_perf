# ASIC follow-up for the audited 30 cores

This checkpoint follows the [first ASIC synthesis diagnostic](real-core-30-asic-first-pass.md). It keeps the same audited configs, tops and prepared source revisions. The runner now applies exact, source-pinned [frontend](real-core-30-asic-frontend-followup.md), [memory](real-core-30-asic-memory-policy.md), [VHDL conversion](real-core-30-asic-vhdl-conversion.md) and [staged input](real-core-30-asic-input-omissions.md) profiles, and quotes paths in its Slang filelist. A profile is an input selection; only a final `synth_stat.txt` plus zero-problem `synth_check.txt` counts as completed exploratory synthesis. No core RTL or frozen roadmap check changed.

| Outcome after bounded follow-up | Cores | Evidence boundary |
| --- | --- | --- |
| Existing completed exploratory synthesis | PicoRV32, riscv_pipeline, Hazard3, KianV, Ibex, SCR1, CV32E40P | Seven first-pass final checks; no new run required. |
| New completed exploratory synthesis | RS5, e203_hbirdv2, neorv32, Pequeno-Risco-5, VexRiscv, ReonV, e603 | Final checks report zero problems; exact run receipts are in the profile notes. e603 required a 1,800-second cap with unchanged current-image inputs. |
| Frontend selected, mapping timed out | Cores-VeeR-EL2 | Read, hierarchy and canonicalization passed with pinned interface flags; no final synthesis report. |
| Memory limit cleared, mapping timed out | Grande-Risco-5, SparrowRV, CVA6, NOEL-V | The 4,096-bit policy stop is gone under reviewed limits; no final synthesis report. |
| Persistent mapper timeout | TinyRV | Unchanged inputs reached the same ABC point at the original 120-second and longer 300-second caps. |
| Input profile repaired; structural check timed out | RV32IC-CPU | Quoted filelist, Verilog-2005 settings and reviewed removal of unused spaced include dirs passed source reading; Yosys `CHECK` hit the 180-second cap. |
| Input profile repaired; source construct still rejected | PipyV, Aquila | PipyV reaches a mixed-assignment error; Aquila's staged image removes the missing-file error, then its nonblocking initialization fails. Neither emitted a final check. |
| Unsupported under the audited input | RISCuinho, riscv_fpga, Stardusten_riscv, RV12, Evensgn_RISC-V-CPU, NF5, Anfield | Exact reasons and attempted read-only probes are in the frontend note. No source rewrite or image substitution was admitted. |

The repaired failure classifier distinguishes missing `$readmem` images, compilation-unit profiles, filelist encoding, source closure, frontend limits, memory limits and resource stops. Focused ASIC profile, repair and service checks passed 26 tests and seven subtests after integration. The integrated runner's generated Make inputs were checked without duplicating the completed Docker jobs; NOEL-V and ReonV conversion plus memory selection were exercised in fresh output roots.

**Fourteen of the thirty cores now have completed exploratory synthesis checks:** seven from the first pass and seven from these pinned reruns. The other sixteen have explicit source, tool, target-input or bounded-runtime outcomes; no timeout was counted as a pass.

These are ORFS/ASAP7 **synthesis diagnostics**. They do not establish physical placement, timing, memory-macro views, power, processor behavior or source-patch correctness. A mapping timeout is a resource result. The seven unsupported frontend/input cases retain their audited bytes and require separate source, image or tool evidence before a new profile can be selected. The production ASIC MCP service still has only its narrow pinned PicoRV32 ordinary and riscv_fpga macro catalog; this exploratory corpus does not silently expand it. General service admission would need reviewed target clocks, memory macro views and physical constraints for each new profile.
