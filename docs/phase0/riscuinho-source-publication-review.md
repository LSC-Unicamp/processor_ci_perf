# RISCuinho stage-source publication review

The [automatic graph receipt](artifacts/riscuinho_discovered_module_closures.json)
was reviewed against the pinned prepared checkout, all ten source hashes, the
RV-Bench patch hash, and the actual `RISCuin.v` conditional instances. Under
the no-define ASIC mode, `ProgramMemory` and `DataBusControl` are active.
Under the `SIMULATION` FPGA metrics mode, both are bypassed. The two other
candidate providers are behind `RISCUIN_ControlSystemOperation` and
`__ICARUS__`; they remain in the neutral base and are excluded only from the
two reviewed stages.

The [candidate](artifacts/riscuinho_discovered_neutral_candidate.json), SHA-256
`e54d50d8c05b03d3722078cb779239a45b21d416d43827840725c832160eaa04`,
passed Discover v1.1 schema validation. The shared contracts resolver selected
the graph's exact ordered eight ASIC files and six FPGA metrics files from the
pinned prepared tree. Both lists passed structural frontends. The reduced FPGA
metrics report is byte-identical to the former nine-file report, and the
reduced ASIC synthesis mapped Verilog and ODB are byte-identical to the former
ten-file outputs. The prior unpublished draft, SHA-256
`a010564d75797c3136bd9412b23e095185f42e269395410c0f7367002ac3a753`,
remains unchanged.

The reviewed source selection was published in Discover commit `a51830e` as
`published/core-config/perf/v1/riscuinho.json` with the candidate's exact
bytes. No prior published RISCuinho Perf document was overwritten. Publication
qualifies only these ASIC and FPGA metrics source selections. FPGA hardware,
arbitrary include closure, physical ASIC route, timing and CPU behavior remain
outside this decision. The frozen Phase 0 check list was not changed.
