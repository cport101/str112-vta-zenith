# Output formats

Every run produces the same content in three forms:

| Format | Option | File (with `--out-dir`) | Use |
|---|---|---|---|
| ASCII | `--format ascii` (default) | `<run>-str112-<tag>.txt` | terminal, 80 columns |
| Markdown | `--format md` | `<run>-str112-<tag>.md` | calibration notes, `md2pdf.py` |
| JSON | `--format json` | `<run>-str112-<tag>.json` | scripts, archives, comparison between runs |

`<run>` is `--run-id`, or the UTC time stamp `YYYYMMDDTHHMMSSZ`. The names sort in time order next to your other analysis files.

## Report sections

1. **Diagnosis · what to adjust**: findings, each with status, confidence, action and evidence.
2. **Corrective procedure**: ordered steps.
3. **Zenith · lateral bands**.
4. **VTA · vertical bands**.
5. **IMD detail (REW-style)**.
6. **Measurement detail** (ASCII) / **Data quality** (Markdown).
7. **What this run cannot tell**.

## Status and confidence

| Status | Meaning |
|---|---|
| `ACTION` | Larger than the tolerance and more than 2σ: adjust as stated. |
| `CHECK` | Something to look at; not a direct adjustment (capture issues, mistracking, stylus asymmetry, VTA outside tower range). |
| `OK` | Within tolerance: leave it. |

| Confidence | Meaning |
|---|---|
| `HIGH` | 1σ below half the tolerance |
| `MEDIUM` | 1σ below the tolerance |
| `LOW` | 1σ above the tolerance, or a zenith from a single band |

Tolerances: zenith 0.25°, overhang 0.5 mm, VTA 0.5°, L−R horizontal 0.3°.

## JSON schema `str112-vta-zenith/1`

```text
{
  "schema": "str112-vta-zenith/1",
  "tool", "version", "created_utc", "run_id", "tag",
  "arm": {effective_length_mm, offset_deg, overhang_mm, name, null_radii_mm, vta_deg_per_mm},
  "cartridge": {free-form attributes from the config file},
  "config_file": path or null,
  "synthetic": null, or {zenith_deg, vta_error_deg, theta_r_vertical_deg} for --demo runs,
  "options": {eq, rpm, swap_channels, hta_sign, theta_r_vertical_deg, min_band_seconds},
  "captures": [{path, sha256, sample_rate_hz, duration_s, channels, peak_dbfs,
                segments: [{start_s, end_s, modulation, tone_hz, level_dbfs, band, reason}]}],
  "bands": [BandResult],
  "diagnosis": {zenith, vta, findings: [Finding], procedure: [str], limits: [str]}
}
```

### BandResult

| Key | Unit | Meaning |
|---|---|---|
| `spec` | | `modulation`, `f_low`, `f_carrier`, `level`, `peak_vel`, `groove_radius_m`, `theta_r_deg`, `label` |
| `source`, `start_s`, `end_s` | s | where the band was analysed |
| `identified_by` | | `user` (from `@BAND`/`--band`) or `auto` |
| `channels.L`, `channels.R` | | ChannelResult |
| `lr_phase_deg` | ° | R low tone relative to L (≈0 lateral, ≈±180 vertical) |
| `lr_balance_db` | dB | L − R low-tone level |
| `angle_error_deg`, `angle_sigma_deg` | ° | inverse-variance mean of L and R, and its 1σ |
| `lr_angle_diff_deg` | ° | L − R angle |
| `geometric_error_deg` | ° | arm tracking error at this radius (lateral only) |
| `notes` | | data-quality notes |

### ChannelResult

| Key | Unit | Meaning |
|---|---|---|
| `f_low_hz`, `f_carrier_hz` | Hz | detected tone frequencies |
| `speed_error_pct` | % | from the low tone |
| `low_tone_dbfs`, `carrier_dbfs`, `tone_ratio_db` | dB | levels |
| `fm_inphase_hz` | Hz | signed tracking FM deviation (drives the angle) |
| `fm_quadrature_hz` | Hz | tracing FM deviation |
| `fm_sigma_hz` | Hz | standard error of the FM phasor |
| `angle_deg` | ° | playback angle θP (VTA for vertical, HTA for lateral) |
| `angle_error_deg`, `angle_sigma_deg` | ° | θP − θR and its 1σ |
| `confidence` | | HIGH < 0.15°, MEDIUM < 0.40°, else LOW |
| `sign_stability` | 0–1 | share of 2 s segments agreeing on the FM sign |
| `am_index_pct`, `am_phase_deg` | %, ° | AM modulation index and phase relative to the low tone |
| `fm_im_pct`, `am_im_pct` | % | first-order sideband explained by FM and by AM |
| `imd_pct` | % | RSS of sidebands n = 1–3 over the carrier |
| `sideband_asymmetry_db` | dB | d2L − d2H |
| `sidebands` | | list of `{name: d2L…d4H, order, side, freq_hz, pct, dbc}` |
| `harmonics_dbc` | dBc | `{2: H2, …, 5: H5}` of the low tone |
| `thd_pct` | % | from H2–H5 |
| `clipped` | bool | samples at full scale |

### diagnosis.zenith

| Key | Unit | Meaning |
|---|---|---|
| `n_bands`, `radius_span_mm` | | lateral bands used |
| `zenith_deg`, `zenith_sigma_deg` | ° | primary result (+ = rotate toe-in) |
| `zenith_joint_deg`, `zenith_joint_sigma_deg` | ° | zenith from the joint fit with overhang |
| `overhang_error_mm`, `overhang_sigma_mm` | mm | + = overhang too long |
| `slope_vs_geometry`, `slope_sigma`, `polarity_ok` | | polarity check |
| `residuals_deg` | ° | per band, after the primary fit |
| `lr_fm_diff_deg`, `lr_fm_diff_sigma_deg` | ° | L − R horizontal angle |
| `method` | | text |

### diagnosis.vta

`n_bands`, `theta_r_deg`, `vta_deg`, `error_deg`, `sigma_deg`, `tower_change_mm` (negative = lower the pivot), `deg_per_mm`, `lr_diff_deg`.

### diagnosis.zenith_screws

The zenith correction as headshell screw moves (empty when no zenith was measured). Distances are along the slots: `+` is forward (away from the arm pivot) and `−` is back.

- `delta_beta_deg`: the correction (the zenith reading).
- `neutral_pivot_mm`: `a·tan β`, measured from the screws' midpoint toward the inner screw.
- `overhang_neutral`, `equal`, `one_fixed` (plus `fixed_screw`) and `per_0p1_deg`: each has `rotation_deg` (body rotation), `inner_mm`, `outer_mm` and `overhang_change_mm`.

The sweep's `recommendation.screws` has the same layout.

### Finding

`priority` (1 first), `area` (`capture`, `zenith`, `overhang`, `vta`, `tracking`, `stylus`, `imd`), `status`, `title`, `action`, `evidence`, `confidence`.

## JSON schema `str112-sweep/1` (`--sweep`)

| Key | Meaning |
|---|---|
| `mount` | `screw_spacing_mm`, `fixed_screw`, `moving_screw`, `stylus_forward_mm`, `beta_per_toe` (Δβ per degree of rotation). |
| `points[]` | One per position, in capture order: `name`, `toe_mm` (+ = toe-in), `toe_deg` (φ), `delta_beta_deg` (offset change), `delta_length_mm` (overhang change), `zenith_deg`, `zenith_sigma_deg`, `zenith_corr_deg` (drift-corrected), `imd_pct` and `fm_im_pct` (mean over lateral bands and channels), `imd_corr_pct`, `bands` (per band: `imd_pct`, `fm_im_pct`, `hta_deg`, `geo_deg`, `radius_mm`), `files`, `n_lateral`. |
| `baseline` | `n` base captures, `zenith_spread_deg` and `imd_spread_pct` (1σ), `zenith_drift_deg` (last − first base). |
| `fm_fit` | `baseline_zenith_deg` (zenith at the mark) ± `baseline_sigma_deg`, `slope` ± `slope_sigma` (expect −1), `used_slope`, `best_delta_beta_deg` ± `best_sigma_deg`, `method`. |
| `imd_fit` | `per_band` (`minimum_delta_beta_deg`, `sigma_deg`, `geometric_error_deg`, `zenith_deg`), `zenith_deg` ± `zenith_sigma_deg`, `raw_minimum_deg` (uncorrected minimum of mean IMD), `note`. `null` when IMD could not be fitted. |
| `recommendation` | `toe_mm` ± `toe_mm_sigma` (at the moving screw, from the mark; + = toe-in), `toe_deg`, `delta_beta_deg`, `overhang_change_mm`, `action` (true when ≥ 0.25°), `text`. |
| `findings[]`, `procedure[]` | As in the main report. Areas: `capture`, `sign`, `scale`, `repeatability`, `range`, `imd`, `zenith`. |
| `plan[]` | The suggested positioning sequence for this mount. |
| `steps[]` | The full `str112-vta-zenith/1` report of every position. |

## Comparing runs

```python
import json, glob

for path in sorted(glob.glob("analysis/*-str112-*.json")):
    d = json.load(open(path))
    z, v = d["diagnosis"]["zenith"], d["diagnosis"]["vta"]
    print(d["run_id"], z["zenith_deg"], v["error_deg"])
```
