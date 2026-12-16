# NOEL-V selected multi-library VHDL graph

The selected NOEL-V flat config has SHA-256
`69221156a25d9e99ed9a0dde77d561cee344f16330918a991348203854f503b8`
and lists 108 ordered VHDL files: 27 in `grlib`, 20 in `techmap`, and 61 in
`gaisler`. Its prepared source stamp matches core revision
`46010c63148aa63d45051a8ed76abc0ff2af3e90` and patch SHA-256
`d092466b8cb4860b3f928affe98f8cd344ddeab9fa52b902cdd9282b33b098e1`.
The [machine receipt](artifacts/noelv_vhdl93c_libraries.json) records all
108 source hashes, exact argv and the resource preflight.

One bounded GHDL 6.0.0 run analyzed the config's files in their selected
order with `--std=93c -Wno-hide`, each file's declared `--work` library and
three explicit library search paths. It then elaborated `noelvcpu` in
`gaisler`. The immediate fail-closed launch gate passed at 12,633,684 KiB
`MemAvailable` and 4,421,560 KiB free in `/tmp`. All 108 analyses and the
elaboration exited 0. The complete run took 1.45 seconds, peak RSS 54,120
KiB. The [compressed log](artifacts/noelv_vhdl93c_libraries.log.gz),
[launcher](artifacts/noelv_vhdl93c_libraries.py), and
[GNU Time record](artifacts/noelv_vhdl93c_libraries.time) are retained.

GHDL emitted 129 `-Wbinding` warnings for unbound technology components in
the elaborated library design. This is a successful VHDL analysis and top
elaboration, not proof that all technology cells for a particular FPGA or
ASIC target bind or that a synthesis graph preserves memories, clocks and
logic. The selected archived conversion instead puts all files in
`gaisler`; a [separate current attempt](noelv-archived-library-boundary.md)
fails on a `grlib` reference. The historical FPGA conversion stopped at a
simulation-only `riscv_disas.vhd` source after synthesis preprocessing.
Producing a target-specific synthesis-ready VHDL projection requires a
reviewed file/library plan and treatment of that source. No neutral stage
delta is promoted and P0B-01/P0C-02 remain open.

| Artifact | SHA-256 |
| --- | --- |
| Machine receipt | `6e92be2f2bb23ff490b9fd5f9648aecc45dbeec5942cc3c19dcd717ffb125eec` |
| Compressed log | `94df885888a0041316b12ab1a28298e3835149d9ce9c0ebc057be1f4cba72587` |
| Launcher | `0fe17e26feef915ce2654562aee489e5348c4696a6f5d1aa86219a8f54533a62` |
| GNU Time | `c32eb5255a0b94ebe347467ff430b99f03a0a8bbb56c30a2008aa7a37d68c02d` |
