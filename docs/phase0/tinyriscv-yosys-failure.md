# TinyRV Yosys structural-check failure

The pinned `tinyriscv` source at revision
`7cb8c8aa0676a27bacb574a80ac20a3c4508c939` selects 12 of its 16
configured sources at top `tinyriscv`. Slang compiles that selected list.
Yosys `check -assert` reports 32 problems, all bits of the same undriven
`clint.raddr_o[31:0]` port. The [failure receipt](artifacts/tinyriscv_yosys_failure_review.json)
pins the config and `clint.v` hashes, output hashes and warning classification.

Source review finds `raddr_o` declared in `rtl/core/clint.v:56` with no
assignment anywhere in that module. `rtl/core/tinyriscv.v:361` connects it
to `clint_raddr_o`, which feeds `csr_reg.clint_raddr_i` at line 203. The CSR
register uses that address to select read data. An isolated diagnostic copy
changed the port to a wire and assigned `ZeroWord`; the same Yosys frontend
then passed. This establishes the cause of the 32 Yosys findings, but a zero
tie-off is not yet a justified functional repair. The intended interrupt CSR
read-address semantics need review before changing the source or publishing
a synthesis source selection.

The core checkout and frozen Phase 0 checklist remain unchanged.
