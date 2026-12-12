# Capturing STR-112 for str112

## Signal chain

- **Preferred:** a flat or "bypass" output. That can be a phono stage with RIAA switched off, a head amp or SUT straight into the ADC, or a flat MC stage. Analyse with `--eq flat` (the default).
- **Through a RIAA phono stage:** that works too, but analyse with `--eq riaa`. The inverse filter undoes RIAA's magnitude and phase. A wrong EQ setting biases the angle readings and tilts d2L/d2H by about 1.5 dB.
- Keep L and R wired normally. If they're reversed, use `--swap-channels`. If one channel's polarity is inverted, the report flags the band because the L/R low-tone phase is wrong for its type.

## ADC settings

- 48 kHz or higher, 16-bit or better (24-bit preferred). The original JICO capture was 96 kHz/24-bit; an ART codec at 48 kHz/16-bit is enough.
- Peak level between −20 and −3 dBFS on the loudest band (lat400+15). The report flags clipping.
- Stereo WAV or FLAC. Anything libsndfile reads will work.

## What to capture

| Goal | Bands | Notes |
|---|---|---|
| **Zenith (best)** | all eight lateral bands: lat400 +6…+15 and lat200 +6…+15 | 89–138 mm, either side of the 121 mm null; separates zenith from overhang and confirms polarity |
| Zenith (quick) | lat400+6 and lat200+6 | two radii, about 40 mm apart |
| VTA | vert400 +6…+12, vert200 +6…+12 | the level steps also show mistracking |
| Everything | the whole of Side B in one recording | bands are found by content |

Let each band play for at least 8 s. The analyser trims about 0.5 s at each edge.

## Recording on Linux

With ALSA (as in the calibration runs, `CODEC [plughw:1,0]`):

```bash
arecord -D plughw:1,0 -f S24_3LE -r 96000 -c 2 side_b.wav     # Ctrl-C to stop
# or, for a 16-bit 48 kHz codec:
arecord -D plughw:1,0 -f S16_LE -r 48000 -c 2 side_b.wav
```

Then:

```bash
str112 side_b.wav --eq flat --format ascii,md,json \
    --out-dir ~/MISC/JSON/calibration_runs/$(date -u +%Y%m%dT%H%M%SZ)/analysis
```

If REW is recording, stop the RTA first so it doesn't hold the device. Re-select the ART input in REW after idle periods, because it can revert to "Default Device".

## A measurement session

1. Clean the record and the stylus. Let the cartridge warm up with a few minutes of play: the calibration reports showed IMD drifting about 0.9 points between cold and warm sessions.
2. Capture Side B, or at least the lateral bands, at your current settings. This is the baseline.
3. Run `str112`. Follow the corrective procedure in order: overhang, then zenith, then VTA.
4. After each change, capture the same bands again and compare with the baseline. Keep related readings within one session.
5. Stop when zenith is within ±0.25°, VTA within ±0.5° (or stable between runs), and lateral FM-IM no longer falls.

Always lift the arm before a mechanical adjustment, and keep VTF inside the cartridge's specified range (2.5–2.7 g for the MC Anna).
