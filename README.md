# str112-vta-zenith

**Set zenith and VTA on a phono cartridge from a WAV capture of the CBS STR-112 test record, with text reports that tell you what to adjust and by how much.**

[![CI](https://github.com/cport101/str112-vta-zenith/actions/workflows/ci.yml/badge.svg)](https://github.com/cport101/str112-vta-zenith/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Linux-lightgrey)

Play the STR-112 two-tone bands (200 or 400 Hz plus a 4 kHz carrier), capture them, and run:

```bash
str112 side_b.wav
```

You get a report that starts with the corrective procedure and then shows the evidence, laid out like the IMD readings REW gives on the same bands. Add `--actions-only` to see only the adjustments and the procedure.

The excerpt below is from the **synthetic demo** (`str112 --demo`), not from a real cartridge. The demo generates a Side B in software with known errors planted in it: zenith +0.80° and VTA θR + 1.50° = 18.00°. It shows that the analyser reads those errors back. Demo reports say this in their header.

```text
╔══════════════════════════════════════════════════════════════════════════════╗
║                          DIAGNOSIS · WHAT TO ADJUST                          ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  [ACTION] Zenith error +0.80° ± 0.02°  (HIGH)                                ║
║           → Rotate the cartridge 0.80° toe-in (front of the cartridge toward ║
║             the spindle), keeping the stylus tip on the same arc (overhang   ║
║             unchanged). Align by the stylus/cantilever, not the body edges.  ║
║  [ACTION] VTA 18.00° (error +1.50° ± 0.02° vs θR 16.5°)  (HIGH)              ║
║           → Lower the arm pivot (VTA tower) by 8.2 mm (0.183°/mm).           ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  CORRECTIVE PROCEDURE                                                        ║
║   1. Lift the arm and stop the platter before every mechanical adjustment.   ║
║   2. Rotate the cartridge 0.80° toe-in ...                                   ║
║   3. Lower the arm pivot (VTA tower) by 8.2 mm (0.183°/mm).                  ║
║   4. Re-check VTF and azimuth after moving the cartridge or the tower.       ║
║   5. Capture the same bands again (all 14 bands) and re-run this analysis.   ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

The complete reports are in [`examples/`](examples/), including one from a real capture (the JICO vertical +6 dB band).

---

## Contents

- [What it measures](#what-it-measures)
- [Install](#install)
- [Quick start](#quick-start)
- [Command-line reference](#command-line-reference)
- [Configuration file](#configuration-file)
- [Using it as a library](#using-it-as-a-library)
- [LLM-assisted calibration](#llm-assisted-calibration)
- [How it works](#how-it-works)
- [Reading the report](#reading-the-report)
- [What one capture can and cannot tell](#what-one-capture-can-and-cannot-tell)
- [Validation](#validation)
- [Project layout](#project-layout)
- [Credits and references](#credits-and-references)
- [License](#license)

## What it measures

| Quantity | From | How | Adjustment it drives |
|---|---|---|---|
| **Zenith error** (stylus twist in the horizontal plane) | Lateral bands, Group 1B, 89–138 mm | Measured horizontal tracking angle minus the arm's geometric tracking error at each band's radius, fitted as one constant angle | Rotate the cartridge toe-in or toe-out by the stated angle |
| **Overhang check** | The same lateral bands | Joint fit of zenith and overhang when the bands span ≥ 20 mm | Move the cartridge forward or back |
| **VTA** (effective vertical tracking angle) | Vertical bands, Group 2B | FM of the carrier by the low tone (US Patent 4,359,768) | Raise or lower the tower, in mm, for your arm length |
| **IMD**, REW-style | Every band | Sidebands d2L/d2H … d4L/d4H, RSS IMD %, split into **FM-IM** (angle) and **AM-IM** (tracing) | Shows which part an angle change can remove |
| **Mistracking onset** | Bands of rising level | IMD growth per 3 dB step and the H3 jump, per channel | VTF / anti-skate checks; which groove wall fails first |
| **Stylus/cantilever asymmetry** | Lateral bands | Left minus right horizontal angle (zenith is the same for both walls) | Inspect the stylus; zenith can only split the difference |

The output is text only: an ASCII report for the terminal, Markdown for your calibration notes, and JSON for scripts and archives.

## Install

Linux, Python 3.10 or newer.

```bash
sudo apt install libsndfile1           # soundfile's C library
git clone https://github.com/cport101/str112-vta-zenith.git
cd str112-vta-zenith
python3 -m venv .venv && . .venv/bin/activate
pip install -e .                        # or: pip install -e ".[dev]" for tests and ruff
str112 --self-test
```

Dependencies are `numpy`, `scipy` and `soundfile`. There's no plotting library.

## Quick start

```bash
# A whole side: bands are found and labelled from their content
str112 side_b.wav

# One file per band, labelled with @
str112 lat400_6.wav@lat400+6 lat200_9.wav@lat200+9 vert400_6.wav@vert400+6

# A single band
str112 band.wav --band lat400+9

# Captured through a RIAA phono stage instead of a flat/bypass output
str112 side_b.wav --eq riaa

# Your rig's settings from a config file (see below)
str112 side_b.wav --config ~/MISC/JSON/str112_rig.json

# Your own arm (default: Kuzma Stogi REF 313, 17.4°, 13 mm overhang)
str112 side_b.wav --arm-length 239 --alignment baerwald --arm-name "SME 309, Baerwald"

# Markdown and JSON into your calibration run folder
str112 side_b.wav --format md,json --tag zenith \
    --out-dir ~/MISC/JSON/calibration_runs/20261212T190000Z/analysis
```

Band labels are `lat` or `vert`, then `400` or `200`, then the level: `lat400+6`, `vert200+12`. Run `str112 --list-bands` for the table.

For capture settings, see [docs/CAPTURE.md](docs/CAPTURE.md).

## Command-line reference

| Option | Default | Meaning |
|---|---|---|
| `inputs …` | | Capture file(s). Append `@BAND` to label one. Without a label, bands are found by content. |
| `--band BAND` | | Band for every unlabelled input. |
| `--config FILE` | | JSON configuration (arm, cartridge, capture, output). Options given on the command line override it. |
| `--write-config FILE` | | Write the effective settings as a config file (`-` = stdout). Exits unless captures are given. |
| `--format LIST` | `ascii` | `ascii`, `md`, `json`, or a comma list such as `md,json`. |
| `--out-dir DIR` | | Write `<run>-str112-<tag>.{txt,md,json}` here. The ASCII report is still printed. |
| `--tag TEXT` | `vta-zenith` | Label in output file names. |
| `--run-id TEXT` | UTC time stamp | Run id in reports and file names. |
| `--quiet` | | Don't print to the terminal. |
| `--actions-only` | off | ASCII and Markdown show only the findings and the corrective procedure. JSON stays complete. Also `output.actions_only` in a config file. |
| `--eq flat\|riaa` | `flat` | `riaa` undoes RIAA equalisation (magnitude **and** phase) before analysis. |
| `--rpm` | `33.333` | Turntable speed. |
| `--swap-channels` / `--no-swap-channels` | off | The capture has L and R reversed. |
| `--hta-sign +1\|-1` | `+1` | Horizontal sign convention. Use `-1` if the polarity check says it's inverted. |
| `--theta-r-vertical` | `16.5` | The record's vertical recording angle θR (White & Gust 1979). |
| `--min-band-seconds` | `4` | Shortest run accepted as a band. |
| `--arm-length` | `313` | Effective length, mm. |
| `--offset` | `17.4` | Offset angle, degrees. |
| `--overhang` | `13` | Overhang, mm. |
| `--alignment` | | `baerwald`, `lofgren-b` or `stevenson`: computes offset and overhang from the arm length. |
| `--arm-name` | | Label for reports. |
| `--demo` | | Analyse a **synthetic** side generated in software, with planted errors (`--demo-zenith`, `--demo-vta-error`). No recording is involved, and the report says so. |
| `--self-test` | | Inject known errors into a synthetic side, check they're read back within 0.1°, and exit. |
| `--list-bands` | | Print the STR-112 band table and exit. |
| `--info` | | Print the version, credits (including the original script by Balle Clorin), references and licence, and exit. |

Exit codes: `0` success, `1` self-test failed, `2` bad arguments or no band found.

## Configuration file

Keep your rig's attributes in a JSON file instead of typing them on every run:

```json
{
  "schema": "str112-config/1",
  "arm": {
    "name": "Kuzma Stogi REF 313 VTA, Baerwald",
    "effective_length_mm": 313.0,
    "offset_deg": 17.4,
    "overhang_mm": 13.0
  },
  "cartridge": {
    "name": "Ortofon MC Anna Boron",
    "vtf_g": 2.64,
    "anti_skate": "7 mm",
    "vta_tower": "-1 mm (outer ring zeroed)",
    "phono_stage": "Plinius Koru, 66 dB, 100 ohm"
  },
  "capture": { "eq": "flat", "rpm": 33.333, "swap_channels": false, "hta_sign": 1 },
  "record": { "theta_r_vertical_deg": 16.5 },
  "analysis": { "min_band_seconds": 4.0 },
  "output": { "format": ["ascii", "md", "json"], "tag": "str112-zenith", "actions_only": false,
              "out_dir": "~/MISC/JSON/calibration_runs/current/analysis" }
}
```

```bash
str112 side_b.wav --config ~/MISC/JSON/str112_rig.json
str112 side_b.wav --config rig.json --overhang 13.5          # a command-line option wins
str112 --alignment baerwald --arm-length 239 --write-config rig.json   # start a file from options
str112 --config rig.json --write-config -                    # show what will be used
```

- **Every key is optional.** Settings apply in this order, and later ones win: built-in defaults, then the config file, then command-line options.
- **The arm can be given three ways** (use only one): `offset_deg` and `overhang_mm`; `"alignment": "baerwald" | "lofgren-b" | "stevenson"`; or `"null_radii_mm": [66, 121]`. The last two compute offset and overhang from `effective_length_mm`.
- **`cartridge` is free-form.** Any keys you like (name, stylus, VTF, anti-skate, tower setting, phono stage) are copied into the report header and the JSON, so every report records the set-up it was measured with.
- **Unknown sections or keys are rejected**, and errors name the file and line, so a typo like `offest_deg` can't be silently ignored.
- Examples: [`examples/config_kuzma313_anna.json`](examples/config_kuzma313_anna.json) and [`examples/config_alignment_example.json`](examples/config_alignment_example.json).

## Using it as a library

```python
from str112 import ArmGeometry, Options, analyse_captures, render_markdown
# or take everything from a config file:
#   from str112 import load_config; from str112.config import options_dict
#   cfg = load_config("rig.json"); arm, options = cfg.arm, Options(**options_dict(cfg))

arm = ArmGeometry(
    effective_length_mm=313.0,
    offset_deg=17.4,
    overhang_mm=13.0,
    name="Kuzma Stogi REF 313, Baerwald",
)
report = analyse_captures(
    [("side_b.wav", None)],  # (path, BandSpec or None)
    arm=arm,
    options=Options(eq="flat"),
    tag="zenith",
)

z = report.diagnosis.zenith
print(f"zenith {z.zenith_deg:+.2f}° ± {z.zenith_sigma_deg:.2f}°")
for step in report.diagnosis.procedure:
    print("-", step)

open("report.md", "w").write(render_markdown(report))
data = report.to_dict()  # same content as the JSON output
```

Lower-level pieces can be used on their own: `str112.identify.find_bands`, `str112.analysis.analyse_band`, `str112.diagnose.estimate_zenith`, `str112.geometry.ArmGeometry.tracking_error_deg` and the DSP blocks in `str112.dsp`. See [docs/API.md](docs/API.md).

## LLM-assisted calibration

`str112` is built to be driven by an LLM agent such as Claude Code. It runs from one command, its JSON has a fixed schema (`str112-vta-zenith/1`), and every finding already carries a status, an amount and a confidence, so the agent doesn't have to invent thresholds. Setting it up takes four steps:

1. **Describe the tool once**, in a file the agent always reads: `AGENTS.md` or `CLAUDE.md` in your calibration project (or `~/.claude/CLAUDE.md`), or a Claude Code skill.
2. **Pin the rig in a config file** (above), so the agent never guesses the arm geometry.
3. **Name the tool in the goal or task** as the measurement to run, with pass criteria written against JSON fields.
4. **Have the agent read the JSON**, not the ASCII. The ASCII and Markdown are for you.

**`AGENTS.md` / `CLAUDE.md` snippet:**

```markdown
## Tool: str112 (VTA and zenith from CBS STR-112 captures)
- Run as `str112` (venv in ~/ZIP/str112-vta-zenith/.venv). Check with `str112 --self-test`.
- Always pass `--config ~/MISC/JSON/str112_rig.json`; never type arm geometry by hand.
- Run: `str112 CAPTURE.wav --config RIG --format md,json --out-dir RUN/analysis --tag zenith`
  (captures through a RIAA stage need `--eq riaa`; label single bands as file.wav@lat400+6).
- Read RUN/analysis/<run>-str112-zenith.json (schema str112-vta-zenith/1, fields in docs/OUTPUT.md):
  diagnosis.findings[] (act on status ACTION in priority order), diagnosis.procedure[] (steps for
  the operator), diagnosis.zenith.zenith_deg (+ = toe-in), diagnosis.vta.tower_change_mm.
- Rules: fix priority-1 capture findings first; never act on LOW confidence without a repeat capture;
  one adjustment at a time, operator lifts the arm, then capture again; keep VTF in spec.
```

**A task in a `goal/` folder**, for example `goal/phase3_zenith.md`:

```markdown
# Phase 3: zenith
Resource: str112 (~/ZIP/str112-vta-zenith/README.md), rig config ~/MISC/JSON/str112_rig.json.
Record: CBS STR-112 side B, lateral bands lat400 +6…+15 and lat200 +6…+15.
Loop: capture → `str112 WAV --config RIG --format md,json --out-dir RUN/analysis --tag zenith-<n>`
      → fix capture findings → apply ONE zenith ACTION → repeat.
Done when: diagnosis.zenith.polarity_ok is true, |zenith_deg| ≤ 0.25 (or ≤ 2σ) on two captures in
a row, no overhang ACTION, and mean lateral fm_im_pct no higher than the previous iteration.
```

[docs/LLM.md](docs/LLM.md) has the rest: a ready-to-save Claude Code skill (`SKILL.md`), a function-calling tool definition and its Python wrapper, a machine-readable JSON task with acceptance checks on report fields, and how to use the reports in a claude.ai project.

## How it works

The full derivation is in [docs/METHOD.md](docs/METHOD.md). In short:

**1. Tracking angle from FM.** When the stylus meets the groove at the wrong angle, the low tone's displacement shifts the point where the carrier is read, which frequency-modulates the 4 kHz carrier at the low-tone rate. The in-phase FM deviation `F` gives the angle (patent col. 3–4, White & Gust Table 1):

```text
θP = arctan[ tan θR + C · R · F / V ]        C = 2π · rpm / (60 · f_carrier · cos θR)
```

with `R` the groove radius, `V` the band's peak velocity and `θR` the recording angle (16.5° vertical, 0° lateral). A 1° horizontal error on `lat400+6` gives about 8 Hz of deviation, or roughly 1 % of first-order IMD, which is easy to measure.

**2. Zenith from several radii.** On lateral bands the measured angle is the arm's geometric tracking error plus the zenith error. The arm's error is known from its geometry and changes sign across the record. Zenith is constant, so it's fitted as the offset:

```text
measured HTA(rᵢ) = g(rᵢ) + z
g(r) = asin((r² + L² − d²) / (2 L r)) − β        d = L − overhang
```

The same fit checks the sign convention: the measured angles must follow `g(r)` with slope ≈ +1. A negative slope means the capture polarity or the sign convention is inverted, and the report says so.

**3. IMD split.** Sidebands at `f_c ± n·f_low` are read from the spectrum, as REW does. The FM part (from the angle) and the AM part (from tracing) are measured separately by demodulating the carrier's frequency and amplitude against the low tone. Unequal d2L and d2H mean both are present.

**4. Diagnosis.** Thresholds turn estimates into ranked findings, `ACTION`, `CHECK` or `OK`, each with the amount, the evidence and a confidence. Those findings then become an ordered corrective procedure.

```text
analyse_captures(inputs):
    for each capture:
        audio = load(path); if eq == riaa: audio = inverse_riaa(audio)
        segments = [whole file] if labelled else find_bands(audio)
        for each segment:
            for L, R:
                f_low, f_c = detect tone frequencies
                F_in  = (π/2) · chopper(FM discriminator, square ref)        # tracking
                F_q   = (π/2) · chopper(FM discriminator, 90° square ref)    # tracing
                angle = arctan(tan θR + C·R·sign·F_in / V)
                m     = lock-in(AM envelope, low tone)                       # AM-IM
                sidebands d2L…d4H, IMD %, H2…H5
    zenith = WLS fit of (HTA − g(r)) over lateral bands  (+ overhang check)
    vta    = inverse-variance mean over vertical bands → tower mm = −err / (1/L rad)
    findings = capture → zenith/overhang/VTA → mistracking → stylus → IMD character
    procedure = ordered steps from the ACTION findings
    render ASCII / Markdown / JSON
```

## Reading the report

The ASCII and Markdown reports have the same sections, in this order:

1. **Diagnosis · what to adjust.** Each finding has a status (`ACTION`, `CHECK`, `OK`), a confidence (`HIGH`, `MEDIUM`, `LOW`), the action with its amount, and the evidence behind it.
2. **Corrective procedure.** The steps in the order to do them, ending with "capture again".
3. **Zenith · lateral bands.** For each band: radius, the arm's geometric error, the measured angle on L and R, the mean ± 1σ, the fit residual and IMD. Then the zenith result, the overhang check, the polarity check and the L−R difference.
4. **VTA · vertical bands.** For each band: VTA on L and R, error ± 1σ, confidence and IMD. Then the tower change in mm.
5. **IMD detail (REW-style).** Sidebands in dBc, IMD %, FM-IM and AM-IM, H2/H3 and THD.
6. **Measurement detail.** Detected frequencies (speed), tone-to-carrier ratio, in-phase and quadrature FM, SNR and band spans.
7. **What this run cannot tell.**

Sign conventions:

| Quantity | Positive means | Fix |
|---|---|---|
| Zenith `z` | Stylus needs more offset | Rotate toe-in (front toward the spindle) by `z` |
| Overhang error | Overhang too long | Move the cartridge back toward the pivot |
| VTA error | VTA steeper than θR | Lower the pivot by `error / (0.183°/mm)` on a 313 mm arm |

Field-by-field definitions, including every JSON key, are in [docs/OUTPUT.md](docs/OUTPUT.md).

## What one capture can and cannot tell

- **One lateral band can't separate zenith from overhang**, because both show up as a horizontal angle at one radius. The report labels that result `LOW` confidence. Capturing the eight lateral bands (89–138 mm) separates them.
- **A left/right difference on lateral bands isn't zenith.** Zenith affects both groove walls equally, so a difference points to the stylus being rotated on the cantilever, a coil asymmetry, or azimuth.
- **VTA is the effective vertical angle**: SRA, cantilever and arm together. It can't be split into those parts.
- **Absolute angles depend on the record's θR and band data.** Changes between runs are more reliable than absolute values, so the report suggests keeping a baseline when a VTA reading is outside any tower's range.
- **Toe-in versus toe-out is only right if the capture polarity is right.** With lateral bands on both sides of the outer null, the polarity check confirms it.
- **RIAA matters.** A capture through a RIAA stage must be run with `--eq riaa`, because RIAA shifts the low tone's phase (which biases the angle) and tilts d2L/d2H by about 1.5 dB.

## Validation

- **The demo and the self-test use synthetic signals, not recordings.** The 18.00° VTA in the demo is θR = 16.5° plus the planted 1.50° error. It isn't a cartridge measurement.
- `str112 --self-test` builds a synthetic side (all 14 bands, Kuzma 313 Baerwald geometry), injects zenith +0.80°, VTA error +1.50° and an L−R difference of 0.30°, and requires each to be read back within 0.10°. Typical errors are under 0.03°.
- `pytest` covers the geometry (nulls, Baerwald), the band parser, the angle/FM round trip, inverse RIAA, single-band readings, content-based band finding on a whole side, zenith/VTA/L−R recovery, polarity-inversion detection and report rendering.
- On a real capture (`examples/20261212T-JICO-*`, STR-112 vertical +6 dB, 96 kHz) the VTA readings of 24.15° L and 23.62° R agree with the original REV-23 analyzer (24.22° and 23.69°).

## Project layout

```text
src/str112/
  config.py     JSON configuration files (arm, cartridge, capture, output)
  bands.py      STR-112 band table (White & Gust 1979), band labels
  geometry.py   pivoted-arm tracking error, alignments, VTA lever
  dsp.py        patent signal chain, lock-in phasors, AM envelope, sidebands, inverse RIAA
  identify.py   content-based band finder for whole-side captures
  analysis.py   per-band, per-channel measurement
  diagnose.py   zenith/overhang fit, VTA, findings, corrective procedure
  session.py    load captures, run everything, SessionReport
  report.py     ASCII, Markdown and JSON renderers
  synth.py      synthetic captures with known errors
  cli.py        str112 command
docs/           METHOD, CAPTURE, OUTPUT, API, LLM
examples/       reports from a real capture and from the demo
tests/          pytest suite
```

## Credits and references

- **Original author: Balle Clorin ("ersol").** The signal chain and much of the DSP come from his VTA analyzer script, posted on Audio Science Review in May 2026: ["Script for intermodulation distortion testing of vinyl playback, setting VTA, zenith etc. by test record"](https://www.audiosciencereview.com/forum/index.php?threads/script-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496). This package is reworked from revision REV-23 of that script. It is a software version of **US Patent 4,359,768**, "Vertical tracking angle meter", by Abbagnaro and Gust (CBS Inc., 1982).
- Band velocities, radii and θR = 16.5° are from **White, J. V. and Gust, D. A. (1979)**, the CBS STR-112 calibration paper.
- The idea of setting zenith by minimising IMD across the record comes from J.R. Boisclair's WAM Engineering work (Wally Tools), discussed in [AnalogPlanet: "Stylus Zenith Angle"](https://www.analogplanet.com/content/stylus-zenith-angle-heretofore-neglected-set-parameter-considered).
- B. B. Bauer's tracking-error IMD analysis is the basis of the FM-IM/AM-IM interpretation.

## License

MIT. See [LICENSE](LICENSE).

The original code by Balle Clorin ("ersol") was published on [Audio Science Review](https://www.audiosciencereview.com/forum/index.php?threads/script-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496). **On 13 December 2026 the author gave permission to reuse it with attribution**, and said he had meant the original to be MIT-licensed too. This package credits him above and in [LICENSE](LICENSE).

ASR's stated policy also applies: code posted on the forum is free for public use, which the site's founder and administrator has described as MIT-style terms.
