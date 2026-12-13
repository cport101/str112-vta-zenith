# Using str112 in LLM-assisted cartridge calibration

`str112` is built so an LLM agent (Claude Code or similar) can drive it: it runs from one command, it never needs a GUI, its JSON output has a fixed schema, and every finding carries a status, an amount and a confidence. This page shows how to tell an agent about the tool and how to make it part of a calibration goal or project.

The pattern is simple:

1. **Describe the tool once**, in a file the agent always reads (`AGENTS.md`, `CLAUDE.md`, or a skill).
2. **Give it the track map** (the STR-112 folio), so it names the exact tracks to play.
3. **Pin the set-up in a config file**, so the agent never guesses the arm geometry.
4. **Name it in the goal or task** as the measurement to run, with pass criteria in terms of its JSON fields.
5. **Have the agent read the JSON**, not the ASCII. The ASCII and Markdown are for you.

## 1. Tell the agent about the tool

### `AGENTS.md` / `CLAUDE.md` snippet

Put this in the project's `AGENTS.md` or `CLAUDE.md` (or in `~/.claude/CLAUDE.md` to use it in every project). Adjust the paths.

```markdown
## Tool: str112 (VTA and zenith from CBS STR-112 captures)

- Installed in ~/ZIP/str112-vta-zenith/.venv; run as `str112`. Check it works with `str112 --self-test`.
- Rig settings live in ~/MISC/JSON/str112_rig.json. Always pass `--config ~/MISC/JSON/str112_rig.json`.
  Never type the arm geometry by hand; if the rig changes, update the config file and say so.
- Input: a stereo WAV of STR-112 Side B (whole side, bands found by content) or one file
  per band labelled `file.wav@lat400+6`. Captures through a RIAA stage need `--eq riaa`.
- Tracks to play (all Side B; map in ~/ZIP/str112-vta-zenith/folio/CBS-STR112-information-folio_rev1.json,
  `integrations.str112_vta_zenith`): zenith B2-B5 + B10-B13; quick zenith B2 + B10;
  VTA B7-B9 + B15-B17; whole side B1-B17 (start on B1). Always give the operator track numbers.
  str112 does not analyse B1, B6, B14 or Side A.
- Zenith sweep: `str112 --sweep-plan` gives the positioning steps; run
  `str112 --sweep base:f1.wav in0.1:f2.wav base2:f3.wav out0.1:f4.wav base3:f5.wav --config RIG`
  and act on `recommendation.toe_mm` (+ = toe-in, mm at the moving screw from the mark).
- Run: `str112 CAPTURE.wav --config RIG.json --format md,json --out-dir RUN/analysis --tag zenith`
- Read the JSON (`RUN/analysis/<run>-str112-zenith.json`, schema `str112-vta-zenith/1`), not the ASCII:
  - `diagnosis.findings[]`: act on `status == "ACTION"` in `priority` order; report `CHECK`.
  - `diagnosis.procedure[]`: the steps to give the operator, in order.
  - `diagnosis.zenith.zenith_deg` (+ = rotate toe-in), `zenith_sigma_deg`, `polarity_ok`.
  - `diagnosis.vta.error_deg`, `tower_change_mm` (negative = lower the pivot).
- Rules: a capture problem (priority 1) comes before any adjustment. Never act on a LOW-confidence
  finding without a repeat capture. Ask the operator to lift the arm before every mechanical change.
  Keep VTF inside the cartridge's spec. One adjustment at a time, then capture again.
- Docs: ~/ZIP/str112-vta-zenith/docs/ (METHOD, OUTPUT for every JSON field, CAPTURE).
```

### A Claude Code skill

A skill loads only when it's relevant. Save as `~/.claude/skills/str112-calibration/SKILL.md`:

```markdown
---
name: str112-calibration
description: Measure and correct phono cartridge zenith and VTA from a CBS STR-112 capture with the str112 tool. Use when the user captures STR-112 bands, asks about zenith, VTA/SRA, tracking-angle IMD, or wants the next calibration adjustment.
---

1. Confirm the rig config exists (~/MISC/JSON/str112_rig.json). If not, write one with
   `str112 --arm-length L --offset B --overhang O --write-config ~/MISC/JSON/str112_rig.json`
   using values the operator confirms, and add a "cartridge" section.
2. Capture or locate the WAV. Ask whether it was flat or through RIAA (→ --eq riaa).
3. Run: str112 WAV --config RIG --format md,json --out-dir RUN/analysis --tag zenith --run-id RUN_ID
4. Parse the JSON. Report findings in priority order: capture issues, then zenith/overhang/VTA, then
   mistracking/stylus. Quote amount ± sigma and confidence.
5. Give the operator ONE adjustment from diagnosis.procedure, wait for "done", capture again, re-run.
6. Stop when zenith |z| ≤ 0.25° (or within 2σ), VTA within 0.5° or stable between runs, and lateral
   FM-IM no longer falls. Compare runs by reading the earlier JSON files in RUN/analysis.
7. Write a short Markdown summary (what changed, before/after numbers, files) next to the reports.
```

### As a tool definition (function calling)

If your agent framework takes tool definitions, wrap the CLI with this description. The agent then gets the JSON back as the tool result.

```json
{
  "name": "str112_analyse",
  "description": "Analyse a CBS STR-112 capture for zenith and VTA. Returns the str112-vta-zenith/1 JSON report: diagnosis.findings (status/action/amount/confidence), diagnosis.procedure (ordered steps), zenith and VTA estimates, per-band IMD.",
  "input_schema": {
    "type": "object",
    "properties": {
      "capture": {"type": "string", "description": "Path to a stereo WAV/FLAC; append @BAND (e.g. @lat400+6) to label a single band"},
      "config": {"type": "string", "description": "Path to the rig config JSON (str112-config/1)"},
      "eq": {"type": "string", "enum": ["flat", "riaa"]},
      "run_id": {"type": "string"}
    },
    "required": ["capture", "config"]
  }
}
```

The wrapper runs `str112 <capture> --config <config> --eq <eq> --run-id <run_id> --format json --quiet --out-dir <dir>` and returns the file's contents. In Python you can skip the CLI and call the library directly (see [API.md](API.md)):

```python
from str112 import analyse_captures, load_config, Options
from str112.config import options_dict


def str112_analyse(capture: str, config: str) -> dict:
    cfg = load_config(config)
    rep = analyse_captures(
        [(capture, None)],
        cfg.arm,
        Options(**options_dict(cfg)),
        cartridge=cfg.cartridge,
        config_file=cfg.source,
    )
    return rep.to_dict()
```

## 2. Give it the track map

The agent must tell you which tracks to play, and it shouldn't work that out from the record's cover. [`folio/CBS-STR112-information-folio_rev1.json`](../folio/README.md) is the reference: every STR-112 track with its group, level, radius and source text, and an `integrations.str112_vta_zenith` block written for this tool:

| Key | What the agent gets |
|---|---|
| `minimum_useful_sets.zenith_best` | `B2 B3 B4 B5 B10 B11 B12 B13` |
| `minimum_useful_sets.zenith_quick` | `B2 B10` |
| `minimum_useful_sets.vta` | `B7 B8 B9 B15 B16 B17` |
| `minimum_useful_sets.whole_side` | capture B1–B17 in one file |
| `band_label_map` | `lat400+6 → B2` … `vert200+12 → B17` (report band → record track) |
| `on_record_not_analysed` | B1, B6, B14 and Side A, with the reason |
| `capture_requirements` | band length, sample rate, bit depth, peak level, EQ |
| `known_mismatches` | the differences between the folio and `str112`, so the agent can warn about them |

Put the folio path in the agent's instructions or attach the file to a claude.ai project, and ask it to name track numbers ("play B7 to B9") whenever it asks for a capture.

## 3. Pin the set-up in a config file

The agent should read the rig from a file, never from memory. Start from [`examples/config_kuzma313_anna.json`](../examples/config_kuzma313_anna.json) and see [Configuration file](../README.md#configuration-file) in the README. The `cartridge` section is free-form. It's copied into every report, so each JSON file records the VTF, anti-skate and tower setting it was measured with. Update it when the agent or you change something.

## 4. Put it in a goal or project

### As a task in a `goal/` folder

A calibration goal can name `str112` as the measurement for the zenith and VTA phases. For example, `goal/phase3_zenith.md`:

```markdown
# Phase 3: zenith (and overhang check)

**Resource:** `str112` (docs: ~/ZIP/str112-vta-zenith/README.md), rig config
`~/MISC/JSON/str112_rig.json`.

**Record:** CBS STR-112, Side B, tracks B2–B5 and B10–B13 (lat400 +6…+15 and lat200 +6…+15, 89–138 mm).
Track map: `~/ZIP/str112-vta-zenith/folio/CBS-STR112-information-folio_rev1.json`.

**Procedure**
1. Ask the operator to play B2–B5 and B10–B13 (or B1–B13 in one go) and capture them (flat output, 48 kHz or more) to `RUN/raw/str112_lateral_<n>.wav`.
2. `str112 RUN/raw/str112_lateral_<n>.wav --config RIG --format md,json --out-dir RUN/analysis --tag zenith-<n>`
3. If `diagnosis.zenith.polarity_ok` is false, or a priority-1 finding exists: fix the capture, repeat.
4. Apply the zenith ACTION (rotate by `zenith_deg`, + = toe-in). One change per iteration.
5. Repeat from 1.

**Done when**
- `|diagnosis.zenith.zenith_deg| ≤ 0.25` or `≤ 2 × zenith_sigma_deg`, on two captures in a row;
- no `overhang` ACTION;
- mean lateral `fm_im_pct` no higher than the previous iteration.

**Record** the before/after JSON file names and the final settings in the phase report.
```

### A zenith sweep as a task

A sweep suits an agent well: the steps are fixed, the operator only moves one screw by a measured amount, and the result is a single number in mm. For example, `goal/phase3b_zenith_sweep.md`:

```markdown
# Phase 3b: zenith sweep
Resources: str112 (`str112 --sweep-plan` prints the steps), rig config ~/MISC/JSON/str112_rig.json
(its `mount` section: screw spacing, fixed screw).
Tracks at every position: STR-112 Side B, B2–B5 and B10–B13 (play B1 → B13), or B2 + B10 for a quick sweep.
Sequence: base → in0.1 → base2 → out0.1 → base3. Ask the operator for each move in words from the
plan ("move the outer screw 0.1 mm forward"), and name each capture RUN/raw/sweep_<n>_<step>.wav.
Run: `str112 --sweep base:RUN/raw/sweep_1_base.wav in0.1:... --config RIG --format md,json --out-dir RUN/analysis`
Read RUN/analysis/<run>-str112-zenith-sweep.json (schema str112-sweep/1, docs/OUTPUT.md):
- any finding with area `sign` or `repeatability` and status ACTION → fix and repeat the sweep;
- else give the operator `recommendation.text` (toe in mm at the moving screw, from the mark).
Done when: one confirming capture reads |diagnosis.zenith.zenith_deg| ≤ 0.25, and the sweep's
fm_fit.slope is within −1 ± 0.2.
```

### As a machine-readable task

If your goal files are JSON (like a `calibration_goal.json`), add a phase that refers to the tool and to JSON paths for pass/fail:

```json
{
  "phase": "zenith",
  "resource": {
    "tool": "str112",
    "command": "str112 {capture} --config {rig} --format md,json --out-dir {run}/analysis --tag zenith-{iter}",
    "output_schema": "str112-vta-zenith/1",
    "docs": "~/ZIP/str112-vta-zenith/docs/OUTPUT.md"
  },
  "inputs": {"record": "CBS STR-112 side B", "bands": ["lat400+6", "lat400+9", "lat400+12", "lat400+15",
             "lat200+6", "lat200+9", "lat200+12", "lat200+15"], "rig": "~/MISC/JSON/str112_rig.json"},
  "acceptance": [
    {"path": "diagnosis.zenith.polarity_ok", "equals": true},
    {"path": "diagnosis.zenith.zenith_deg", "abs_max": 0.25},
    {"path": "diagnosis.findings[?area=='overhang' && status=='ACTION']", "count": 0}
  ],
  "max_iterations": 6
}
```

### In a Claude project

In a claude.ai project, add the README and `docs/OUTPUT.md` as project knowledge, and paste the `AGENTS.md` snippet into the project instructions. The assistant can then interpret uploaded report JSON or Markdown and plan the next adjustment. It can't run the tool from there, so you run `str112` locally and upload the `.json`.

## 5. Why JSON for the agent

- **Fixed schema** (`str112-vta-zenith/1`): the field names in [OUTPUT.md](OUTPUT.md) don't change within a schema version.
- **Decisions are already made**: `status`, `confidence` and `procedure` encode the thresholds, so the agent doesn't invent its own.
- **Provenance**: each report records the capture's SHA-256, the config file, the arm geometry and the cartridge attributes, so runs can be compared safely.
- **Uncertainty is explicit**: every angle comes with a 1σ. Tell the agent to treat changes smaller than 2σ as no change.
