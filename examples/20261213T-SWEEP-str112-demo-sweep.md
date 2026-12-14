# CBS STR-112 zenith sweep

| | |
|---|---|
| Run | 20261213T-SWEEP  (2026-12-14T22:43:18Z, str112-vta-zenith 1.6.0) |
| Arm | Kuzma Stogi REF 313, Baerwald (66/121 mm): L 313.0 mm, offset 17.40°, overhang 13.00 mm |
| Mount | screws 12.7 mm apart, inner fixed (pivot), outer moved; stylus 9.5 mm ahead of the screws; Δβ/φ = 0.965 |
| Capture EQ / speed | flat / 33.333 rpm |

> **SYNTHETIC SWEEP (--sweep-demo): generated in software, not a recording. Planted zenith at the mark +0.60°.**

## 1. What to adjust

- **[ACTION] Set toe +0.14 mm from the mark (+0.62°)** (HIGH). From the marked position, pivot on the inner screw and move the outer screw forward (away from the arm pivot) by 0.14 mm (toe-in 0.62°). Overhang changes by +0.03 mm as a result. To keep overhang unchanged instead, move the inner screw 0.04 mm back and the outer screw 0.10 mm forward. Baseline zenith +0.60° ± 0.02° (fitted slope); Δβ per degree of toe 0.965.
- **[OK] IMD minimum agrees with the FM zenith** (MEDIUM). No action. FM +0.60°, IMD +0.60° ± 0.01° (geometry-corrected); uncorrected IMD minimum at Δβ +0.43°.
- **[OK] Base captures repeat within 0.00°** (HIGH). No action. 3 base captures; largest step 0.44°; drift +0.00° first to last base.

## 2. Corrective procedure

1. Lift the arm and stop the platter before moving the cartridge.
2. From the marked position, pivot on the inner screw and move the outer screw forward (away from the arm pivot) by 0.14 mm (toe-in 0.62°). Overhang changes by +0.03 mm as a result. To keep overhang unchanged instead, move the inner screw 0.04 mm back and the outer screw 0.10 mm forward.
3. Tighten both screws, re-check VTF, then capture the same tracks once to confirm: zenith should read within ±0.25° (str112 CAPTURE.wav).

## 3. Sweep points

| # | Step | Toe mm | Δβ ° | ΔL mm | Zenith ° | Drift-corr ° | IMD % | FM-IM % | Bands |
|---|---|---|---|---|---|---|---|---|---|
| 1 | base | +0.00 | +0.00 | +0.000 | +0.60 ± 0.04 | +0.60 | 1.458 | 0.807 | 2 |
| 2 | in0.1 | +0.10 | +0.44 | +0.025 | +0.16 ± 0.04 | +0.16 | 1.445 | 0.886 | 2 |
| 3 | base2 | +0.00 | +0.00 | +0.000 | +0.60 ± 0.04 | +0.60 | 1.458 | 0.807 | 2 |
| 4 | out0.1 | -0.10 | -0.44 | -0.025 | +1.03 ± 0.04 | +1.03 | 1.844 | 1.153 | 2 |
| 5 | base3 | +0.00 | +0.00 | +0.000 | +0.60 ± 0.04 | +0.60 | 1.458 | 0.807 | 2 |

## 4. Fits

| | |
|---|---|
| Zenith at the mark (FM) | +0.60° ± 0.02° |
| Slope per applied degree | -0.998 ± 0.057 (expected −1); using fitted slope |
| Best Δβ / toe | +0.60° ± 0.04° → +0.14 mm ± 0.01 mm at the outer screw |
| Base repeatability | 3 captures, zenith spread 0.000°, IMD spread 0.000 %, drift +0.000° |
| Zenith from IMD minima | +0.60° ± 0.01° (each band's minimum minus its arm error) |
| lat400+6 | IMD minimum at Δβ +1.42°, arm error +0.82° → zenith +0.60° |
| lat200+6 | IMD minimum at Δβ -0.12°, arm error -0.72° → zenith +0.60° |
| Uncorrected IMD minimum | Δβ +0.43° (+0.10 mm). This is where IMD alone would put the cartridge: it also offsets the arm's tracking error at the played radii. |

## 5. Suggested positioning sequence

1. Warm up the cartridge (a few minutes of play) and keep VTF, anti-skate, VTA and azimuth unchanged for the whole sweep.
2. Mark the cartridge's position at both screws (a fine pencil or scribe line on the headshell, or tape against each washer). The inner (pivot) screw stays snug for the whole sweep; only the outer screw is loosened, just enough to slide.
3. Tracks per capture, all Side B: B2–B5 and B10–B13 (play B1 → B13 in one recording) for the best result, or B2 and B10 for a quick sweep. Use the same tracks, level and settings for every capture.
4. Step size: start with 0.1 mm at the outer screw (= 0.45° on a 12.7 mm spacing). Measure it with a feeler gauge or shim against a stop, not by eye.
5. Sequence (name each capture with its step): base → in0.1 → base2 → out0.1 → base3. For the most accurate result continue with in0.2 → base4 → out0.2 → base5.
6. toe-in: move the outer screw forward (away from the arm pivot); toe-out: move the outer screw back (toward the pivot). Return to the mark for every base capture.
7. Tighten both screws to the same light torque and lift the arm before each move; lower it and capture only after the screws are tight.
8. If base and base2 differ by more than a third of one step (0.15°), the return to the mark is not repeatable enough: use 0.2 mm steps (or re-mark more precisely) and start again.
9. Run: str112 --sweep base:b1.wav in0.1:b2.wav base2:b3.wav out0.1:b4.wav base3:b5.wav --config RIG.json
10. Set the cartridge to the recommended position, then make one confirming capture: zenith should read within ±0.25°.
