# CBS STR-112 VTA and zenith report

| | |
|---|---|
| Run ID | `20261212T-JICO` |
| Created | 2026-12-13T12:30:10Z |
| Tool | str112-vta-zenith 1.2.0 |
| Arm | Kuzma Stogi REF 313, Baerwald (66/121 mm): L 313.0 mm, offset 17.40°, overhang 13.00 mm, nulls 65.5/121.7 mm |
| Capture EQ / speed | flat / 33.333 rpm |
| Bands | vert400+6 |

## 1. Summary

- **VTA 23.87° (error +7.37° ± 0.21° vs θR 16.5°)** (HIGH). The reading implies lowering the pivot 40 mm, beyond any tower range (±10 mm). Do not chase it: either the cartridge's built-in angle differs from the record's θR = 16.5°, or the capture EQ/phase is off. Keep this run as the baseline and use small tower steps (lower first) to minimise vertical FM-IM between runs.

## 2. Corrective procedure

1. Lift the arm and stop the platter before every mechanical adjustment.
2. The reading implies lowering the pivot 40 mm, beyond any tower range (±10 mm). Do not chase it: either the cartridge's built-in angle differs from the record's θR = 16.5°, or the capture EQ/phase is off. Keep this run as the baseline and use small tower steps (lower first) to minimise vertical FM-IM between runs.
3. After each small tower step, capture the vertical bands again and keep the setting with the lowest vertical FM-IM.
4. To measure zenith, capture the lateral bands (400 Hz and 200 Hz, +6 to +12 dB: they span 89–138 mm and let zenith and overhang be separated).

## 3. Findings

| # | Status | Area | Finding | Action | Evidence | Confidence |
|---|---|---|---|---|---|---|
| 1 | CHECK | vta | VTA 23.87° (error +7.37° ± 0.21° vs θR 16.5°) | The reading implies lowering the pivot 40 mm, beyond any tower range (±10 mm). Do not chase it: either the cartridge's built-in angle differs from the record's θR = 16.5°, or the capture EQ/phase is off. Keep this run as the baseline and use small tower steps (lower first) to minimise vertical FM-IM between runs. | 1 vertical band(s); L−R +0.52°. | HIGH |

## 4. Zenith: lateral bands

No lateral bands in this run, so zenith was not estimated.

## 5. VTA: vertical bands (θR = 16.5°)

| Band | Radius (mm) | VTA L (°) | VTA R (°) | Error ± σ (°) | IMD L / R (%) |
|---|---|---|---|---|---|
| vert400+6 | 114 | 24.15 | 23.62 | +7.37 ± 0.21 | 13.98 / 13.03 |

- **VTA:** 23.87°, error +7.37° ± 0.21°.
- **Tower change:** -40.2 mm at 0.183°/mm (negative = lower the pivot).
- **L−R VTA:** +0.52°.

## 6. IMD detail (REW-style)

Sidebands in dBc re carrier. IMD % is the root-sum-square of sidebands n = 1–3. FM-IM is the part explained by the tracking angle, AM-IM the tracing part.

| Band | Ch | IMD % | d2L | d2H | d3L | d3H | d4L | d4H | FM-IM % | AM-IM % | H2 dBc | H3 dBc | THD % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| vert400+6 | L | 13.98 | -20.2 | -20.2 | -35.2 | -45.9 | -54.9 | -50.7 | 10.36 | 0.73 | -43.4 | -56.2 | 0.69 |
| vert400+6 | R | 13.03 | -21.1 | -20.4 | -39.1 | -47.0 | -51.0 | -57.5 | 9.61 | 0.73 | -41.9 | -55.7 | 0.82 |

## 7. Data quality

| Band | Source | Span (s) | Found by | L/R phase | Balance L−R | f_low L (Hz) | f_carrier L (Hz) | Speed | Conf L / R |
|---|---|---|---|---|---|---|---|---|---|
| vert400+6 | STR-112_JICO.wav | 0.5–27.5 | auto | -178° | +0.46 dB | 400.18 | 3959.83 | +0.04 % | MEDIUM / MEDIUM |

## 8. Limits of this run

- No lateral bands analysed: zenith cannot be estimated.
- Zenith and overhang both appear as a horizontal angle; they separate only with lateral bands at several radii.
- VTA is the effective vertical angle (SRA, cantilever and arm together); it cannot be split into its parts.
- Absolute angles depend on the record's θR and band data (White & Gust 1979); changes between runs are more reliable than absolute values.
- Toe-in/toe-out direction is only right if the capture polarity is right.
- L/R differences on lateral bands point to azimuth, stylus mounting or coil asymmetry, not to zenith.
