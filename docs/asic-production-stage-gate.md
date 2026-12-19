# Production ASIC synthesis gate

The ordinary ORFS ASIC flow now runs its checked canonicalization target,
assesses the exact canonical top with Yosys `synth -noabc; check; stat`, and
only then starts mapped synthesis and physical implementation. A missing
canonical design, a top without observable outputs, zero optimized cells,
structural errors, or a failed Yosys process stops the job before mapping.
`live_design.log` and `live_design.json` retain the gate evidence.

The flow writes `synthesis_stages.json` after each attempt. It records
canonicalization, live design, cell mapping, structural check, and mapped
report independently. The ASIC service declares these files in new ordinary
job plans, pins their hashes in the execution receipt, and recomputes the
stage record when reading a result. A completed process without a matching
live receipt and all completed synthesis stages is a partial result. Historical
jobs without these files remain readable but cannot acquire the new stage
qualification retroactively.

This gate tests observability and retained logic before ABC. It does not
prove functional correctness, memory binding, timing, or routing. The
separately pinned selected macro area job remains an area-only exception;
its result keeps its own narrow qualification rules.
