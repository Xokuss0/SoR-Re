# Build Size and Audio

This document covers the build-size reduction from 176 MB to 164.6 MB and the audio work behind part of
it. Journal entry: [`../OPTIM_LOG.md`](../OPTIM_LOG.md) (STEP 18 and related steps).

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

## Audio QA (30 Dec. 2026)

- `reports/audio-qa.json`: all 70 converted clips pass the automated checks — one source WAV each,
  complete PCM data chunk, non-silent signal, `.meta` at Vorbis quality 0.5, durations 2.0–21.0 s.
  A human listening pass (volume, loop points, cuts in game) is still listed as `not_done`.

## Mono runtime strip

- The Mono runtime (`MonoBleedingEdge/`) is stripped of unused components in the final build
  (`reports/unity-linux-binary-strip.json`).
- Policy since 30 Dec. 2026: each `.so` is stripped on a temporary copy and only replaced when
  that saves bytes. `libmono-native.so` shrinks 2,303,896 → 780,248 B; `libmonobdwgc-2.0.so` and
  `libMonoPosixHelper.so` are already stripped by Unity (0 B gain), so they keep their factory bytes
  and SHA (`libmonobdwgc-2.0.so` factory SHA `29207c00…`, ELF valid, 2003 exported symbols incl.
  `mono_jit_init`, launch passed).

## Remaining big items

Nothing else was removed without proof of use:

Study: `reports/build-size-study.json` (final Linux build, 30 Dec. 2026, 155.8 MiB of files):

| Item | Size | Share |
|---|---:|---:|
| `sharedassets0.resource` (audio + textures) | 56.3 MB | 36.2 % |
| `Managed/` (145 DLLs, incl. `Mirror.BouncyCastle.Cryptography.dll` 6.9 MB) | 44.2 MB | 28.4 % |
| `UnityPlayer.so` | 31.4 MB | 20.2 % |
| `data.unity3d` | 9.9 MB | 6.3 % |
| `MonoBleedingEdge/` (after strip) | 5.3 MB | 3.4 % |
| `StreamingAssets/` (37 IWC files) | 3.9 MB | 2.5 % |

No further safe removal was found without usage proof: the engine files are required, BouncyCastle is
referenced by Mirror, and `scripts/verify.py` checks the plugin hashes and allowed DLL names.

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — the build step that produces these artifacts.
- [`08-multiplatform-ports.md`](08-multiplatform-ports.md) — platforms still pending an audio-optimized rebuild.
- [`../OPTIM_LOG.md`](../OPTIM_LOG.md) — STEP 18 (audio + strip, measured numbers).
- [`../reports/audio-optimization.json`](../reports/audio-optimization.json),
  [`../reports/unity-linux-binary-strip.json`](../reports/unity-linux-binary-strip.json),
  [`../reports/unity-linux-binary-strip-measurement.json`](../reports/unity-linux-binary-strip-measurement.json)
