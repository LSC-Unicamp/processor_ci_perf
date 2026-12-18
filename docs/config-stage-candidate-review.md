# Config-to-stage candidate review

The command below joins one saved Discover simulation input and stage baseline
with its diagnostic triage, proves one candidate's active interface, and
replays the proposed ordered sources through generic structural and synthesis
checks. It writes a JSON receipt; it does not change the neutral config.

```bash
python -m scripts.qualify_config_stage_candidate \
  BASELINE_RECEIPT TRIAGE_RECEIPT CONFIG PROFILE SOURCE_ROOT \
  fpga_metrics CANDIDATE_PATH OUTPUT --yosys /opt/oss-cad-suite/bin/yosys
```

`asic` is also accepted. The baseline command is documented in
[Discover config to stage baseline](config-to-stage-baseline.md); the triage
command is documented in [Config stage candidate triage](config-stage-triage.md).
This route accepts one unselected, tracked Verilog or SystemVerilog module
added to the unchanged neutral base. The candidate must uniquely resolve a
stage-only missing provider. Source revision, selected bytes, profile,
frontend, defines, tool, patch, active binding, port interface, ordered
frontend inputs and retained structure are checked. Warnings, consumed
headers, selected parameters, VHDL, replacements and ambiguous providers
fail closed under the current implementation.

The focused test and a separate command replay used a committed two-file
fixture: `top.v` invokes `candidate.v` only with `FPGA` defined. Simulation
lint passed on `top.v`; the FPGA metrics baseline reported the missing module;
triage proposed one source candidate; exact proof found one active binding;
and generic Yosys Slang synthesis retained the eight state bits and top
ports. The ordered frontend inputs were `top.v`, `candidate.v`. Both focused
real-tool tests passed on 2026-12-18. Independent review also checked the
[saved CLI receipt](phase0/artifacts/config_stage_synthetic_candidate_review.json)
at SHA-256
`150df0cea80237720546458f0dac00c4135b7e24f7e5d3786700f67193767143`:
the fixture Git HEAD `4762c9e` was clean, the proposal appended only
`candidate.v`, both frontend runs had zero warnings, and state remained eight
bits with no blackbox or memory. The review accepts this exact synthetic
generic frontend candidate, without changing the receipt's publication block.
The receipt records a temporary fixture checkout path; the focused test
recreates its HDL and checks the same behavior, but does not reproduce that
temporary Git commit hash.

The receipt intentionally reports `publication: blocked`. A generic frontend
candidate pass is not an ASIC PDK job, FPGA device mapping, physical result,
functional equivalence proof, or published stage delta. The general
config-to-stage path still needs real target inputs and qualification for
other candidate classes. The frozen checks and denominator are unchanged.

The existing real-core evidence does not supply a published config matching
this one-file-addition route: PicoRV32 needs no source delta; RISCuinho's
reviewed deltas exclude files; Ibex uses parameters and includes. The closest
ASIC source finding, [e603](phase0/e603-model-assisted-source-delta.md),
needs two sources, a consumed header and a technology library. It requires a
separate exact proof and ORFS target job rather than treating this generic
fixture as real-core qualification.
