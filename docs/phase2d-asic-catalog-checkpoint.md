# Phase 2D selected ASIC catalog checkpoint

The [catalog generator](../scripts/phase2_asic_catalog.py) reconstructs one host-local Phase 1 selection from the pinned PicoRV32 ordinary ASIC plan. It accepts only plan digest `c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6`, job ID `29673318a9e241e4c311abd1f269f235c6bec8f9c766c19ee8d80990e8150eed`, and the selected ASAP7 target profile SHA-256 `018f28214d9b3d8c89085b0107790ac770d2c40600f38fd2ae657a7d9d320342`. Before writing a catalog, it reconstructs the complete final Phase 1 plan and requires byte-for-byte equality. Its selection pins the [ASIC platform manifest](../profiles/asic/picorv32_asap7_manifest.json) SHA-256 `fa90b47e2b80129e1821046b5a0bcf008a23acf6a963f02310325ef98a1dab0b` and [Phase 0 final-job receipt](phase0/artifacts/picorv32_asic_highmem_receipt.json) SHA-256 `a13febac2fc5390d049b7f216bcfba7cfbbdc13c07537a5a1242344a386a277a`; the service rejects byte drift before inspection.

On the prepared local checkouts, the following source-only commands produced catalog SHA-256 `aa65432add752b955126629f008b2a67120189ac236a144e566f656dae43e24d` and passed through the real Phase 2 CLI:

```sh
python -m scripts.phase2_asic_catalog \
  --plan /home/gabcro/.cache/processorci-perf/phase2-ordinary-run/plan.json \
  --output /home/gabcro/.cache/processorci-perf/phase2-ordinary-run/catalog.json
python -m scripts.phase1_cli \
  --catalog /home/gabcro/.cache/processorci-perf/phase2-ordinary-run/catalog.json \
  asic-inspect --target asap7-orfs-picorv32
python -m scripts.phase1_cli \
  --catalog /home/gabcro/.cache/processorci-perf/phase2-ordinary-run/catalog.json \
  asic-plan --target asap7-orfs-picorv32
```

Both CLI operations returned a supported inspection. The returned plan digest matched the pinned final plan, the requested clock bound to the source and SDC at 10 ps (0.01 ns), and the inspection retained `postrun_verification_required=true` for the generated `/work/rtl.f`. The CLI calls only inspected the installed image and local inputs; they did not launch synthesis. The catalog contains absolute checkout and state paths and must be regenerated for another prepared host. It does not qualify an ASIC result, macro binding, replay, or general target selection.

After adding the manifest and receipt hashes to the selected record, the
current checkout regenerated its host-local catalog with SHA-256
`21497cd891db02da54fc35570de1bb757cec9c245df5ba334bf5e0702dfd5a43`.
The real CLI `asic-plan` call passed again with the same plan digest; the
different catalog SHA reflects its new pinned fields and absolute paths.
