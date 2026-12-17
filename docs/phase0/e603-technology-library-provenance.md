# e603 technology-library provenance and discovery rerun

The final, checked e603 ASIC job includes eight ordered RTL files at the fixed
`e603_core_rams` top. One is the original
`syn/techlib/library/std_lvt/verilog/std_lvt.v`, SHA-256
`efc129d7d85dbc7985bdf55aca6303a9688137a37aba2101b5ab6c2d4b9d1d1e`.
The job's `rtl.f` has SHA-256
`83dab3608e57968c7beb386e1dbf14bd62266cf3d0252b26295680ca988daede`.
The [final-job review](e603-final-asic-job-source-review.md) and the
[model-assisted graph](e603-model-assisted-source-delta.md) independently pin
these inputs. The latter reaches two LVT cell modules, but its substitute
blackboxes were never part of the final job.

Standalone Slang accepts the unchanged original eight-file list with
`SYNTHESIS`, yet `--Mmodule --depfile-trim` reports only seven files. Discovery
now accepts `required_library_files` from a reviewed, checked stage job and
retains each named candidate in its original order. It hashes those bytes,
records the seven-file trim separately, and marks selection and provider
mapping for review. This is job-membership provenance, not a claim that Slang
proved technology-cell reachability. An unlisted or changed library fails
before publication.

The [rerun receipt](artifacts/e603_technology_library_provenance_rerun.json)
pins the original source and header hashes, final ASIC filelist and tools. It
ran the new full stage-delta path against `/tmp/perf-e603-stage`: ASIC selected
all eight checked sources, while the `FPGA_SOURCE` Yosys graph selected six.
The two ASIC-only sources are `e603_gnrl_tech_ram.v` and the original
`std_lvt.v`; no FPGA-only source remains. The checked Slang frontend passed on
the unchanged original ASIC sources and consumed the pinned `global.v` header.

The new provenance field supports only files explicitly listed by a checked
job. It does not infer libraries from filenames, prove cell behavior, or
replace the [corrected ASIC synthesis](e603-corrected-asic-synthesis.md).
The frozen Phase 0 checklist is unchanged.
