# NF5 external-memory ASIC synthesis boundary

The audited NF5 row remains at upstream revision `d38d19de8cd7c27edff05fd9298e482ddae2366f`, top `Core`, and the same 29 ordered source files. The archived default ASIC run selected only `clk` and `rst_n` at the top, so Yosys legitimately optimized it to zero mapped cells. Its `empty_mapped_top` receipt remains valid.

The prepared, reviewed `src/top/Core.v` (SHA-256 `80b13ea83904b5355e0818dd98cee84ec917f0bcae4c714132e8babde97480de`) also has a `SIMULATION` branch with seven external memory ports. That branch connects `sim_instr_addr` to `Fetch_NextPC`, `sim_instr_data` to `Icache_Instr`, and the data address, read data, write data, byte select, and write enable to the existing memory-stage signals. It bypasses the internal `Dcache`. It has no memory handshake or physical macro. This is a **separate external-memory integration profile**, not evidence that the default internal-cache processor has been synthesized or that either interface is behaviorally correct.

`scripts/run_real_core_asic_corpus.py --start 18 --stop 18 --nf5-external-memory-interface` now selects that branch only after checking the exact config, revision, 29 source hashes, Core hash, port declarations, and source connections. It retains the `Core` top and ordered filelist, selects `-D SIMULATION --single-unit`, uses the source-backed `clk` port, and sets `SYNTH_MEMORY_MAX_BITS=8192`. The 8,192-bit bound covers the five inferred decode/register memories totaling 6,992 bits; the default 4,096-bit limit stopped the first attempt. The option is isolated to rank 18 and leaves ordinary corpus runs unchanged.

## Measured outcome

The selected interface passed Slang read and hierarchy. Its canonical RTLIL SHA-256 is `70ab8c7d6271737780b64c9938fe8e5c4d1803a9be7a59ce9173e02c1847a54b` and declares exactly nine top ports: `clk`, `rst_n`, and the seven `sim_*` ports. A bounded Yosys `synth -top Core -noabc; check; stat` on that canonical input completed with **25,303 generic cells including submodules** and zero reported structural problems. The raw log is `/home/gabcro/.cache/processorci-perf/nf5-external-memory-review/generic-synth.log`, SHA-256 `17ca0b02bd54deb1516a3f733e605a6fbd934d6550eabc6b6121f42d1f6d7c5c`. A separate generic ABC mapping with `strash; map` also completed; it does not establish ASAP7 cell mapping.

The later [early live-design gate](real-core-30-asic-live-stage-gate.md) now records this nonempty generic result automatically in the corpus runner and rejects the default two-input empty top before cell mapping.

Fresh ORFS/ASAP7 runs in `/home/gabcro/.cache/processorci-perf/nf5-external-memory-review/` preserved the exact input and command in each `result.json`:

| Run root | Outcome | Raw log SHA-256 |
| --- | --- | --- |
| `orfs` | 4,096-bit default memory limit stopped the five inferred memories; 6,992 bits were observed | `436e911d69363f431102d1cb18d92e5b7f70c6c166e556d00862e69bdb828e71` |
| `orfs-memory8192` | 120-second timeout in ABC area mapping | `837d1b99047a647867e41ab03be49656d4c3f99f900e9e50d7b5f9564c2dcf9a` |
| `orfs-memory8192-long` | 600-second timeout at the same mapping step | `12451b403797c190c58ce52144b1910559d5b78cc6f33d9437e499d25413fe77` |

Isolated short ABC script and disabled-area-recovery trials also timed out at 120 and 180 seconds. The latter raw log is `abc-no-recovery/run.log` under the same cache root (SHA-256 `e59dddeedcf9a0099f79b719df698f8421945cefdeb31b3381ea68be118496d8`). Neither mapping variation is part of the retained runner profile. None of the ORFS attempts produced final `synth_stat.txt` or `synth_check.txt`. **The zero-cell source boundary is resolved, but final ASAP7 mapped synthesis is still unqualified**. NF5 remains outside the 20/30 completed exploratory ASIC count. Physical memory, placement, timing, power, and processor behavior remain unqualified.
