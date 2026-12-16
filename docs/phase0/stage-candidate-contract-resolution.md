# Phase 0B/0C-01 candidate contract resolution

`core/stage_candidate_resolution.py` applies one Phase 0B `StageProposal` to
a detached copy of a pinned neutral core document. It requires the original
core digest, revalidates the candidate against current source bytes, refuses
to overwrite a declared stage, and calls the shared
`processor_ci_configuration_contracts` `load_core`,
`resolve_core_sources`, and `resolve_job` APIs. Its effective job keeps exact
ordered RTL membership, VHDL library associations and the original include
directories. No neutral document is written or published. The result status
is always `unpublished_candidate_requires_frontend_review`.
The shared contracts package must be installed for this optional neutral
path; the existing Perf CLI remains independent of this helper.

The focused synthetic check replaces one VHDL source, orders the replacement
before a retained package, and resolves their `core` and `support` libraries
with one unchanged include directory. Controls reject a changed document
digest, a forged candidate patch, changed source bytes and an existing stage
declaration. The three focused tests passed; they verify the contract
boundary, not the HDL design.

## Pinned Ibex source-only replay

The neutral input is Discover
`published/core-config/wrapper/v1/ibex.json`, SHA-256
`abf1559d35ea892f6723ffc17fb4e58df56b5cc8f2e5e32674503d0281254a85`.
The legacy flat config is RV-Bench `config/cores/ibex.json`, SHA-256
`4bd90ca5fcb2b824fa41ce89616d113f8dcf261daa4e0c873edca06c55b12216`.
The source root is the RV-Bench Ibex checkout at
`19592a1fc7ba7e85427906cd4d86b8356b91a45d`. The legacy `files` list
and neutral base each have 58 paths in equal order. A no-delta
`fpga_metrics` candidate resolved through the contracts API to 58 RTL paths,
no VHDL libraries and source-list digest
`1f51c23f66c13aeac090dba2badcba8d718a4a691a1a8e29495e53ec87de678e`.
Its candidate effective-job digest is
`d4de9d5fd0da28c99e0fe88fc1d3b72107f0219ef6bae40c088ef857c085c81b`.

The neutral effective job has **six** include directories. The legacy flat
config has **five**; the additional neutral entry is `.`. Their effective
compiler search behavior may depend on the frontend and working directory,
so equality is unresolved. No executed final metrics argv, active-define
source graph or FPGA elaboration is represented by this replay. P0B source
graph and P0C compile-path qualification remain open.
