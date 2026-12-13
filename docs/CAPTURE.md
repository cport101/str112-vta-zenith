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

All analysed tracks are on **Side B**. Track numbers are the record's (B1 is the first band of Side B).

| Goal | Tracks to play | Band labels | Notes |
|---|---|---|---|
| **Zenith (best)** | B2–B5 and B10–B13 | lat400 +6…+15, lat200 +6…+15 | 89–138 mm, either side of the 121 mm null; separates zenith from overhang and confirms polarity |
| Zenith (quick) | B2 and B10 | lat400+6, lat200+6 | two radii, 38 mm apart |
| VTA | B7–B9 and B15–B17 | vert400 +6…+12, vert200 +6…+12 | the level steps also show mistracking |
| Everything | B1–B17 in one recording | found by content | start **before** B2 so the +6 dB bands are captured (see below) |

Skipped by `str112`: B1 (4 kHz carrier only), B6 and B14 (+18 dB lateral, not in the band table) and all of Side A. B1 is still useful in REW as a speed check (measured carrier ÷ 4000 Hz).

**Partial captures.** In a whole-side file the band finder labels levels upward from the quietest band of each group. If a capture starts at B3, then B3 is labelled +6 dB and every label in that group is one step low. When you record only part of a group, save one file per track and label it, for example `b3.wav@lat400+9`.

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

## A zenith sweep

When a single capture's zenith reading needs confirming, or to set zenith by measured steps instead of by eye, run a sweep. Print the plan for your mount with `str112 --sweep-plan` (add `--fixed-screw outer` or `--sweep-step 0.2` as needed). In short:

1. Mark the cartridge's position at both screws. The inner screw stays snug as the pivot; only the outer screw is loosened.
2. Capture the same tracks at every position: B2–B5 and B10–B13 (play B1 → B13), or B2 and B10 for a quick sweep.
3. Positions, named as you go: `base`, `in0.1`, `base2`, `out0.1`, `base3` (then `in0.2`, `base4`, `out0.2`, `base5` for the most accurate result). `in` is toe-in (front toward the spindle): with the inner screw fixed, the outer screw moves forward, away from the pivot.
4. Measure each step with a feeler gauge or shim against a stop. Tighten both screws and lift the arm before every move.

```bash
str112 --sweep base:s1.wav in0.1:s2.wav base2:s3.wav out0.1:s4.wav base3:s5.wav \
    --config ~/MISC/JSON/str112_rig.json --format md,json --out-dir RUN/analysis
```

Several files for one position are fine: give them the same step name, one after another (`base:b2.wav base:b10.wav`). The report gives the toe to set, in mm at the moving screw from the mark, and checks scale, sign, repeatability and the IMD minimum. See [METHOD.md §12](METHOD.md#12-zenith-sweep).

## A measurement session

1. Clean the record and the stylus. Let the cartridge warm up with a few minutes of play: the calibration reports showed IMD drifting about 0.9 points between cold and warm sessions.
2. Capture Side B, or at least the lateral bands, at your current settings. This is the baseline.
3. Run `str112`. Follow the corrective procedure in order: overhang, then zenith, then VTA.
4. After each change, capture the same bands again and compare with the baseline. Keep related readings within one session.
5. Stop when zenith is within ±0.25°, VTA within ±0.5° (or stable between runs), and lateral FM-IM no longer falls.

Always lift the arm before a mechanical adjustment, and keep VTF inside the cartridge's specified range (2.5–2.7 g for the MC Anna).
