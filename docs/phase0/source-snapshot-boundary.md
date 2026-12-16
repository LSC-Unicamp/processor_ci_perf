# Phase 0D source snapshot boundary

`core.source_receipt` captures the selected `effective-job` identity, base and
stage digests, ordered RTL file hashes, authored-source hashes, include-dir
paths, VHDL library map, and separately named target and generated asset
hashes. It checks the resolver's stage digest against the selected ordered
sources, includes and VHDL libraries. `verify_source_snapshot` repeats this
read before a future promotion
and rejects changed source bytes, ordered job membership, target assets,
generated assets or resolved paths. Paths cannot escape the prepared source
root; target and generated asset paths must be absolute.

This is a pre-promotion input guard for P0D-03. It reports `not_run` and
`unverified` for compilation and include-graph closure. An include directory
is pinned by path only: consumed headers must be named and hashed by the
source-graph/compile receipt before P0D-01 or P0D-02 can close. The module
does not publish a neutral config, claim source completeness, or infer a
successful frontend run. Phase 0's existing 12 check IDs remain unchanged.
