# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""The STR-112 information folio agrees with its schema and with str112."""

import importlib.util
import json
from pathlib import Path

import pytest

from str112.bands import BAND_TABLE, parse_band

ROOT = Path(__file__).resolve().parents[1]
FOLIO = ROOT / "folio" / "CBS-STR112-information-folio_rev1.json"
SCHEMA = ROOT / "folio" / "CBS-STR112-information-folio.schema.json"


def _folio():
    return json.loads(FOLIO.read_text(encoding="utf-8"))


def test_folio_validator_passes():
    pytest.importorskip("jsonschema")
    path = ROOT / "folio" / "validate_str112_folio.py"
    spec = importlib.util.spec_from_file_location("validate_str112_folio", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main([str(FOLIO), str(SCHEMA), str(ROOT / "src")]) == 0


def test_every_str112_band_is_a_folio_track():
    """Each band in BAND_TABLE maps to exactly one used track on Side B."""
    folio = _folio()
    used = {
        t["str112"]["band_label"]: t for t in folio["tracks"] if t["str112"].get("used")
    }
    for mod, tones in BAND_TABLE.items():
        for tone, levels in tones.items():
            for level in levels:
                prefix = {"lateral": "lat", "vertical": "vert"}[mod]
                label = f"{prefix}{tone}{level.removesuffix('dB')}"
                assert label in used, label
                t = used[label]
                assert t["side"] == "B"
                spec = parse_band(label)
                assert t["groove_radius_mm"] == pytest.approx(
                    spec.groove_radius_m * 1000
                )
    n_table = sum(len(lv) for tones in BAND_TABLE.values() for lv in tones.values())
    assert len(used) == n_table == 14
