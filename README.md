# str112-vta-zenith

**Set zenith and VTA on a phono cartridge from a WAV capture of the CBS STR-112 test record, with text reports that tell you what to adjust and by how much.**

[![CI](https://github.com/cport101/str112-vta-zenith/actions/workflows/ci.yml/badge.svg)](https://github.com/cport101/str112-vta-zenith/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Linux-lightgrey)

Play Side B of the STR-112, tracks B2–B17 (two-tone bands: 200 or 400 Hz plus a 4 kHz carrier), capture them, and run:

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
║             the spindle). At the headshell screws, keeping overhang          ║
║             unchanged: move the inner (spindle-side) screw 0.05 mm back and  ║
║             the outer screw 0.13 mm forward (forward = away from the arm     ║
║             pivot; per 0.1°: 0.006 mm and 0.017 mm). Or, pivoting on the     ║
║             inner screw as in --sweep: move the outer screw 0.18 mm forward; ║
║             overhang then changes by +0.05 mm. Align by the                  ║
║             stylus/cantilever, not the body edges.                           ║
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

Every zenith correction is also given as **moves of the two headshell screws along their slots**, in mm, using the `mount` settings (screw spacing 12.7 mm, stylus 9.5 mm ahead of the screws). See [Screw moves for a zenith correction](#screw-moves-for-a-zenith-correction).

The complete reports are in [`examples/`](examples/), including two from real captures: a whole Side B on the Kuzma 313 / MC Anna (`20261214T222944Z-KUZMA-*`) and the JICO vertical +6 dB band.

---

## Contents

- [What it measures](#what-it-measures)
- [Which tracks to play](#which-tracks-to-play)
- [Install](#install)
- [Quick start](#quick-start)
- [Zenith sweep](#zenith-sweep)
- [Command-line reference](#command-line-reference)
- [Configuration file](#configuration-file)
- [Using it as a library](#using-it-as-a-library)
- [LLM-assisted calibration](#llm-assisted-calibration)
- [How it works](#how-it-works)
- [Reading the report](#reading-the-report)
- [Screw moves for a zenith correction](#screw-moves-for-a-zenith-correction)
- [What one capture can and cannot tell](#what-one-capture-can-and-cannot-tell)
- [Validation](#validation)
- [Project layout](#project-layout)
- [Credits and references](#credits-and-references)
- [License](#license)

## What it measures

| Quantity | From | How | Adjustment it drives |
|---|---|---|---|
| **Zenith error** (stylus twist in the horizontal plane) | Lateral tracks B2–B5 and B10–B13, 89–138 mm | Measured horizontal tracking angle minus the arm's geometric tracking error at each band's radius, fitted as one constant angle | Rotate the cartridge toe-in or toe-out by the stated angle |
| **Zenith sweep** (`--sweep`) | The same lateral tracks, captured at known toe steps | Zenith readings and IMD fitted against the applied angle; scale, sign and repeatability measured | Toe to set, in mm at one mounting screw, from a marked position |
| **Overhang check** | The same lateral bands | Joint fit of zenith and overhang when the bands span ≥ 20 mm | Move the cartridge forward or back |
| **VTA** (effective vertical tracking angle) | Vertical tracks B7–B9 and B15–B17 | FM of the carrier by the low tone (US Patent 4,359,768) | Raise or lower the tower, in mm, for your arm length |
| **IMD**, REW-style | Every band | Sidebands d2L/d2H … d4L/d4H, RSS IMD %, split into **FM-IM** (angle) and **AM-IM** (tracing) | Shows which part an angle change can remove |
| **Mistracking onset** | Bands of rising level | IMD growth per 3 dB step and the H3 jump, per channel | VTF / anti-skate checks; which groove wall fails first |
| **Stylus/cantilever asymmetry** | Lateral tracks | Left minus right horizontal angle (zenith is the same for both walls) | Inspect the stylus; zenith can only split the difference |

The output is text only: an ASCII report for the terminal, Markdown for your calibration notes, and JSON for scripts and archives.

## Which tracks to play

Every track `str112` analyses is on **Side B** of the CBS STR-112. Track numbers below are the record's own (B1 is the first band of Side B, at the outer edge). The full track map, with the record's text, levels, radii and sources, is the information folio in [`folio/`](folio/README.md); this section is taken from it.

```text
 STR-112 Side B, outer edge → inner         ✔ analysed by str112   ✘ skipped
 ─────────────────────────────────────────────────────────────────────────────────────────
 B1   Band 1B   4 kHz carrier alone, −18 dB                    ✘  carrier level / speed check in REW
 B2   Group 2B  lateral 400 Hz +6 dB   138 mm  lat400+6        ✔  zenith · IMD
 B3             lateral 400 Hz +9 dB   135 mm  lat400+9        ✔  zenith · IMD
 B4             lateral 400 Hz +12 dB  132 mm  lat400+12       ✔  zenith · IMD
 B5             lateral 400 Hz +15 dB  128 mm  lat400+15       ✔  zenith · IMD · mistracking
 B6             lateral 400 Hz +18 dB      –   (lat400+18)     ✘  not in the band table
 B7   Group 3B  vertical 400 Hz +6 dB  114 mm  vert400+6       ✔  VTA · IMD
 B8             vertical 400 Hz +9 dB  110 mm  vert400+9       ✔  VTA · IMD
 B9             vertical 400 Hz +12 dB 105 mm  vert400+12      ✔  VTA · IMD · mistracking
 B10  Group 4B  lateral 200 Hz +6 dB   100 mm  lat200+6        ✔  zenith · IMD
 B11            lateral 200 Hz +9 dB    97 mm  lat200+9        ✔  zenith · IMD
 B12            lateral 200 Hz +12 dB   94 mm  lat200+12       ✔  zenith · IMD
 B13            lateral 200 Hz +15 dB   89 mm  lat200+15       ✔  zenith · IMD · mistracking
 B14            lateral 200 Hz +18 dB      –   (lat200+18)     ✘  not in the band table
 B15  "3B"*     vertical 200 Hz +6 dB   77 mm  vert200+6       ✔  VTA · IMD
 B16            vertical 200 Hz +9 dB   72 mm  vert200+9       ✔  VTA · IMD
 B17            vertical 200 Hz +12 dB  67 mm  vert200+12      ✔  VTA · IMD · mistracking
 ─────────────────────────────────────────────────────────────────────────────────────────
 * printed "Group 3B" a second time on the record; the folio calls it 5B.
```

**What to play for each job**

| Job | Tracks | Band labels | Why these |
|---|---|---|---|
| **Zenith, best** (with overhang and polarity checks) | B2, B3, B4, B5, B10, B11, B12, B13 | `lat400+6…+15`, `lat200+6…+15` | Eight radii from 138 to 89 mm, on both sides of the 121 mm null, separate zenith from overhang. |
| Zenith, quick | B2, B10 | `lat400+6`, `lat200+6` | Two radii 38 mm apart. Enough for zenith; too few for a reliable overhang check. |
| **VTA** | B7, B8, B9, B15, B16, B17 | `vert400+6…+12`, `vert200+6…+12` | Six vertical bands; the level steps also show mistracking. |
| Zenith sweep, per position | B2–B5 and B10–B13, or B2 and B10 | `lat…` (found by content) | Same tracks at every position; see [Zenith sweep](#zenith-sweep). |
| Everything in one go | B1 → B17 in one recording | found by content | Start the recording on B1 so every group begins at its +6 dB band. |
| IMD vs level up to +18 dB (outside `str112`) | B2–B6, B10–B14 | | REW or the envelope method; `str112` stops at +15 dB. |
| Carrier level, speed, noise floor (outside `str112`) | B1 | | Measured carrier ÷ 4000 Hz gives the speed error. |
| VTF / anti-skate, compliance, stylus ringing (outside `str112`) | Side A: A5–A12 (300 Hz tracking), A1–A4 and A13–A16 (square waves) | | See the folio's `procedures`. |

Let each track play for at least 4 s (8 s is better). Capture at 48 kHz or more, 16-bit or more, with the loudest band (B5) between −20 and −3 dBFS.

**Labelling.** A whole-side file needs no labels. If you record single tracks, label each file with its band so nothing is guessed:

```bash
str112 b2.wav@lat400+6 b3.wav@lat400+9 b4.wav@lat400+12 b5.wav@lat400+15 \
       b10.wav@lat200+6 b11.wav@lat200+9 b12.wav@lat200+12 b13.wav@lat200+15   # zenith
str112 b7.wav@vert400+6 b8.wav@vert400+9 b9.wav@vert400+12 \
       b15.wav@vert200+6 b16.wav@vert200+9 b17.wav@vert200+12                   # VTA
```

**Known differences between the folio and `str112`** (flagged, not changed in the band table):

- **B6 and B14 (+18 dB lateral) aren't in `str112`'s band table.** In a whole-side capture they are found and dropped as "level above table", so mistracking at the top lateral level isn't reported. Adding them needs their groove radius and velocity, which the CBS texts don't give.
- **Partial whole-group captures shift labels.** The band finder labels levels upward from the quietest band in each group. A recording that starts at B3 would call B3 "+6 dB". Start at B1, or label single-track files with `@`.
- **The record's θR.** The cover says the vertical cut is about 15°; CBS measured an effective 16.5° ± 1°, which is what `str112` uses (`--theta-r-vertical`).
- **Speed.** Neither CBS text states the speed; `str112` assumes 33⅓ rpm. Check the label, and use B1 to measure speed.

Check the folio against its schema and against `str112`'s band table at any time (CI runs this too):

```bash
python3 -I folio/validate_str112_folio.py folio/CBS-STR112-information-folio_rev1.json \
    folio/CBS-STR112-information-folio.schema.json src
# tracks 33, groups 9, str112 bands cross-checked 14
# ALL CHECKS PASSED
```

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
# A whole side (tracks B1–B17): bands are found and labelled from their content
str112 side_b.wav

# One file per track, labelled with @ (B2 = lat400+6, B11 = lat200+9, B7 = vert400+6)
str112 b2.wav@lat400+6 b11.wav@lat200+9 b7.wav@vert400+6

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

Band labels are `lat` or `vert`, then `400` or `200`, then the level: `lat400+6`, `vert200+12`. Run `str112 --list-bands` for the table, and see [Which tracks to play](#which-tracks-to-play) for the track each label belongs to.

For capture settings, see [docs/CAPTURE.md](docs/CAPTURE.md).

## Zenith sweep

A sweep sets zenith by measured steps. You pivot the cartridge on one mounting screw, move the other screw a known distance (0.1 mm by default), and capture at each position. Between steps you put the cartridge back on its mark. Because each change is known, `str112` can check the reading's scale, sign and repeatability. It also finds the IMD minimum independently of the FM angle, and gives the toe to set, in mm at the screw.

```text
        headshell, top view                     0.1 mm at the moving screw
   inner screw ●──┐  (fixed, pivot)             over 12.7 mm spacing
                  │        ● stylus             = 0.45° of toe
   outer screw ●──┘  (moved along its slot)     in  = front toward the spindle
                                                     = outer screw forward
```

**Suggested positioning sequence** (`str112 --sweep-plan` prints it for your mount and step size):

| # | Capture | Cartridge position | Why |
|---|---|---|---|
| 1 | `base` | on the mark | reference |
| 2 | `in0.1` | outer screw 0.1 mm forward (toe-in 0.45°) | first known step |
| 3 | `base2` | back on the mark | repeatability and drift |
| 4 | `out0.1` | outer screw 0.1 mm back (toe-out 0.45°) | step on the other side, so the fit interpolates |
| 5 | `base3` | back on the mark | drift over the whole sweep |
| 6–9 | `in0.2`, `base4`, `out0.2`, `base5` | ±0.2 mm, with a base between | optional: the most accurate result, and a better IMD parabola |

- **Tracks at every position (Side B):** B2–B5 and B10–B13 (play B1 → B13 in one go) for the best result, or **B2 and B10** for a quick sweep. Keep the tracks, level, VTF and VTA the same throughout.
- **Step size:** start at 0.1 mm. If `base` and `base2` differ by more than a third of a step (0.15°), the return to the mark is the limit: use 0.2 mm, or mark more precisely.
- **Mechanics:** keep the inner (spindle-side) screw snug as the pivot. That moves the stylus least: overhang changes by +0.03 mm per 0.1 mm step, against −0.07 mm with the outer screw fixed. Measure each step with a feeler gauge or shim against a stop. Tighten both screws and lift the arm before each move.

```bash
str112 --sweep base:s1.wav in0.1:s2.wav base2:s3.wav out0.1:s4.wav base3:s5.wav \
    --config ~/MISC/JSON/str112_rig.json --format md,json --out-dir RUN/analysis
# several files for one position: repeat the step name, e.g. base:b2.wav base:b10.wav
```

The report leads with the toe to set from the mark, for example:

```text
║  [ACTION] Set toe +0.14 mm from the mark (+0.62°)  (HIGH)                    ║
║           → From the marked position, pivot on the inner screw and move the  ║
║             outer screw forward (away from the arm pivot) by 0.14 mm (toe-in ║
║             0.62°). Overhang changes by +0.03 mm as a result.                ║
║  [OK]     IMD minimum agrees with the FM zenith  (MEDIUM)                    ║
║             FM +0.60°, IMD +0.60° ± 0.01° (geometry-corrected); uncorrected  ║
║             IMD minimum at Δβ +0.43°.                                        ║
```

(From `str112 --sweep-demo`, a **synthetic** sweep with zenith +0.60° planted at the mark. The full output is in [`examples/`](examples/).)

What the sweep checks, beyond a single capture:

- **Scale and sign.** The zenith reading should fall by 1° for each degree of toe-in. A slope near −1 confirms the measurement. A positive slope means the in/out labels, the fixed screw or the capture polarity are wrong. If the slope is well determined and differs from −1, the recommendation uses the fitted slope.
- **Repeatability and drift.** The spread of the base captures is how well the cartridge returns to its mark. Drift between them is removed by interpolation.
- **IMD minimum, corrected for the arm.** Each band's IMD² is a parabola with its minimum where that band's tracking angle is zero. Subtracting the arm's own tracking error at that radius gives a zenith estimate that is independent of the FM angle. **IMD alone would mislead:** the plain IMD minimum also cancels the arm's tracking error at the played radii. In the demo it lands at +0.43° instead of +0.60°.

The geometry and the fits are in [docs/METHOD.md §12](docs/METHOD.md#12-zenith-sweep). Configure the mount once in the config file:

```json
"mount": { "screw_spacing_mm": 12.7, "fixed_screw": "inner", "stylus_forward_mm": 9.5 }
```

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
| `--sweep` | | Inputs are `STEP:FILE[@BAND]`, with STEP `base`, `base2`, … `in0.1`, `out0.1` (mm at the moving screw; `in` = toe-in). Consecutive inputs with the same step are one position. Fits the best toe setting. |
| `--sweep-plan` | | Print the suggested positioning sequence and exit. `--sweep-step MM` sets the step (default 0.1). |
| `--screw-spacing` | `12.7` | Mounting screw spacing, mm. Also `mount.screw_spacing_mm`. |
| `--fixed-screw inner\|outer` | `inner` | The screw that stays put (pivot). `inner` is the spindle side. |
| `--stylus-forward` | `9.5` | Stylus tip ahead of the screw line, mm. Sets only the small overhang shift. |
| `--sweep-demo` | | Analyse a **synthetic** 5-step sweep (B2 and B10) with zenith `--demo-zenith` at the mark. |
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
  "mount": { "screw_spacing_mm": 12.7, "fixed_screw": "inner", "stylus_forward_mm": 9.5 },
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
- **`mount`** describes how the cartridge is pivoted for `--sweep` (screw spacing, which screw stays fixed, stylus distance ahead of the screws).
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

To find the tracks for a job from your own code (or an agent's), read the folio. It's plain JSON, so it needs nothing from `str112`:

```python
import json

folio = json.load(open("folio/CBS-STR112-information-folio_rev1.json"))
integ = folio["integrations"]["str112_vta_zenith"]
tracks = {t["track_id"]: t for t in folio["tracks"]}

for tid in integ["minimum_useful_sets"]["zenith_best"]:  # also: zenith_quick, vta
    t = tracks[tid]
    print(tid, t["str112"]["band_label"], t["groove_radius_mm"], "mm")
# B2 lat400+6 138 mm … B13 lat200+15 89 mm

label_to_track = integ["band_label_map"]  # "vert400+6" → "B7"
```

Each analysed band carries its label in `report.bands[i].spec.label` (`"band"` in the JSON), so `band_label_map` turns report rows back into record tracks.

Lower-level pieces can be used on their own: `str112.identify.find_bands`, `str112.analysis.analyse_band`, `str112.diagnose.estimate_zenith`, `str112.geometry.ArmGeometry.tracking_error_deg` and the DSP blocks in `str112.dsp`. See [docs/API.md](docs/API.md).

## LLM-assisted calibration

`str112` is built to be driven by an LLM agent such as Claude Code. It runs from one command, its JSON has a fixed schema (`str112-vta-zenith/1`), and every finding already carries a status, an amount and a confidence, so the agent doesn't have to invent thresholds. Setting it up takes four steps:

1. **Describe the tool once**, in a file the agent always reads: `AGENTS.md` or `CLAUDE.md` in your calibration project (or `~/.claude/CLAUDE.md`), or a Claude Code skill.
2. **Pin the rig in a config file** (above), so the agent never guesses the arm geometry.
   **Give it the folio** ([`folio/`](folio/README.md)) so it tells you exactly which tracks to play instead of guessing from the record's cover.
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
- Tracks (Side B, from folio/CBS-STR112-information-folio_rev1.json,
  integrations.str112_vta_zenith.minimum_useful_sets): zenith B2-B5 + B10-B13, quick zenith
  B2 + B10, VTA B7-B9 + B15-B17, whole side B1-B17. Tell the operator the track numbers.
  B1, B6, B14 and Side A are not analysed by str112.
- Zenith sweep: `str112 --sweep-plan` gives the operator's steps; run `str112 --sweep base:f1.wav
  in0.1:f2.wav base2:f3.wav out0.1:f4.wav base3:f5.wav --config RIG` and act on
  recommendation.toe_mm in the JSON (+ = toe-in, mm at the moving screw from the mark).
- Rules: fix priority-1 capture findings first; never act on LOW confidence without a repeat capture;
  one adjustment at a time, operator lifts the arm, then capture again; keep VTF in spec.
```

**A task in a `goal/` folder**, for example `goal/phase3_zenith.md`:

```markdown
# Phase 3: zenith
Resources: str112 (~/ZIP/str112-vta-zenith/README.md), the STR-112 folio
(~/ZIP/str112-vta-zenith/folio/), rig config ~/MISC/JSON/str112_rig.json.
Record: CBS STR-112 Side B, tracks B2–B5 and B10–B13 (lat400 +6…+15, lat200 +6…+15).
Track map: folio/CBS-STR112-information-folio_rev1.json.
Loop: play B2–B5, B10–B13 and capture → `str112 WAV --config RIG --format md,json --out-dir RUN/analysis --tag zenith-<n>`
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
| Zenith `z` | Stylus needs more offset | Rotate toe-in (front toward the spindle) by `z`: inner screw back, outer screw forward |
| Overhang error | Overhang too long | Move the cartridge back toward the pivot |
| VTA error | VTA steeper than θR | Lower the pivot by `error / (0.183°/mm)` on a 313 mm arm |

Field-by-field definitions, including every JSON key, are in [docs/OUTPUT.md](docs/OUTPUT.md).

## Screw moves for a zenith correction

Turning a cartridge by a fraction of a degree is hard to judge by eye. The screws are easier, because each one slides along its slot by a distance you can measure with a feeler gauge. So every zenith finding also gives the move for each screw. Distances are along the slot: **forward** means away from the arm pivot, toward the stylus end, and **back** means toward the pivot.

For toe-in (front toward the spindle), the inner (spindle-side) screw goes back and the outer screw goes forward. For toe-out, the directions reverse. On a ½-inch mount (12.7 mm), with the stylus 9.5 mm ahead of the screws, on the Kuzma 313:

| Way to turn it | Inner screw | Outer screw | Overhang | For +1.34° | Per 0.1° |
|---|---|---|---|---|---|
| **Overhang-neutral** (recommended) | back | forward | unchanged | inner 0.08 mm back, outer 0.23 mm forward | 0.006 mm / 0.017 mm |
| Equal moves | back | forward, same distance | −0.07 mm at 1.34° | 0.15 mm each | 0.011 mm each |
| One screw fixed (as in `--sweep`) | stays put | forward | +0.08 mm at 1.34° | outer 0.31 mm forward | 0.023 mm |

**Why the overhang-neutral moves are unequal.** The stylus sits about 9.5 mm ahead of the screws. Turning the body about the midpoint between the screws (equal moves) swings the stylus sideways by `a·θ`. Because the headshell is angled by the offset β, part of that swing (`−a·θ·sin β`) shortens the effective length, and so the overhang. Turning about a point `a·tan β` (3.0 mm) from the midpoint, toward the inner screw, keeps the stylus on its arc. The inner screw then moves `(s/2 − a·tan β)·θ` and the outer screw `(s/2 + a·tan β)·θ`.

**Scale.** The stylus's sideways shift also turns the arm line slightly. That's why the body turns about 3 % more than the zenith correction (1.38° for 1.34°), and the screw distances include it. The overhang changes are small next to the 0.5 mm overhang tolerance, but they add up over several corrections. The overhang-neutral moves avoid them.

Set your own mount in the config file (`"mount": {"screw_spacing_mm": 12.7, "fixed_screw": "inner", "stylus_forward_mm": 9.5}`), or with `--screw-spacing` and `--stylus-forward`. `stylus_forward_mm` is the distance from the line through the screws to the stylus tip; measure it on your cartridge if you can. All three variants are in the JSON under `diagnosis.zenith_screws`.

## What one capture can and cannot tell

- **A single capture can't check its own scale.** The zenith reading depends on the record's band data and on the capture polarity. A [zenith sweep](#zenith-sweep) adds known changes, so the scale, the sign and the repeatability are measured.
- **One lateral band can't separate zenith from overhang**, because both show up as a horizontal angle at one radius. The report labels that result `LOW` confidence. Capturing the eight lateral bands (89–138 mm) separates them.
- **A left/right difference on lateral bands isn't zenith.** Zenith affects both groove walls equally, so a difference points to the stylus being rotated on the cantilever, a coil asymmetry, or azimuth.
- **VTA is the effective vertical angle**: SRA, cantilever and arm together. It can't be split into those parts.
- **Absolute angles depend on the record's θR and band data.** Changes between runs are more reliable than absolute values, so the report suggests keeping a baseline when a VTA reading is outside any tower's range.
- **Toe-in versus toe-out is only right if the capture polarity is right.** With lateral bands on both sides of the outer null, the polarity check confirms it.
- **RIAA matters.** A capture through a RIAA stage must be run with `--eq riaa`, because RIAA shifts the low tone's phase (which biases the angle) and tilts d2L/d2H by about 1.5 dB.

## Validation

- **The demo and the self-test use synthetic signals, not recordings.** The 18.00° VTA in the demo is θR = 16.5° plus the planted 1.50° error. It isn't a cartridge measurement.
- `str112 --self-test` builds a synthetic side (all 14 bands, Kuzma 313 Baerwald geometry), injects zenith +0.80°, VTA error +1.50° and an L−R difference of 0.30°, and requires each to be read back within 0.10°. Typical errors are under 0.03°.
- `pytest` covers the geometry (nulls, Baerwald), the band parser, the angle/FM round trip, inverse RIAA, single-band readings, content-based band finding on a whole side, zenith/VTA/L−R recovery, polarity-inversion detection, report rendering, and synthetic zenith sweeps. The sweep tests cover inner and outer pivots, drift and mislabelled steps, and check that the recommended toe is recovered within 0.01 mm.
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
  sweep.py      zenith sweep: mount geometry, FM and IMD fits, positioning plan
  sweep_report.py  sweep reports in ASCII, Markdown and JSON
  session.py    load captures, run everything, SessionReport
  report.py     ASCII, Markdown and JSON renderers
  synth.py      synthetic captures with known errors
  cli.py        str112 command
docs/           METHOD, CAPTURE, OUTPUT, API, LLM
folio/          CBS STR-112 information folio (JSON), its schema and validator
examples/       reports from a real capture and from the demo
tests/          pytest suite
```

## Credits and references

- **Original author: Balle Clorin ("ersol").** The signal chain and much of the DSP come from his VTA analyzer script, posted on Audio Science Review in May 2026: ["Script for intermodulation distortion testing of vinyl playback, setting VTA, zenith etc. by test record"](https://www.audiosciencereview.com/forum/index.php?threads/script-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496). This package is reworked from revision REV-23 of that script. It is a software version of **US Patent 4,359,768**, "Vertical tracking angle meter", by Abbagnaro and Gust (CBS Inc., 1982).
- Band velocities, radii and θR = 16.5° are from **White and Gust (1979)**: "Measurement of FM Distortion in Phonographs", JAES 27(3), 121–133, and "Three FM Methods for Measuring Tracking Angles of Phono Pickups", JAES 27(4), 242–249.
- The track map and record data are from the CBS STR-112 cover and track list, collected with sources in [`folio/`](folio/README.md).
- The idea of setting zenith by minimising IMD across the record comes from J.R. Boisclair's WAM Engineering work (Wally Tools), discussed in [AnalogPlanet: "Stylus Zenith Angle"](https://www.analogplanet.com/content/stylus-zenith-angle-heretofore-neglected-set-parameter-considered).
- B. B. Bauer's tracking-error IMD analysis is the basis of the FM-IM/AM-IM interpretation.

## License

MIT. See [LICENSE](LICENSE).

The original code by Balle Clorin ("ersol") was published on [Audio Science Review](https://www.audiosciencereview.com/forum/index.php?threads/script-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496). **On 13 December 2026 the author gave permission to reuse it with attribution**, and said he had meant the original to be MIT-licensed too. This package credits him above and in [LICENSE](LICENSE).

ASR's stated policy also applies: code posted on the forum is free for public use, which the site's founder and administrator has described as MIT-style terms.
