# Library API

`str112` is a normal Python package. The command line is a thin layer over these functions, and none of them print.

## Top level

```python
from str112 import (
    ArmGeometry,
    Options,
    BandSpec,
    SessionReport,
    analyse_captures,
    parse_band,
    band_spec,
    geometry_from_alignment,
    render_ascii,
    render_markdown,
    render_json,
)
```

### `analyse_captures(inputs, arm=None, options=None, tag="vta-zenith", run_id="") -> SessionReport`

Loads and analyses each `(path, BandSpec | None)` and returns the full report. Pass `None` as the band to find bands by content.

### `ArmGeometry(effective_length_mm=313.0, offset_deg=17.4, overhang_mm=13.0, name=...)`

- `tracking_error_deg(radius_m, overhang_mm=None)` gives the geometric tracking error.
- `d_error_d_overhang(radius_m)` gives its sensitivity to overhang, in degrees per mm.
- `null_radii_mm()` returns the two null radii.
- `vta_deg_per_mm` is the arm-angle change per mm of pivot height.
- `geometry_from_alignment(L, "baerwald" | "lofgren-b" | "stevenson")` and `geometry_from_nulls(L, r1, r2)` build a geometry for you.

### `Options(eq="flat", rpm=33.333, swap_channels=False, hta_sign=1.0, theta_r_vertical_deg=16.5, min_band_seconds=4.0)`

### `load_config(path) -> Config`

Reads and validates a `str112-config/1` file and raises `ConfigError` with the file name and reason. `Config` has `arm`, `cartridge`, the capture/record/analysis settings, `formats`, `out_dir`, `tag` and `source`. `str112.config.options_dict(cfg)` gives the keyword arguments for `Options`, and `dump_config(cfg)` gives the JSON text.

### `parse_band("lat400+9") -> BandSpec`, `band_spec("lateral", 400, "+9dB") -> BandSpec`

### `SessionReport`

Fields: `arm`, `options`, `captures`, `bands` (list of `BandResult`) and `diagnosis` (`Diagnosis`: `zenith`, `vta`, `findings`, `procedure`, `limits`). `to_dict()` returns the JSON content.

## Lower-level building blocks

| Module | Function | Purpose |
|---|---|---|
| `str112.session` | `load_capture(path, eq)` | read stereo audio, optionally undo RIAA |
| | `analyse_audio(audio, fs, arm, options, band=None)` | analyse an array you already have |
| `str112.identify` | `find_bands(audio, fs)` | content-based band finder → `Segment`s |
| `str112.analysis` | `analyse_band(audio, fs, spec, ...)` | both channels of one band → `BandResult` |
| | `analyse_channel(x, fs, spec, channel, ...)` | one channel → `ChannelResult` |
| `str112.diagnose` | `estimate_zenith(bands, arm)` | → `ZenithEstimate` |
| | `estimate_vta(bands, arm)` | → `VTAEstimate` |
| | `diagnose(bands, arm, notes, eq)` | → `Diagnosis` |
| `str112.dsp` | `path_a`, `path_b`, `chopper_dc` | patent signal chain |
| | `angle_from_fm`, `fm_from_angle` | the angle formula and its inverse |
| | `relative_phasor`, `am_envelope` | lock-in and AM demodulation |
| | `sidebands`, `harmonics` | REW-style spectral readings |
| | `inverse_riaa`, `riaa_gain_db` | RIAA handling |
| `str112.synth` | `band_audio`, `side_audio`, `SyntheticTruth` | synthetic captures with known errors |

## Adding the module to a phono analysis library

The package has no global state and no printing, so a wrapper can call it inside a larger capture workflow:

```python
from pathlib import Path
from str112 import Options, analyse_captures, load_config, render_json, render_markdown
from str112.config import options_dict


def run_str112(capture: Path, run_dir: Path, arm: ArmGeometry) -> dict:
    report = analyse_captures(
        [(str(capture), None)], arm, tag="str112-zenith", run_id=run_dir.name
    )
    out = run_dir / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{report.created_utc.replace('-', '').replace(':', '')}-str112-zenith"
    (out / f"{stem}.json").write_text(render_json(report))
    (out / f"{stem}.md").write_text(render_markdown(report))
    return report.to_dict()
```
