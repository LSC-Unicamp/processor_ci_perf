# Ibex active include-path comparison

The [prior Ibex lint](ibex-active-define-source-graph-probe.md) used the five
include directories in the selected legacy config. Discover's Wrapper-neutral
Ibex document adds `.` as a sixth include directory. To measure this exact
difference, two bounded Verilator `-E` passes used the same pinned 58 ordered
RTL files, `ibex_top`, source checkout
`19592a1fc7ba7e85427906cd4d86b8356b91a45d`, no explicit defines or
parameters, and Verilator 5.054. The only argv difference was `-I.` inserted
before the source files. The [machine receipt](artifacts/ibex_include_comparison.json)
stores both complete argv lists, input pins and resource preflights.

Both passes exited 0 and produced **byte-identical** 912,393-byte
preprocessed output, SHA-256
`46dd8d9615e97794fd1f6d3e9d46ae7cfc3c80acb75c807439677bb106f35302`.
The [saved output](artifacts/ibex_legacy_preprocessed.sv.gz) contains line
records for all 58 selected sources and seven additional, hashed include
files. No active line record names `formal_tb_frag.svh`, which the static
source scan had flagged. The receipt records both GNU Time results; both
stderr streams were empty.

This resolves the five-versus-six include-directory difference **for this
Verilator preprocessing profile**. It does not establish Synlig, Slang, VHDL
or selected synthesis-define behavior, nor a complete active dependency graph
for every stage. P0B-01 and P0C-03 remain open; no frozen check changed.

| Artifact | SHA-256 |
| --- | --- |
| Comparison receipt | `ff722efd160a2550bd2fa538524a740e488202fef7d82dff115a0fab9a7f509d` |
| Saved preprocessed output | `8706081022b2fa08dfb8926888e847c8bff2268838ab054ab8642b5963a90687` |
| Legacy GNU Time | `2b66db0fad3129026c2c16bd43066a8e21ca9afd3ba0a0ba92fe1ede80ed75c3` |
| Neutral GNU Time | `9a8b49000d79f0620f6daf2f26af6eae0401cdb5eb7912502e74f9cf7e7519bf` |
