# e603 Discover simulation-base lint checkpoint

This is a bounded source-membership check for the same e603 input as the [exact ASIC delta](e603-exact-delta-checkpoint.md) and [checked ASIC target job](e603-target-qualification-checkpoint.md). It does not change RTL, macros, timing, source lists or the frozen checklist. No neutral config was published.

## Pinned inputs and guided Discover run

- Discover checkout: `a51830e52ce0892abe9d4f2ff2b4c7c20a32c820`; Verilator `5.054`.
- Upstream e603 checkout: `b246aaa5343b195c0e73ab0776871a3a60b29e0d`; identity `https://github.com/Nuclei-Software/e603_hbird`.
- Existing RV-Bench preparation patch: SHA-256 `003f1de5d239cab9a46affcb7ac8bf2d480f4e965171c55d243acba0524714e0`. It changes only `design/core/e603_core_wrapper.v`. `git apply --check` passed on the clean pinned checkout; the patch was applied in a disposable Git worktree.
- All eight source hashes and the consumed header matched [the existing pinned receipt](artifacts/e603_pinned_discovery_inputs.json). Selected lint input hashes are listed below.

| Project input | SHA-256 |
| --- | --- |
| `design/core/e603_core_rams.v` | `f9d784f21dedd00afad3b77ac087d4b618cae9b280c6e5b50dfc13cd907361f8` |
| `design/soc/e603_soc_misc.v` | `4b76c0d48cc24add539fa6e296d1b978106e6c15bb453eba530935b6c2a022bb` |
| `design/tech/e603_hand_mux_bit.v` | `e6a49b1897b37cd46da5e0bffd51a0f863d04adf38bcc1b7bafe94c03fc3cb48` |
| `design/core/e603_core_wrapper.v` | `69a5ccc3034b07d6124bb6988dad7ddd8209e43a8dd97c112972e0610b96cf9e` |
| `design/core/global.v` | `39dc2658d350ab8293953b819346339cac640f377b4bfa3bec30ed5b9828d2f9` |

The normal Discover CLI invocation from the Discover checkout was:

```bash
python -m processor_discover.cli --processor-url https://github.com/Nuclei-Software/e603_hbird --local-repo /tmp/e603-discover-base-20261218 --top-module e603_core_rams --max-candidates 1 --run-timeout 120 --output-mode json --config-path /tmp/e603-discover-output-20261218
```

It returned `validated`, `compilation_success`, candidate `204ae799cfedd82f967aa0b2f33727a89735343ff9d48b707753b61b9ae87f68`, report ID `dbc718860588ddcb6ddff3b2078657ce07c4ed4fca913b3adcf02c6b5f50868f`. The successful Verilator invocation ID was `dab00b8134b0f1f26a45e07ee8861ee419b8bc1105589defb007d75971598d09`, with exit 0. The generated temporary report SHA-256 was `493c84a7cd8fd2581bcd1fde17bb212fa7fb27f7d3d45d98f2f99a7b1edc5b63` and temporary config SHA-256 was `62ba10855ef2d6f53762cfab2844761dd4f98376a2755afb0dc2ae6ee51c1064`. These temporary files are local run outputs; their paths are not publication URLs.

The successful lint argv, run from `/tmp/e603-discover-base-20261218`, was exactly:

```text
verilator --lint-only -Wall -Wno-fatal --no-timing -Wno-PROCASSWIRE --relative-includes -DEN_EXCEPT -DEN_RVZICSR --language 1800-2023 --sv --top-module e603_core_rams -Idesign/core -Inuclei-sdk/application/cpu_features/icache/cpufeat_icache_lock -Iriscv-tests/isa_origs/macros/scalar -Ivsim -Inuclei-sdk/application/cpu_features/dcache/cpufeat_dcache_lock_unlock -Inuclei-sdk/NMSIS/DSP/Include -Iriscv-tests/env_origs -Iriscv-tests/env_origs/v -Itb -Inuclei-sdk/application/cpu_features/dcache/cpufeat_dcache_replace -Inuclei-sdk/application/baremetal/benchmark/coremark -Inuclei-sdk/Components/profiling -Inuclei-sdk/application/cpu_features/low_power/cpufeat_low_power_wfe -Inuclei-sdk/application/rtthread/msh -Inuclei-sdk/NMSIS/NN/Include -Inuclei-sdk/NMSIS/DSP/PrivateInclude -Inuclei-sdk/OS/FreeRTOS/Source/include -Inuclei-sdk/application/cpu_features/dcache/cpufeat_dcache_memory_copy -Inuclei-sdk/application/freertos/demo -Inuclei-sdk/OS/RTThread/libcpu/risc-v/nuclei -Inuclei-sdk/OS/FreeRTOS/Source/portable -Inuclei-sdk/application/cpu_features/latency/cpufeat_latency_pointer_chasing_cache -Inuclei-sdk/application/cpu_features/latency/cpufeat_latency_load_to_add_cache -Inuclei-sdk/application/baremetal/demo_nice -Inuclei-sdk/OS/ThreadX/common/inc -Inuclei-sdk/OS/RTThread/components/finsh -Iriscv-tests/env_origs/p -Inuclei-sdk/application/cpu_features/latency/cpufeat_latency_load_to_add_lm -Inuclei-sdk/application/rtthread/demo -Inuclei-sdk/application/cpu_features/mmu/cpufeat_mmu_sv39 -Inuclei-sdk/NMSIS/Core/Include -Inuclei-sdk/OS/RTThread/include/libc -Inuclei-sdk/SoC/evalsoc/Board/nuclei_fpga_eval/Include -Inuclei-sdk/application/baremetal/benchmark/dhrystone -Inuclei-sdk/application/cpu_features/low_power/cpufeat_low_power_eclic_wfi -Inuclei-sdk/application/cpu_features/dcache/cpufeat_dcache_invalid -Iriscv-tests/env_origs/pt -Inuclei-sdk/application/cpu_features/latency/cpufeat_latency_pointer_chasing_lm -Inuclei-sdk/OS/RTThread/include -Inuclei-sdk/application/ucosii/demo -Iriscv-tests/env_origs/pm -Inuclei-sdk/NMSIS/DSP/Include/dsp -Inuclei-sdk/OS/UCOSII/source -Inuclei-sdk/SoC/evalsoc/Common/Include -Inuclei-sdk/OS/ThreadX/ports/nuclei -Inuclei-sdk/OS/UCOSII/arch -Idesign/soc -Idesign/tech -Wno-lint -Wno-fatal -Wno-style -Wno-UNOPTFLAT -Wno-UNDRIVEN -Wno-UNUSED -Wno-TIMESCALEMOD -Wno-PROTECTED -Wno-MODDUP -Wno-REDEFMACRO -Wno-BLKANDNBLK -Wno-SYMRSVDWORD -Wno-STMTDLY -Wno-SELRANGE design/core/e603_core_rams.v design/soc/e603_soc_misc.v design/tech/e603_hand_mux_bit.v
```

Discover first tried only `e603_core_rams.v` and got missing modules. Its second invocation selected the following **three authored compilation units in order**: `design/core/e603_core_rams.v`, `design/soc/e603_soc_misc.v`, `design/tech/e603_hand_mux_bit.v`. The report records 48 include directories and Verilator warnings; it does not establish semantic correctness.

## Opened-source closure

A bounded dependency replay appended `--MMD --Mdir /tmp/e603-discover-lint-deps-20261218` to the successful lint argv. Verilator again exited 0. Its dependency file SHA-256 was `2359b9981124768def5cec2d007a35bdd2126ff9247a88a51abf6a515b519114`. After excluding Verilator's installed standard files, its **five opened project files** were, in dependency order:

```text
design/core/e603_core_rams.v
design/core/e603_core_wrapper.v
design/core/global.v
design/soc/e603_soc_misc.v
design/tech/e603_hand_mux_bit.v
```

Thus the three authored units caused one additional RTL unit, `e603_core_wrapper.v`, to be auto-loaded and one header, `global.v`, to be included. These are distinct from the authored list. No RAM, sync, clockgate or technology-library RTL was opened in this simulation lint. A separate `-E --MMD` preprocessing replay exposed the same three authored files plus `global.v`; elaborating lint was needed to reveal the auto-loaded `e603_core_wrapper.v`.

To test the broad include search, a second lint replay removed every `-I` switch from the exact successful argv except `-Idesign/core`, `-Idesign/soc`, and `-Idesign/tech`, retaining their order and all other flags and source arguments. Its exact command, also run from the disposable source worktree, was:

```text
verilator --lint-only -Wall -Wno-fatal --no-timing -Wno-PROCASSWIRE --relative-includes -DEN_EXCEPT -DEN_RVZICSR --language 1800-2023 --sv --top-module e603_core_rams -Idesign/core -Idesign/soc -Idesign/tech -Wno-lint -Wno-fatal -Wno-style -Wno-UNOPTFLAT -Wno-UNDRIVEN -Wno-UNUSED -Wno-TIMESCALEMOD -Wno-PROTECTED -Wno-MODDUP -Wno-REDEFMACRO -Wno-BLKANDNBLK -Wno-SYMRSVDWORD -Wno-STMTDLY -Wno-SELRANGE design/core/e603_core_rams.v design/soc/e603_soc_misc.v design/tech/e603_hand_mux_bit.v --MMD --Mdir /tmp/e603-discover-narrow-deps-20261218
```

It exited 0 and opened the same five project files. Its stderr SHA-256 matched the broad replay (`31fe29a24209c38fd7f2e12b66297c25aeca06138567d35f9d9cfc3ae71e9491` for each); its dependency file SHA-256 was `454f266b3ab9e36ed52b851fd7ba84af67b41b1bb37ed879d1ab80e6550f90b8`. The 48 directory set is unnecessary for this exact lint. Its broad search scope must not be copied into an exact stage job merely because Discover proposed it.

## Disposition

This is a lint-backed **candidate** for an explicit neutral simulation base, not a reusable or published neutral config. The Discover report records `source_dirty=true`, `source_pin_reusable=false`, and `effective_compilation_inputs.status=unavailable` because no selected authored source plan was available and some captured switches had unknown origin. The temporary config omits both `source_revision` and reviewed patch provenance. The later [prepared-source admission](prepared-source-admission-checkpoint.md) pins the reviewed patch and replays local lint on an explicit four-file base with narrowed includes. Discover publication still requires independent review of that base and its preparation recipe.

If this exact three-file authored list is later chosen as the explicit neutral base, the checked ASIC final filelist has four additional **core file memberships**: `e603_gnrl_tech_ram.v`, `e603_gnrl_tech_sync.v`, `e603_gnrl_tech_clkgate.v`, and explicit `e603_core_wrapper.v`. That wrapper is already opened by simulation autoload; its explicit ASIC membership is still a filelist difference. The ASIC `std_lvt.v` is a pinned target-library member, not a neutral core include. The final ASIC order differs from the three-file lint order, so an exact stage declaration would also need a reviewed ordered override and the selected stage defines. These statements are conditional comparisons, not a published neutral ASIC delta or a correctness claim.

The prepared-source admission replay also linted the explicit four-RTL
simulation closure: the three authored units plus `e603_core_wrapper.v`, with
`global.v` pinned as a consumed header. From that base, the selected FPGA
six-file graph adds `e603_gnrl_tech_sync.v` and
`e603_gnrl_tech_clkgate.v`; the ASIC seven-core-file list adds those two and
`e603_gnrl_tech_ram.v`. Both stage lists need an ordered override to match
the proposed active graphs. The archived FPGA frontend actually listed a
seventh, inactive RAM file; six-file final-input equality needs a bounded
replay. `std_lvt.v` remains an eighth ASIC target-library
member. This explicit-base interpretation avoids relying on Verilator module
autoload when publishing a complete simulation source list, but still needs
Discover publication and independent stage review.

The later [Discover publication](../../../processor_ci_discover/docs/perf-e603-source-publication.md)
accepted the explicit four-file base and its embedded patch after independent
review. A bounded six-file FPGA frontend replay resolved the archived
seven-file input difference. This checkpoint's earlier three-file guided
Discover report remains a candidate receipt, not the published config.
