# Three pinned ASIC input omissions

The 30-core exploratory ASIC launcher dropped three selected inputs. `scripts/asic_corpus_frontend.py` now returns exact, fail-closed input profiles for them; it does not claim synthesis success or edit RTL. The selector checks the audited config SHA and revision, top, complete prepared-source order and hashes, and the relevant authored fields. The runner must reject `profile_status="unsupported"` before launching ORFS.

| Core | Selected input profile | First downstream boundary already observed |
| --- | --- | --- |
| PipyV | The pinned config declares `language_version="2005"`; use Slang `--std 1364-2005 --single-unit` for its 14-file source set. | Direct read gets past macro scope, then Slang rejects mixed blocking/nonblocking writes in `src/regfiles.v:36`. |
| RV32IC-CPU | The pinned config declares `language_version="2005"` and `extra_flags=["--language","1364-2005"]`; translate that one dialect declaration once to Slang `--std 1364-2005 --single-unit` for the 34-file set. All 34 pinned source bytes have no textual `include`, so the profile returns an empty include directory list: ORFS would split the otherwise unnecessary `RTL/Other Units` path at its space. | Direct ORFS-style read and hierarchy pass with the quoted filelist and zero include dirs in 0.696 seconds (log SHA-256 `e482a0a4e997553e8f4f83d68cbe0d0eb2ddff4b36d49f711fd3349ca9aef237`); a source Windows absolute `readmemh` path and unfinished structural check remain. |
| Aquila | The pinned config declares `language_version="2005"` and `synth_memory_images={"uartboot.mem":"hw/ip_repo/aquila/hdl/mem/uartboot.mem"}`. Use `--std 1364-2005 --single-unit`, then copy that exact 6,966-byte regular, nonsymlink image to `/work/uartboot.mem`. Its SHA-256 is `f6422c03ea25ee7a35eef88d26192504f32f4006bf26d42763bcadb06de203f7`. | A source-only ORFS-style read after staging has no missing-image error; it stops only at unsupported nonblocking design initialization in `distri_ram.v:77` (log SHA-256 `793a9f41fcb66ef21aa75e834bdaf7b55a75d2ef13df62ccc93b3df96e43eee3`). |

For Aquila, `image_staging` contains one mapping with `source`, `destination`, and `sha256` fields. The selector verifies the authored mapping and source image bytes before returning `selected`; the launcher copies it into the isolated `/work` root and rehashes the copy before Docker. No image is staged for the other two profiles. Input selection alone cannot close the ASIC job.

## One bounded ORFS replay per profile

Each replay rechecked the exact config and selected source bytes, copied the selected inputs into a fresh isolated root, used pinned ORFS/ASAP7 image `sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`, `make -j1`, a 12 GiB container limit and a 180-second cap. Before each launch the host had at least 12 GiB available memory and 4 GiB scratch; the concurrently running e603 container was below 8 GiB. The [compressed exact receipts](real-core-30-asic-input-reruns.json.gz), SHA-256 `647232956e0ed897b71a4912316ae5fb0ff191b047afd467e01ab399b95df586`, retain source order and hashes, profile, image pin, Makefile/filelist hashes, exact argv, preflight, overlap and output hashes.

| Core | Bounded result | First downstream boundary | Raw log SHA-256 |
| --- | --- | --- | --- |
| PipyV | Exit 2 in 1.469 s; no final synth report | `src/regfiles.v:36` mixed blocking/nonblocking assignment | `bcb1b80d0e63a7010390653d9692465770bac8cb7cd79cb4d8c8c308ce21017f` |
| RV32IC-CPU | Exit 124 at the 180.501 s cap; no final synth report | Source read and hierarchy passed; Yosys remained in `CHECK pass` without a reported error | `821528d9bb630c4d98090b138349341808a2833fb8b038118367991ea725b403` |
| Aquila | Exit 2 in 1.420 s; no final synth report | With `uartboot.mem` present, `distri_ram.v:77` unsupported nonblocking design initialization | `2e53fa051a8ff9e562f765ae780e5451a02dc99007b18b2e69072b7a7f233be4` |

These runs qualify the three input handoffs and classify their next boundary. None completed ASIC synthesis. No core source was changed, and no second attempt was made for any profile.
