# Pinned source candidate search

`core.config_stage_candidates.index_config_candidates` takes the lint-backed
Discover input receipt from the [baseline adapter](config-to-stage-baseline.md),
the same neutral config and its checked source root. It checks the config
digest, selected list, top, source revision, tracked Git state and selected
source bytes before and after scanning. The default bounds are 10,000 tracked
HDL files and 256 MiB of HDL source. Exceeding either bound stops with
`candidate_budget_exceeded`; it never returns a partial pool as complete.

The index includes all tracked in-root `.v`, `.sv`, `.vh`, `.svh`, `.vhd` and
`.vhdl` files, even when a file is absent from every neutral stage list. Each
record carries its SHA-256, size and provenance as a simulation selection,
neutral base file, declared stage file or repository scan candidate. It also
records lexical module, interface, package and entity declarations plus
quoted textual include hints. The source list retains its authored order;
the scanned candidate pool is sorted solely for stable indexing and is never
used as compile order.

`lookup_candidates` returns every matching provider hint and explicitly leaves
`selected_source` null. Same-name providers are ambiguous. Preprocessor
conditions, macros, VHDL library binding, package grammar, include resolution,
generated outputs outside Git and target libraries still need stage-specific
frontend and provenance checks. A one-hint result is not a qualified source
delta. `verify_candidate_index` recomputes the inventory before a later phase
uses it, rejecting changed source bytes or tracked membership.

On the pinned PicoRV32 source root, the index found 41 tracked HDL files
totalling 248,405 bytes while the lint-backed simulation selection contained
only `picorv32.v`. This is a search pool, not an approved expansion of that
selection. The frozen Perf checklist is unchanged.
