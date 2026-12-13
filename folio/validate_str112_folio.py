# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Structural and cross-reference checks for the CBS STR-112 information folio.

Checks the folio against its JSON schema, checks its internal references
(groups, procedures, task index, sources, references, the str112 label map)
and, when a str112 source directory is given, cross-checks every track the
folio marks as used by str112 against str112's own band table.

Usage
-----
::

    python3 -I folio/validate_str112_folio.py \
        folio/CBS-STR112-information-folio_rev1.json \
        folio/CBS-STR112-information-folio.schema.json [src]

Exit status is 0 when every check passes, 1 otherwise. Needs ``jsonschema``
(``pip install -e ".[dev]"``).

Pseudo-code
-----------
::

    validate folio against schema (Draft 2020-12)
    every group track exists, agrees on group/test type/region; each track once
    procedure, task-index, source and reference ids all resolve
    band_label_map and salient tracks agree with each track's str112 block
    if src given:
        for each used track: velocity, radius, modulation, low tone == BAND_TABLE
        for each unused track with a label: str112 must reject that label
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import jsonschema


def _expand_track_ids(text: str) -> list[str]:
    """Expand a task-index entry such as ``"A1-A4 vs A13-A16"`` to track ids."""
    ids: list[str] = []
    for raw in text.replace(" vs ", ",").split(","):
        part = raw.strip()
        if "-" in part:
            first, last = part.split("-")
            ids += [f"{first[0]}{n}" for n in range(int(first[1:]), int(last[1:]) + 1)]
        else:
            ids.append(part)
    return ids


def _load_bands(src_dir: str):
    """Import ``str112/bands.py`` from a source directory without installing it."""
    path = Path(src_dir) / "str112" / "bands.py"
    spec = importlib.util.spec_from_file_location("str112_bands", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["str112_bands"] = module
    spec.loader.exec_module(module)
    return module


def check_structure(folio: dict, schema: dict) -> list[str]:
    """Return schema and internal cross-reference errors."""
    errs: list[str] = []
    jsonschema.Draft202012Validator.check_schema(schema)
    for e in jsonschema.Draft202012Validator(schema).iter_errors(folio):
        errs.append(f"schema: {'/'.join(map(str, e.path))}: {e.message}")

    tracks = {t["track_id"]: t for t in folio["tracks"]}
    if len(tracks) != len(folio["tracks"]):
        errs.append("duplicate track_id")
    if len(tracks) != folio["record"]["track_count"]:
        errs.append(f"track_count {folio['record']['track_count']} != {len(tracks)}")

    seen: list[str] = []
    for g in folio["groups"]:
        for tid in g["track_ids"]:
            t = tracks.get(tid)
            if t is None:
                errs.append(f"group {g['group_id']} lists unknown {tid}")
                continue
            seen.append(tid)
            for k in ("group_id", "test_type", "radial_region"):
                if t[k] != g[k]:
                    errs.append(f"{tid}.{k}={t[k]} but group says {g[k]}")
    if sorted(seen) != sorted(tracks):
        errs.append("tracks not covered exactly once by groups")

    for name, p in folio["procedures"].items():
        errs += [
            f"procedure {name}: unknown {tid}"
            for tid in p.get("track_ids", [])
            if tid not in tracks
        ]
    for task in folio["test_suite_index"]["tasks"]:
        for entry in task["tracks"]:
            errs += [
                f"task '{task['task']}': unknown {i}"
                for i in _expand_track_ids(entry)
                if i not in tracks
            ]

    src_ids = {s["source_id"] for s in folio["sources"]}
    ref_ids = {r["ref_id"] for r in folio["references"]}
    for t in folio["tracks"]:
        errs += [
            f"{t['track_id']}: unknown source {s}"
            for s in t["source_ids"]
            if s not in src_ids
        ]
    cited = (
        folio["record"]["effective_vertical_recording_angle_source"]
        + folio["procedures"]["fm_tracking_angle"]["references"]
    )
    errs += [f"unknown reference {rid}" for rid in cited if rid not in ref_ids]

    integ = folio["integrations"]["str112_vta_zenith"]
    for lbl, tid in integ["band_label_map"].items():
        if tracks[tid]["str112"]["band_label"] != lbl:
            errs.append(f"label map {lbl}->{tid} mismatch")
    errs += [
        f"{tid} salient but not used"
        for tid in integ["salient_track_ids"]
        if not tracks[tid]["str112"]["used"]
    ]
    return errs


def check_against_str112(folio: dict, bands) -> tuple[list[str], int]:
    """Cross-check used tracks against str112's band table.

    Returns the errors and the number of bands checked.
    """
    errs: list[str] = []
    checked = 0
    for t in folio["tracks"]:
        s = t.get("str112", {})
        if s.get("used"):
            b = bands.parse_band(s["band_label"])
            v_folio = t["nominal_low_frequency_velocity_peak_cm_s"] / 100
            if abs(v_folio - b.peak_vel) / b.peak_vel > 0.005:
                errs.append(
                    f"{t['track_id']} velocity {v_folio} vs str112 {b.peak_vel}"
                )
            if abs(t["groove_radius_mm"] - b.groove_radius_m * 1000) > 0.01:
                errs.append(f"{t['track_id']} radius mismatch")
            if b.modulation != t["modulation_mode"] or b.f_low != t["low_frequency_hz"]:
                errs.append(f"{t['track_id']} band identity mismatch")
            checked += 1
        elif s.get("band_label"):
            try:
                bands.parse_band(s["band_label"])
            except ValueError:
                continue
            errs.append(f"{t['track_id']} marked unused but str112 accepts it")
    return errs, checked


def main(argv: list[str] | None = None) -> int:
    """Run all checks and print a summary; return the exit status."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) not in (2, 3):
        print(__doc__.split("Pseudo-code")[0].strip(), file=sys.stderr)
        return 2
    folio = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    schema = json.loads(Path(args[1]).read_text(encoding="utf-8"))
    errs = check_structure(folio, schema)
    checked = 0
    if len(args) == 3:
        more, checked = check_against_str112(folio, _load_bands(args[2]))
        errs += more
    print(
        f"tracks {len(folio['tracks'])}, groups {len(folio['groups'])}, "
        f"str112 bands cross-checked {checked}"
    )
    print("\n".join(errs) if errs else "ALL CHECKS PASSED")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
