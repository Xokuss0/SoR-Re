# Build Size and Audio

This document covers the build-size reduction from 176 MB to 164.6 MB and the audio work behind part of
it. Journal entry: [`../OPTIM_LOG.md`](../OPTIM_LOG.md) (ÉTAPE 18 and related steps).

## Results

| Stage | Size |
|---|---|
| Before audio optimization | ~176 MB |
| After ADPCM→Vorbis conversion + Mono strip | 164.6 MB (164,604,641 bytes, December 29, 2026 build) |

Checks on the final build: launch proof passed, strip passed, no measurement-probe symbols
(`reports/unity-linux-binary-strip.json`, `reports/unity-linux-binary-strip-measurement.json`).

## Audio: ADPCM → Vorbis

- 70 audio clips converted from ADPCM to Vorbis via Unity import settings rewrite.
- Report: `reports/audio-optimization.json` (per-clip before/after sizes and totals).
- The `.meta` files for the converted clips are part of the staged project; Windows and Android builds
  produced before this conversion still need a rebuild with the new `.meta` files — see
  [`08-multiplatform-ports.md`](08-multiplatform-ports.md).

## Mono runtime strip

- The Mono runtime (`MonoBleedingEdge/`) is stripped of unused components in the final build
  (`reports/unity-linux-binary-strip.json`).

## Remaining big items

Nothing else was removed without proof of use:

| Item | Approx. size |
|---|---|
| `UnityPlayer.so` | ~33 MB |
| `Managed/` (145 DLLs, incl. BouncyCastle 7.2 MB) | ~45 MB |
| `data.unity3d` | ~10.4 MB |
| `MonoBleedingEdge/` (after strip) | ~5.6 MB |

Further size work would need per-file usage evidence, with the plugins and hashes verified by
`scripts/verify.py` (see [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md)).

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — the build step that produces these artifacts.
- [`08-multiplatform-ports.md`](08-multiplatform-ports.md) — platforms still pending an audio-optimized rebuild.
- [`../OPTIM_LOG.md`](../OPTIM_LOG.md) — ÉTAPE 18 (audio + strip, measured numbers).
- [`../reports/audio-optimization.json`](../reports/audio-optimization.json),
  [`../reports/unity-linux-binary-strip.json`](../reports/unity-linux-binary-strip.json),
  [`../reports/unity-linux-binary-strip-measurement.json`](../reports/unity-linux-binary-strip-measurement.json)
