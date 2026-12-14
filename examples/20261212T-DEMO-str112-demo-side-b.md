# CBS STR-112 VTA and zenith report

| | |
|---|---|
| Run ID | `20261212T-DEMO` |
| Created | 2026-12-14T22:43:13Z |
| Tool | str112-vta-zenith 1.6.0 |
| Arm | Kuzma Stogi REF 313, Baerwald (66/121 mm): L 313.0 mm, offset 17.40°, overhang 13.00 mm, nulls 65.5/121.7 mm |
| Capture EQ / speed | flat / 33.333 rpm |
| Bands | lat400+6 lat400+9 lat400+12 lat400+15 lat200+6 lat200+9 lat200+12 lat200+15 vert400+6 vert400+9 vert400+12 vert200+6 vert200+9 vert200+12 |

> **SYNTHETIC TEST SIGNAL (--demo): generated in software, not a recording. Planted errors: zenith +0.80°, VTA error +1.50° (so VTA reads θR + error = 18.00°). The numbers show the analyser recovering known errors, not a real cartridge.**

## 1. Summary

- **Zenith error +0.80° ± 0.02°** (HIGH). Rotate the cartridge 0.80° toe-in (front of the cartridge toward the spindle). At the headshell screws, keeping overhang unchanged: move the inner (spindle-side) screw 0.05 mm back and the outer screw 0.13 mm forward (forward = away from the arm pivot; per 0.1°: 0.006 mm and 0.017 mm). Or, pivoting on the inner screw as in --sweep: move the outer screw 0.18 mm forward; overhang then changes by +0.05 mm. Align by the stylus/cantilever, not the body edges.
- **VTA 18.00° (error +1.50° ± 0.02° vs θR 16.5°)** (HIGH). Lower the arm pivot (VTA tower) by 8.2 mm (0.183°/mm).

## 2. Corrective procedure

1. Lift the arm and stop the platter before every mechanical adjustment.
2. Rotate the cartridge 0.80° toe-in (front of the cartridge toward the spindle). At the headshell screws, keeping overhang unchanged: move the inner (spindle-side) screw 0.05 mm back and the outer screw 0.13 mm forward (forward = away from the arm pivot; per 0.1°: 0.006 mm and 0.017 mm). Or, pivoting on the inner screw as in --sweep: move the outer screw 0.18 mm forward; overhang then changes by +0.05 mm. Align by the stylus/cantilever, not the body edges.
3. Lower the arm pivot (VTA tower) by 8.2 mm (0.183°/mm).
4. Re-check VTF and azimuth after moving the cartridge or the tower.
5. Capture the same bands again (all 14 bands) and re-run this analysis.
6. Stop when zenith is within ±0.25°, VTA within ±0.5° (or stable between runs) and lateral IMD no longer falls.

## 3. Findings

| # | Status | Area | Finding | Action | Evidence | Confidence |
|---|---|---|---|---|---|---|
| 1 | ACTION | zenith | Zenith error +0.80° ± 0.02° | Rotate the cartridge 0.80° toe-in (front of the cartridge toward the spindle). At the headshell screws, keeping overhang unchanged: move the inner (spindle-side) screw 0.05 mm back and the outer screw 0.13 mm forward (forward = away from the arm pivot; per 0.1°: 0.006 mm and 0.017 mm). Or, pivoting on the inner screw as in --sweep: move the outer screw 0.18 mm forward; overhang then changes by +0.05 mm. Align by the stylus/cantilever, not the body edges. | 8 lateral band(s) over 49 mm; zenith only (overhang taken as set); overhang check by joint fit. | HIGH |
| 2 | ACTION | vta | VTA 18.00° (error +1.50° ± 0.02° vs θR 16.5°) | Lower the arm pivot (VTA tower) by 8.2 mm (0.183°/mm). | 6 vertical band(s); L−R -0.00°. | HIGH |

## 4. Zenith: lateral bands

| Band | Radius (mm) | Arm error (°) | HTA L (°) | HTA R (°) | Mean ± σ (°) | Residual (°) | IMD L / R (%) |
|---|---|---|---|---|---|---|---|
| lat400+6 | 138 | +0.82 | +1.62 | +1.62 | +1.62 ± 0.05 | -0.00 | 2.44 / 2.44 |
| lat400+9 | 135 | +0.66 | +1.45 | +1.45 | +1.45 ± 0.05 | -0.00 | 3.12 / 3.12 |
| lat400+12 | 132 | +0.50 | +1.29 | +1.29 | +1.29 ± 0.05 | -0.00 | 3.98 / 3.98 |
| lat400+15 | 128 | +0.29 | +1.09 | +1.09 | +1.09 ± 0.05 | -0.00 | 4.86 / 4.86 |
| lat200+6 | 100 | -0.72 | +0.08 | +0.08 | +0.08 ± 0.05 | +0.00 | 0.73 / 0.73 |
| lat200+9 | 97 | -0.77 | +0.03 | +0.03 | +0.03 ± 0.05 | +0.00 | 0.71 / 0.71 |
| lat200+12 | 94 | -0.81 | -0.01 | -0.01 | -0.01 ± 0.05 | +0.00 | 0.71 / 0.71 |
| lat200+15 | 89 | -0.83 | -0.03 | -0.03 | -0.03 ± 0.05 | +0.00 | 0.73 / 0.73 |

- **Zenith error:** +0.80° ± 0.02° (+ = rotate toe-in), zenith only (overhang taken as set); overhang check by joint fit.
- **Screw moves:** overhang-neutral: inner -0.049 mm, outer +0.134 mm; equal: ±0.091 mm (overhang -0.041 mm); inner fixed: outer +0.183 mm (overhang +0.046 mm). + = forward, away from the arm pivot.
- **Overhang check (joint fit):** +0.02 mm ± 0.20 mm; zenith in that fit +0.79° ± 0.11°.
- **Polarity check:** slope against arm geometry +1.00 ± 0.03 (consistent).
- **L−R horizontal angle:** +0.00° ± 0.00°.

## 5. VTA: vertical bands (θR = 16.5°)

| Band | Radius (mm) | VTA L (°) | VTA R (°) | Error ± σ (°) | IMD L / R (%) |
|---|---|---|---|---|---|
| vert400+6 | 114 | 18.00 | 18.00 | +1.50 ± 0.05 | 2.84 / 2.84 |
| vert400+9 | 110 | 18.00 | 18.00 | +1.50 ± 0.05 | 4.10 / 4.10 |
| vert400+12 | 105 | 18.00 | 18.00 | +1.50 ± 0.05 | 6.03 / 6.03 |
| vert200+6 | 77 | 18.00 | 18.00 | +1.50 ± 0.05 | 4.14 / 4.14 |
| vert200+9 | 72 | 18.00 | 18.00 | +1.50 ± 0.05 | 6.21 / 6.21 |
| vert200+12 | 67 | 18.00 | 18.00 | +1.50 ± 0.05 | 9.42 / 9.42 |

- **VTA:** 18.00°, error +1.50° ± 0.02°.
- **Tower change:** -8.2 mm at 0.183°/mm (negative = lower the pivot).
- **L−R VTA:** -0.00°.

## 6. IMD detail (REW-style)

Sidebands in dBc re carrier. IMD % is the root-sum-square of sidebands n = 1–3. FM-IM is the part explained by the tracking angle, AM-IM the tracing part.

| Band | Ch | IMD % | d2L | d2H | d3L | d3H | d4L | d4H | FM-IM % | AM-IM % | H2 dBc | H3 dBc | THD % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lat400+6 | L | 2.44 | -34.6 | -36.0 | -74.6 | -77.1 | -98.8 | -100.5 | 1.65 | 0.50 | -111.2 | -111.8 | 0.00 |
| lat400+6 | R | 2.44 | -34.6 | -36.0 | -74.9 | -77.5 | -99.3 | -99.4 | 1.65 | 0.50 | -112.5 | -112.9 | 0.00 |
| lat400+9 | L | 3.12 | -32.6 | -33.7 | -71.1 | -73.0 | -102.5 | -102.8 | 2.14 | 0.50 | -115.7 | -114.9 | 0.00 |
| lat400+9 | R | 3.12 | -32.6 | -33.7 | -71.0 | -72.8 | -102.2 | -99.3 | 2.14 | 0.50 | -116.1 | -113.4 | 0.00 |
| lat400+12 | L | 3.98 | -30.6 | -31.5 | -67.1 | -68.7 | -105.0 | -104.5 | 2.76 | 0.50 | -115.6 | -119.0 | 0.00 |
| lat400+12 | R | 3.98 | -30.6 | -31.5 | -67.0 | -68.7 | -105.3 | -104.2 | 2.76 | 0.50 | -118.3 | -116.1 | 0.00 |
| lat400+15 | L | 4.86 | -28.9 | -29.7 | -63.7 | -65.2 | -100.4 | -103.7 | 3.39 | 0.50 | -122.1 | -119.1 | 0.00 |
| lat400+15 | R | 4.86 | -28.9 | -29.7 | -63.7 | -65.1 | -106.1 | -105.8 | 3.39 | 0.50 | -119.8 | -121.3 | 0.00 |
| lat200+6 | L | 0.73 | -45.3 | -46.4 | -98.9 | -97.5 | -99.0 | -97.6 | 0.11 | 0.50 | -109.7 | -113.0 | 0.00 |
| lat200+6 | R | 0.73 | -45.3 | -46.4 | -98.9 | -98.8 | -98.9 | -98.1 | 0.11 | 0.50 | -111.9 | -111.9 | 0.00 |
| lat200+9 | L | 0.71 | -45.7 | -46.3 | -100.7 | -101.9 | -101.1 | -101.1 | 0.06 | 0.50 | -114.5 | -117.4 | 0.00 |
| lat200+9 | R | 0.71 | -45.7 | -46.3 | -102.6 | -101.4 | -102.0 | -101.7 | 0.06 | 0.50 | -115.9 | -114.0 | 0.00 |
| lat200+12 | L | 0.71 | -46.1 | -45.9 | -103.8 | -103.5 | -104.8 | -103.2 | 0.02 | 0.50 | -119.9 | -118.8 | 0.00 |
| lat200+12 | R | 0.71 | -46.1 | -45.9 | -105.0 | -105.1 | -105.2 | -104.2 | 0.02 | 0.50 | -119.2 | -118.5 | 0.00 |
| lat200+15 | L | 0.73 | -46.4 | -45.2 | -104.9 | -102.7 | -107.9 | -109.2 | 0.13 | 0.50 | -120.5 | -121.8 | 0.00 |
| lat200+15 | R | 0.73 | -46.4 | -45.2 | -102.7 | -101.5 | -107.9 | -105.8 | 0.13 | 0.50 | -122.4 | -119.7 | 0.00 |
| vert400+6 | L | 2.84 | -33.4 | -34.6 | -72.5 | -74.6 | -99.2 | -98.3 | 1.94 | 0.50 | -111.0 | -111.5 | 0.00 |
| vert400+6 | R | 2.84 | -33.4 | -34.6 | -72.5 | -75.0 | -99.2 | -98.9 | 1.94 | 0.50 | -110.6 | -109.9 | 0.00 |
| vert400+9 | L | 4.10 | -30.3 | -31.2 | -66.6 | -68.3 | -102.1 | -100.6 | 2.85 | 0.50 | -114.0 | -113.7 | 0.00 |
| vert400+9 | R | 4.10 | -30.3 | -31.2 | -66.5 | -68.2 | -102.1 | -100.7 | 2.85 | 0.50 | -114.7 | -114.7 | 0.00 |
| vert400+12 | L | 6.03 | -27.1 | -27.7 | -60.2 | -61.3 | -97.6 | -96.8 | 4.22 | 0.50 | -118.1 | -118.1 | 0.00 |
| vert400+12 | R | 6.03 | -27.1 | -27.7 | -60.1 | -61.4 | -96.6 | -98.3 | 4.22 | 0.50 | -114.4 | -118.7 | 0.00 |
| vert200+6 | L | 4.14 | -30.3 | -31.1 | -66.4 | -68.1 | -98.6 | -99.5 | 2.88 | 0.50 | -111.4 | -111.7 | 0.00 |
| vert200+6 | R | 4.14 | -30.3 | -31.1 | -66.4 | -68.1 | -97.7 | -97.1 | 2.88 | 0.50 | -113.6 | -111.4 | 0.00 |
| vert200+9 | L | 6.21 | -26.9 | -27.4 | -59.7 | -60.8 | -93.7 | -96.9 | 4.36 | 0.49 | -116.4 | -115.1 | 0.00 |
| vert200+9 | R | 6.21 | -26.9 | -27.4 | -59.7 | -60.8 | -97.2 | -97.8 | 4.36 | 0.49 | -112.6 | -114.3 | 0.00 |
| vert200+12 | L | 9.42 | -23.3 | -23.7 | -52.7 | -53.4 | -85.7 | -86.2 | 6.63 | 0.49 | -120.4 | -117.8 | 0.00 |
| vert200+12 | R | 9.42 | -23.3 | -23.7 | -52.7 | -53.4 | -86.0 | -86.2 | 6.63 | 0.49 | -117.1 | -118.6 | 0.00 |

## 7. Data quality

| Band | Source | Span (s) | Found by | L/R phase | Balance L−R | f_low L (Hz) | f_carrier L (Hz) | Speed | Conf L / R |
|---|---|---|---|---|---|---|---|---|---|
| lat400+6 | SYNTHETIC_demo_side_b.wav | 2.0–11.0 | auto | -0° | +0.00 dB | 400.00 | 4000.00 | +0.00 % | HIGH / HIGH |
| lat400+9 | SYNTHETIC_demo_side_b.wav | 13.5–22.5 | auto | -0° | -0.00 dB | 400.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| lat400+12 | SYNTHETIC_demo_side_b.wav | 25.0–34.0 | auto | +0° | -0.00 dB | 400.00 | 4000.00 | +0.00 % | HIGH / HIGH |
| lat400+15 | SYNTHETIC_demo_side_b.wav | 36.5–45.5 | auto | +0° | +0.00 dB | 400.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| lat200+6 | SYNTHETIC_demo_side_b.wav | 48.0–57.0 | auto | -0° | -0.00 dB | 200.00 | 4000.00 | +0.00 % | HIGH / HIGH |
| lat200+9 | SYNTHETIC_demo_side_b.wav | 59.5–68.5 | auto | -0° | -0.00 dB | 200.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| lat200+12 | SYNTHETIC_demo_side_b.wav | 71.0–80.0 | auto | +0° | +0.00 dB | 200.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| lat200+15 | SYNTHETIC_demo_side_b.wav | 82.5–91.5 | auto | +0° | -0.00 dB | 200.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert400+6 | SYNTHETIC_demo_side_b.wav | 94.0–103.0 | auto | +180° | +0.00 dB | 400.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert400+9 | SYNTHETIC_demo_side_b.wav | 105.5–114.5 | auto | +180° | -0.00 dB | 400.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert400+12 | SYNTHETIC_demo_side_b.wav | 117.0–126.0 | auto | +180° | -0.00 dB | 400.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert200+6 | SYNTHETIC_demo_side_b.wav | 128.5–137.5 | auto | -180° | +0.00 dB | 200.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert200+9 | SYNTHETIC_demo_side_b.wav | 140.0–149.0 | auto | +180° | -0.00 dB | 200.00 | 4000.00 | -0.00 % | HIGH / HIGH |
| vert200+12 | SYNTHETIC_demo_side_b.wav | 151.5–160.5 | auto | +180° | -0.00 dB | 200.00 | 4000.00 | +0.00 % | HIGH / HIGH |

## 8. Limits of this run

- Zenith and overhang both appear as a horizontal angle; they separate only with lateral bands at several radii.
- VTA is the effective vertical angle (SRA, cantilever and arm together); it cannot be split into its parts.
- Absolute angles depend on the record's θR and band data (White & Gust 1979); changes between runs are more reliable than absolute values.
- Toe-in/toe-out direction is only right if the capture polarity is right.
- L/R differences on lateral bands point to azimuth, stylus mounting or coil asymmetry, not to zenith.
