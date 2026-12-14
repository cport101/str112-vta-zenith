# Method

This document explains what `str112` measures, why it works, and how each step is computed. Every section ends with the pseudo-code of the function that does the work.

## 1. The test bands

CBS STR-112 Side B carries two-tone bands. Each one is a low tone `f_low` (400 Hz or 200 Hz) plus a 4 kHz carrier at a lower level:

| Record group | Tracks | Modulation | Low tone | Levels | Radii | Measures |
|---|---|---|---|---|---|---|
| 2B | B2–B5 | lateral (L and R in phase) | 400 Hz | +6, +9, +12, +15 dB | 138, 135, 132, 128 mm | horizontal tracking angle → zenith |
| 3B | B7–B9 | vertical (L and R in antiphase) | 400 Hz | +6, +9, +12 dB | 114, 110, 105 mm | vertical tracking angle (VTA) |
| 4B | B10–B13 | lateral | 200 Hz | +6, +9, +12, +15 dB | 100, 97, 94, 89 mm | horizontal tracking angle → zenith |
| 5B (printed "3B") | B15–B17 | vertical | 200 Hz | +6, +9, +12 dB | 77, 72, 67 mm | VTA |

Band 1B (B1) is the 4 kHz carrier alone, and B6 and B14 are the +18 dB lateral tracks; `str112` does not analyse those three. The complete track map, with sources, is the folio in [`folio/`](../folio/README.md). Earlier versions of this document called the lateral bands "Group 1B" and the vertical bands "Group 2B"; those are not the record's group names.

The peak velocities `V` of the 400 Hz bands are from White & Gust (1979), Table 2. The 200 Hz values are constant-displacement estimates (half the 400 Hz value), as in REV-23. Run `str112 --list-bands` to see the table.

## 2. Why a tracking-angle error makes FM

The low tone moves the groove sideways (lateral) or up and down (vertical) by `x(t)`. If the stylus's axis of motion is tilted by an angle error `α` from the cutter's, the stylus reads the groove at a point shifted along the groove by `x(t)·tan α`. Along the groove, that shift is a time shift of `x(t)·tan α / v_g`, where `v_g = 2π R · rpm/60` is the groove speed. The carrier is therefore phase-modulated by the low tone, which is the same as frequency-modulating it with peak deviation:

```text
F = f_c · V · tan α / v_g
```

Rearranging, and allowing for a recording angle θR (patent col. 3–4, White & Gust Table 1):

```text
θP = arctan[ tan θR + C · R · F / V ]
C  = 2π · rpm / (60 · f_c · cos θR)        ≈ 9.1e-4 (vertical) / 8.73e-4 (lateral) at 4 kHz, 33⅓
```

`F` is the part of the deviation **in phase** with the low tone's velocity (tracking). The quadrature part comes from tracing distortion and doesn't depend on the angle.

The size of the effect: on `lat400+6` (R = 138 mm, V = 0.0563 m/s), 1° gives F ≈ 8 Hz, so β = F/f_low ≈ 0.02 and each first-order sideband is about 1 % of the carrier.

```text
angle_from_fm(F, R, V, θR, f_c, rpm):
    C = 2π·rpm / (60·f_c·cos θR)
    return atan(tan θR + C·R·F/V)
```

## 3. The signal chain (from REV-23 and the patent)

For each channel of a band:

| Patent block | DSP | Function |
|---|---|---|
| 44 | 2 kHz high-pass, notch at f_low | `carrier_band` |
| 46 + 48 | Hilbert transform → instantaneous frequency − f_c | `path_a` |
| 50 | low-pass at 2.5·f_low | `path_a` |
| 54 + 56 | low-pass, band-pass at f_low, sign() → square wave | `path_b` |
| 57 | Hilbert 90° shift (tracing mode) | `path_b(quadrature=True)` |
| 58 + 60 | multiply, low-pass at f_low/40, mean | `chopper_dc` |

Chopping a sinusoidal deviation `F·sin(ωt + φ)` with a ±1 square wave in phase with `sin ωt` and averaging gives `(2/π)·F·cos φ`. Multiplying by π/2 gives the in-phase deviation directly.

Tone frequencies are detected first (`detect_frequency`), because a 1 Hz offset between the real and nominal low tone would rotate the reference phase once a second.

```text
measure_fm(x):
    f_low  = detect_frequency(bandpass(x, f_low ± 15%), f_low)
    f_c    = detect_frequency(highpass(x, 3·f_low), 4000)
    dev    = lowpass(inst_freq(hilbert(notch(highpass(x, 2k), f_low))) − f_c, 2.5·f_low)
    sq     = sign(bandpass(lowpass(x, 3·f_low), f_low))
    F_in   = (π/2) · mean(lowpass(dev · sq, f_low/40)[¼:])
    F_quad = (π/2) · mean(lowpass(dev · sign(hilbert90(ref)), f_low/40)[¼:])
```

### Channel sign

Vertical modulation moves the two groove walls in opposite directions, so the left channel's low tone is inverted relative to its FM. The left channel's sign is therefore −1 (White & Gust Table 1). Lateral modulation moves both walls together, so both channels use `hta_sign` (+1 by default).

### Uncertainty

A lock-in (`relative_phasor`) correlates the band-passed deviation with `e^{−jωt}` over 1 s segments, rotates each segment's phasor by the low tone's phase, and averages the complex values. The standard error of that mean, `σ_F`, is turned into an angle uncertainty by evaluating `angle_from_fm` at `F ± σ_F`. A floor of 0.05° stands for systematic effects such as the record's cut and the band data.

## 4. IMD, REW-style, split into FM and AM

REW names the sidebands of a two-tone signal `d2L = f_c − f_low`, `d2H = f_c + f_low`, `d3L = f_c − 2f_low`, and so on. `sidebands()` reads them from a Hann-windowed FFT of the whole band, with parabolic peak interpolation, and reports:

```text
IMD % = 100 · sqrt( Σ_{n=1..3} (Lₙ² + Hₙ²) ) / carrier
```

Each first-order sideband is the sum of two parts:

- **FM part**, from the tracking angle: `J1(β)/J0(β)` with `β = F_in / f_low`. This is reported as **FM-IM %**.
- **AM part**, from tracing and other amplitude effects: the carrier envelope `a(t)/ā − 1` is lock-in demodulated at `f_low` to get the modulation index `m`. **AM-IM %** is `100 · m/2`.

When both are present, d2L and d2H differ: the AM and FM parts add on one side and partly cancel on the other. A difference over 1.5 dB with a large AM part is reported as a finding. Only the FM part responds to zenith or VTA, so a band whose IMD is mostly AM-IM won't improve much with angle changes.

```text
imd(x):
    spec       = |rfft(x · hann)|
    carrier    = peak(spec, f_c)
    sidebands  = peak(spec, f_c ± n·f_low) for n = 1..3
    IMD%       = 100 · rss(sidebands) / carrier
    FM-IM%     = 100 · J1(F_in/f_low) / J0(F_in/f_low)
    m          = |lockin(envelope(bandpass(carrier band)) / mean − 1, low tone)|
    AM-IM%     = 50 · m
```

## 5. Arm geometry

For a pivoted arm of effective length `L`, offset angle `β` and overhang `o` (so the pivot-to-spindle distance is `d = L − o`), the tracking error at groove radius `r` is:

```text
g(r) = asin( (r² + L² − d²) / (2 L r) ) − β
```

It is zero at the null radii, which satisfy `r1·r2 = L² − d²` and `r1 + r2 = 2 L sin β`. For the default Kuzma Stogi REF 313 (L = 313 mm, β = 17.4°, o = 13 mm) the nulls are 65.5 and 121.7 mm. Across the STR-112 lateral bands the error goes from −0.83° (89 mm) to +0.82° (138 mm).

A positive error means the stylus needs more offset. Rotating the cartridge front toward the spindle (toe-in) adds offset.

Raising the pivot by `h` mm tilts the arm by `h/L` radians, which is 0.183°/mm on a 313 mm arm.

```text
tracking_error_deg(r):  return degrees(asin((r² + L² − d²)/(2·L·r))) − β
geometry_from_nulls(L, r1, r2):  d = sqrt(L² − r1·r2); β = asin((r1 + r2)/(2L))
vta_deg_per_mm = degrees(1 / L)
```

## 6. Zenith

The stylus twisted in the horizontal plane by `z` changes the effective offset angle by `z`, which adds `z` to the tracking error at every radius. So on lateral bands:

```text
HTA(rᵢ) = g(rᵢ) + z + noise
```

`estimate_zenith` fits `z` by weighted least squares on `HTA − g`, with weights `1/σᵢ²`. When the scatter is larger than the σ values allow, the covariance is scaled by the reduced χ².

**Overhang check.** An overhang error `Δo` changes `g(r)` by `Δo · ∂g/∂o`, which varies with radius. With at least three bands spanning at least 20 mm, a second fit estimates `z` and `Δo` together. Over 89–138 mm, ∂g/∂o is nearly constant, so the two parameters are strongly correlated: the joint fit has a much larger σ on `z`. For that reason the primary zenith result takes the overhang as set with the protractor, and the joint fit is reported as a check. An overhang finding is raised only when `|Δo|` is over 0.5 mm and over 2σ.

**Polarity check.** With bands on both sides of the outer null, the fit `HTA = a + b · g(r)` must give `b ≈ +1`. A clearly negative `b` means the horizontal sign is inverted (capture polarity, or `--hta-sign`), and that finding is put first.

**L−R difference.** Zenith is the same for both groove walls. The inverse-variance mean of `HTA_L − HTA_R` over the lateral bands is reported. A significant difference (> 0.3° and > 2σ) points to the stylus mounted rotated on the cantilever or to a coil asymmetry.

```text
estimate_zenith(lateral bands, arm):
    y = HTA_mean(band) − g(r_band);  σ = band σ
    z, σ_z = wls(1, y, σ)                                       # primary
    if n ≥ 3 and span ≥ 20 mm:
        (z_j, Δo), cov = wls([1, ∂g/∂o(r)], y, σ)                # overhang check
    if n ≥ 2 and span ≥ 20 mm:
        b, σ_b = slope of wls([1, g(r)], HTA, σ); polarity_ok = not (b + 2σ_b < 0)
    lr = wmean(HTA_L − HTA_R)
```

## 7. VTA

`estimate_vta` takes the inverse-variance mean of the vertical bands' errors (each band's error is the mean of L and R). The tower change is `−error / vta_deg_per_mm`. When that is more than 10 mm, the reading is reported as `CHECK`, not `ACTION`. The cause is then a mismatch between the cartridge's built-in angle and θR, or a capture problem, rather than something to fix at the tower, and the advice is to keep the run as a baseline and step the tower in small increments while watching vertical FM-IM.

## 8. Mistracking

For each (modulation, tone) group, consecutive levels are compared per channel. Angle-driven IMD grows with velocity, so √2 per 3 dB is expected. Growth beyond twice that, or an H3 jump of more than 10 dB, marks the higher band as the onset of mistracking on that channel. On lateral bands, the right channel (outer groove wall) failing first usually means too little anti-skate. The left failing first usually means too much.

## 9. Finding bands by content

`find_bands` classifies 0.5 s blocks:

```text
for each block:
    a200, a400 = peak amplitudes at 200 and 400 Hz (both channels)
    tone       = the larger, if it beats the other by 10 dB, else None
    require both channels within 10 dB, and a carrier ≥ 30× the 1–6 kHz median floor
    modulation = lateral if |phase(R) − phase(L)| < 45°, vertical if > 135°
    level      = mean low-tone level, dBFS
join consecutive blocks with the same class and a level within 1.5 dB
drop runs shorter than 4 s; trim one block at each edge
per (modulation, tone): label = levels[round((level − quietest) / 3 dB)]
```

This avoids splitting on level gaps, which earlier tools did wrongly on in-track level dips. Labels assume the quietest band found is +6 dB. When a file holds only some of the bands, label them with `@BAND` instead.

## 10. Inverse RIAA

A capture made through a RIAA phono stage has the RIAA magnitude **and** phase applied. The phase at 400 Hz versus 4 kHz rotates the reference and biases the angle, and the magnitude tilt across `f_c ± f_low` makes d2L and d2H unequal by about 1.5 dB. `--eq riaa` applies the exact inverse, `(1 + sT1)(1 + sT3)/(1 + sT2)` with an extra pole at 0.45·fs, through the bilinear transform and causal filtering, so the phase is undone as well.

The analyzer can't always tell which kind of capture it has. If the FM sits far off the in-phase axis (quadrature FM above 70 % of in-phase FM), the report suggests checking the EQ setting.

## 11. Findings and procedure

`diagnose` orders findings as follows:

1. capture problems: clipping, wrong L/R phase for the band type, an inverted polarity check, FM off-axis;
2. zenith, overhang and VTA, as `ACTION` when larger than the tolerance (0.25°, 0.5 mm, 0.5°) and 2σ;
3. mistracking and stylus asymmetry (`CHECK`);
4. IMD character (`CHECK`).

Confidence is `HIGH` when σ is under half the tolerance, `MEDIUM` under the tolerance, and `LOW` otherwise. A zenith from a single band is always `LOW`.

`build_procedure` turns the `ACTION` findings into steps in the order they interact: lift the arm, set overhang, then zenith, then VTA, re-check VTF and azimuth, capture again, and stop once all results are within tolerance.

## 12. Zenith sweep

A single capture reads zenith from the FM of the carrier, and its accuracy depends on the band data (velocity, radius, θR) and on the capture polarity. A **sweep** adds deliberate, known changes: the cartridge is pivoted on one mounting screw while the other is moved a measured distance, captured at each position, and returned to its mark between steps. Because the change is known, the sweep measures its own scale, sign and repeatability, and it finds the IMD minimum without relying on the FM angle. `str112 --sweep` runs it; `src/str112/sweep.py` has the code.

### Mount geometry

Top view in the headshell, `x` forward (toward the stylus end), `y` toward the spindle:

```text
                 y (spindle side)
                 ↑
   inner screw ● (0, +s/2)
                 │                      ● stylus (a, 0)
                 │ ←── a ──→
   outer screw ● (0, −s/2)              → x (forward, away from the pivot)

   δ   movement at the moving screw (mm, along the slot)
   φ = atan(δ / s)                     cartridge rotation; toe-in (+) turns the front toward the spindle
   D = φ · (F_y, a)                    stylus displacement, F = fixed screw (F_y = +s/2 inner, −s/2 outer)
   u = (cos β, −sin β)                 pivot → stylus direction in this frame (β = offset angle)
   n = (sin β,  cos β)                 its normal
   ΔL = D · u = φ (F_y cos β − a sin β)              effective length = overhang change
   Δβ = φ − (D · n)/L = φ [1 − (F_y sin β + a cos β)/L]   offset change
```

With `s = 12.7 mm` (½-inch mount), a 0.1 mm step is `φ = 0.45°`. On the Kuzma 313 (β = 17.4°, L = 313 mm) with `a = 9.5 mm`:

| Fixed screw | Moving screw, toe-in | ΔL per 0.1 mm | Δβ / φ |
|---|---|---|---|
| inner (recommended) | outer screw forward | +0.025 mm | 0.965 |
| outer | inner screw back | −0.070 mm | 0.977 |

Each step is analysed with the arm at `L + ΔL` and overhang `+ ΔL` (the pivot-to-spindle distance does not change), so the overhang shift does not leak into the zenith reading. `a` only enters ΔL and a ~3 % scale term; measure it on your cartridge if you can (`--stylus-forward`).

### Screw moves for any zenith correction

The same frame gives the screw moves for a correction Δβ found by a single capture. A rotation θ about a point `P = (0, p)` on the screw line (`p` toward the inner screw) moves each screw along its slot by `−(F_y − p)·θ`, and gives:

```text
ΔL = θ (p cos β − a sin β)          overhang change
Δβ = θ [1 − (p sin β + a cos β)/L]  offset change   →  θ = Δβ / [1 − (p sin β + a cos β)/L]

p = a tan β     overhang-neutral (ΔL = 0): inner −(s/2 − a tan β)·θ, outer +(s/2 + a tan β)·θ
p = 0           equal moves ±(s/2)·θ:      ΔL = −a θ sin β
p = ±s/2        one screw fixed (the sweep model)
```

`CartridgeMount.screw_moves(Δβ, arm)` returns all three. The zenith finding gives the overhang-neutral moves and the one-screw-fixed alternative.

### FM fit

Toe-in by Δβ removes Δβ of needed toe-in, so each step's zenith reading is `z = c − Δβ`. A weighted line `z = c + m · Δβ` gives:

- `c`, the zenith at the mark;
- `m`, the **scale check**: −1 is expected. A positive slope means the in/out labels, the fixed screw or the capture polarity are wrong. A slope well away from −1 means the step was not what was intended, or the FM scale (band data, θR) is off; the fitted slope then corrects the result;
- the best setting `Δβ* = −c / m` (the model slope −1 is used when the fitted one is not determined to ±0.15).

The recommendation converts back: `φ* = Δβ* / (Δβ/φ)` and `δ* = s · tan φ*`, in mm at the moving screw, measured from the mark.

### IMD fit

To first order the AM and FM sidebands add in quadrature (`|A+F|² + |A−F|² = 2(A² + F²)`), so for each lateral band

```text
IMD_b² = AM_b² + κ_b² · HTA_b²        HTA_b = g_b + c − Δβ
```

is a parabola in Δβ with its minimum where `HTA_b = 0`, at `Δβ = g_b + c`. Subtracting the arm's geometric error `g_b` turns each band's IMD minimum into an independent zenith estimate. The small change of `g_b` from ΔL is included. These estimates are averaged and compared with the FM result.

**Why IMD alone is not enough.** The minimum of the *mean* IMD over the played bands sits at `c + mean(g_b)`, not at `c`. It sets the cartridge to cancel the arm's tracking error at those radii as well as the zenith error. With B2 (138 mm, g = +0.82°) and B10 (100 mm, g = −0.72°) on the Kuzma 313 Baerwald, that pulls the result by about 0.2° (0.04 mm), and by more with an unbalanced set of bands. The sweep report shows this uncorrected minimum for comparison.

### Drift and repeatability

With two or more `base` captures, zenith and IMD are corrected for drift by linear interpolation between neighbouring base captures (in capture order), referred to their mean. The spread of the base captures (1σ) is the repeatability of putting the cartridge back on its mark. A step should move zenith by at least three times that; otherwise the report asks for larger steps.

### Suggested sequence

```text
base → in δ → base2 → out δ → base3                 (5 captures, minimum)
      → in 2δ → base4 → out 2δ → base5              (9 captures, most accurate)
```

- Steps on both sides of the mark, so the fit interpolates instead of extrapolating, and IMD has three or more positions for its parabola.
- A base capture between every step, to measure repeatability and remove drift.
- δ = 0.1 mm to start; 0.2 mm if base and base2 differ by more than a third of a step.
- Tracks: B2–B5 and B10–B13 for the best result (the FM fit then also checks overhang and polarity), or B2 and B10 for a quick sweep.

Pseudo-code:

```text
analyse_sweep(steps, arm, mount):
    for each step (name, δ, files):
        φ, Δβ, ΔL = mount.step(δ, arm)
        report = analyse_captures(files, arm with L+ΔL, overhang+ΔL)
        z, σ = report zenith;  IMD_b = mean(L, R) per lateral band
    drift-correct z and IMD with the base captures
    FM:  WLS z = c + m·Δβ                    → Δβ* = −c/m
    IMD: per band  IMD_b² = p0 + p1·u + p2·u²  → u_b = −p1/(2 p2);  z_b = u_b − g_b
    toe* = Δβ* / (Δβ/φ);  δ* = s·tan(toe*)
    findings: sign, scale, repeatability vs step, range, FM vs IMD
```
