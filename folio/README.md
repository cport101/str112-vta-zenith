# CBS STR-112 information folio

A machine-readable description of the CBS Laboratories STR-112 "Square Wave Tracking and Intermodulation Test Record": every track on both sides, the record's own text, the test procedures, and how `str112` uses each track.

| File | What it is |
|---|---|
| `CBS-STR112-information-folio_rev1.json` | The folio (schema version 1.1.0): 33 tracks in 9 groups, procedures, references and the verbatim source texts. |
| `CBS-STR112-information-folio.schema.json` | JSON Schema (Draft 2020-12) for the folio. |
| `validate_str112_folio.py` | Checks the folio against the schema, checks its internal references, and cross-checks every track marked as used by `str112` against `src/str112/bands.py`. |

```bash
pip install -e ".[dev]"     # brings in jsonschema
python3 -I folio/validate_str112_folio.py folio/CBS-STR112-information-folio_rev1.json \
    folio/CBS-STR112-information-folio.schema.json src
```

The test suite runs the same check (`tests/test_folio.py`), so CI fails if the folio and `str112`'s band table disagree.

## Where to look

| Need | Key |
|---|---|
| Track list, levels, radii, velocities | `tracks[]` (`track_id`, `side`, `group_id`, `modulation_mode`, `groove_radius_mm`, `str112.band_label`) |
| Which tracks to play for zenith, VTA or a whole side | `integrations.str112_vta_zenith.minimum_useful_sets` |
| Band label ↔ track | `integrations.str112_vta_zenith.band_label_map` |
| Tracks `str112` does not analyse, and why | `tracks[].str112.reason`, `integrations.str112_vta_zenith.on_record_not_analysed` |
| Differences between the folio and `str112` | `integrations.str112_vta_zenith.known_mismatches` |
| Side A tests (square wave, 300 Hz tracking and compliance) | `procedures.square_wave`, `procedures.tracking_compliance` |
| Every job the record supports, with its tracks | `test_suite_index.tasks` |
| Problems in the source texts and how they were resolved | `source_issues` |

## Provenance

Track metadata and test methods come from the CBS cover text and track list (`sources` S1 and S2, kept verbatim). Groove radii, θR = 16.5° and the FM method come from White and Gust (1979) and US Patent 4,359,768 via `str112` (`references` R1–R3). Nominal displacements are derived and marked as such. `analysis_guidance.provenance_policy` lists which fields are which.

The `integrations.str112_vta_zenith` block records the `str112` version it was checked against (1.3.0). Its `known_mismatches` M1 (group names) and M4 (citation initials) are fixed in `str112` 1.4.0 documentation; M2 (+18 dB lateral bands) and M3 (label shift in partial whole-side captures) are documented but not changed. The folio file itself is kept as supplied.
