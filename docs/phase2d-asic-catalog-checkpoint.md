# Phase 2D selected ASIC catalog checkpoint

The [catalog generator](../scripts/phase2_asic_catalog.py) reconstructs one host-local Phase 1 selection from the pinned PicoRV32 ordinary ASIC plan. It accepts only plan digest `c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6`, job ID `29673318a9e241e4c311abd1f269f235c6bec8f9c766c19ee8d80990e8150eed`, and the selected ASAP7 target profile SHA-256 `018f28214d9b3d8c89085b0107790ac770d2c40600f38fd2ae657a7d9d320342`. Before writing a catalog, it reconstructs the complete final Phase 1 plan and requires byte-for-byte equality. Its selection adds only the [ASIC platform manifest](../profiles/asic/picorv32_asap7_manifest.json) and [Phase 0 final-job receipt](phase0/artifacts/picorv32_asic_highmem_receipt.json) needed by `AsicService`.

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
