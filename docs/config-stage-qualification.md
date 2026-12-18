# Exact generic stage qualification

`core.config_stage_qualification.qualify_stage_candidate` takes one
[active candidate proof](config-stage-candidate-proof.md), the original
Discover input receipt, baseline receipt, neutral config and stage profile.
It verifies source revision, selected and proposed source hashes, the exact
one-file stage patch, fixed top, ordered files, defines, frontend, profile
digest and Yosys launcher hash before running. It accepts only one new tracked
Verilog/SystemVerilog module in the ASIC or FPGA metrics list. The input proof
is caller-supplied, so the runner checks its complete witness and replays the
active candidate binding, interface, port widths and elaborated JSON digest.

The runner performs a fresh structural elaboration and generic synthesis
(`synth -noabc`) under the exact selected Yosys or Yosys Slang stage mode. It
saves both exact argv, lossless compressed logs and hashes. Frontend logs must
show the proposed files in their exact order. Any frontend warning blocks the
candidate. This bounded route rejects include directories, textual includes
and consumed headers because hashing a header after a read cannot prove its
bytes at the time of parsing. The Yosys JSON results record the retained top
and ports, reachable cell count, state bits, memory records, blackboxes and
candidate-source origins before and after synthesis. A missing top, changed
port interface, reachable blackbox, vanished state or vanished candidate
origin blocks the candidate. A pre-synthesis memory declaration or cell needs
separate mapping review and blocks this bounded result. `check -assert` runs
before and after synthesis.

A passing result is `generic_frontend_candidate_passed` with
`generic_frontend_qualification: candidate_pending_independent_review`.
`target_qualification` remains `not_run`; ASIC physical design, FPGA device
mapping, functional equivalence and independent review remain separate.
Memory lowering is explicitly flagged for review. The runner does not edit
or publish a config. VHDL, selected parameters, custom stage flags, target
libraries and generated sources without pinned provenance are unsupported in
this bounded route. Source races within frontend reads remain outside this
receipt's guarantee; the before/after source hashes detect persisted drift.
The frozen checklist is unchanged.
