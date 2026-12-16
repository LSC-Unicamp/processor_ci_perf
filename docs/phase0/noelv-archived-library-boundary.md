# NOEL-V archived work-library shape fails source binding

The selected NOEL-V config pins 108 VHDL files and assigns each to `grlib`,
`techmap`, or `gaisler`. Its `language_version` is `93c`. The archived executed
ASIC and FPGA conversion commands instead pass the complete ordered list to
one GHDL `--work=gaisler` invocation. That archived FPGA metrics conversion
failed at `riscv_disas.vhd` because the synthesis frontend saw an empty design
file after `translate_off` handling. Historical final-job source closure is
therefore not established.

The prior [VHDL-2008 attempt](noelv-vhdl08-invalid-probe.md) used the wrong
language standard and is not source evidence. This separate attempt used the
config's `--std=93c`, archived `--work=gaisler -Wno-hide` shape, and the same
108 ordered prepared source bytes. The
[receipt](artifacts/noelv_vhdl93c_gaisler.json) records each file's authored
library and SHA-256, exact GHDL argv and preflight. It used GHDL 6.0.0 in a
fresh work directory.

The fail-closed resource check passed with 12,730,000 KiB `MemAvailable` and
4,438,268 KiB free in `/tmp`. Analysis exited 1 in 0.018 seconds; total
elapsed time was 0.16 seconds at 19,020 KiB peak RSS. The first diagnostic
is `lib/grlib/modgen/leaves.vhd:797`:

```text
cannot find resource library "grlib"
unit "blocks" not found in library "grlib"
```

The [raw compressed log](artifacts/noelv_vhdl93c_gaisler.log.gz),
[launcher](artifacts/noelv_vhdl93c_gaisler.py), and
[GNU Time record](artifacts/noelv_vhdl93c_gaisler.time) are retained. No
`noelvcpu` elaboration ran. This standalone GHDL environment does not prove
the archived plugin environment would fail at the same file; its saved
historical first failure remains `riscv_disas.vhd`. It does show that simply
assigning all selected files to `gaisler` does not honor the config's explicit
cross-library references. A source-backed per-file-library analysis under
`--std=93c` is the next bounded check. P0B-01 and P0C-02 remain open.

| Artifact | SHA-256 |
| --- | --- |
| Receipt | `185a080af8a2cbc9c7eb96352ccf3b2de51a72833e8bf153a129decfdfaf5bdd` |
| Compressed log | `f6b34e9fa64c579221ca705d48308c78dcabecbbbe9efb0e59957c10361dd390` |
| Launcher | `d3974709542d54720a87270c5f3d4be34f44eedfbbe8d4374871a1a166a8922a` |
| GNU Time | `55de27f86f9b708a256eebaa6c3a94ac71a62b6094f97f76ea3d967a8328ca48` |
