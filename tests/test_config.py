# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Tests for JSON configuration files and their merge with CLI options."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from str112.cli import build_parser, effective_config, main
from str112.config import Config, ConfigError, config_from_dict, load_config

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_example_configs_load():
    cfg = load_config(str(EXAMPLES / "config_kuzma313_anna.json"))
    assert cfg.arm.effective_length_mm == 313.0
    assert cfg.arm.offset_deg == 17.4
    assert cfg.cartridge["name"] == "Ortofon MC Anna Boron"
    assert cfg.formats == ("ascii", "md", "json")
    alt = load_config(str(EXAMPLES / "config_alignment_example.json"))
    assert alt.eq == "riaa"
    r1, r2 = alt.arm.null_radii_mm()
    assert abs(r1 - 70.3) < 0.01 and abs(r2 - 116.6) < 0.01


def test_null_radii_way():
    cfg = config_from_dict(
        {"arm": {"effective_length_mm": 313, "null_radii_mm": [66, 121]}}
    )
    r1, r2 = cfg.arm.null_radii_mm()
    assert abs(r1 - 66) < 1e-6 and abs(r2 - 121) < 1e-6


@pytest.mark.parametrize(
    "doc,msg",
    [
        ({"arm": {"offest_deg": 17}}, "unknown key"),
        ({"cartrige": {}}, "unknown section"),
        ({"arm": {"alignment": "baerwald", "offset_deg": 17}}, "one way"),
        ({"arm": {"alignment": "nope"}}, "alignment"),
        ({"capture": {"eq": "RIAA!"}}, "capture.eq"),
        ({"capture": {"hta_sign": 2}}, "hta_sign"),
        ({"arm": {"effective_length_mm": "313"}}, "number"),
        ({"output": {"format": "md,pdf"}}, "format"),
        ({"schema": "other/9"}, "schema"),
    ],
)
def test_invalid_configs_are_rejected(doc, msg):
    with pytest.raises(ConfigError, match=msg):
        config_from_dict(doc)


def test_bad_json_names_line(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text('{"arm": {"offset_deg": 17,}}')
    with pytest.raises(ConfigError, match="line 1"):
        load_config(str(p))


def test_cli_overrides_config(tmp_path):
    p = tmp_path / "rig.json"
    p.write_text(
        json.dumps(
            {
                "arm": {
                    "name": "Rig",
                    "effective_length_mm": 239,
                    "offset_deg": 23,
                    "overhang_mm": 18,
                },
                "capture": {"eq": "riaa", "rpm": 45},
                "output": {"format": ["md"], "tag": "cfg"},
            }
        )
    )
    args = build_parser().parse_args(
        ["--config", str(p), "--overhang", "17.5", "--eq", "flat"]
    )
    cfg = effective_config(args)
    assert cfg.arm.effective_length_mm == 239 and cfg.arm.offset_deg == 23
    assert cfg.arm.overhang_mm == 17.5  # CLI wins
    assert cfg.eq == "flat" and cfg.rpm == 45  # CLI wins / config kept
    assert cfg.formats == ("md",) and cfg.tag == "cfg"


def test_defaults_without_config():
    cfg = effective_config(build_parser().parse_args([]))
    assert cfg == Config()


def test_write_config_round_trip(tmp_path, capsys):
    out = tmp_path / "eff.json"
    assert (
        main(
            [
                "--alignment",
                "stevenson",
                "--arm-length",
                "250",
                "--write-config",
                str(out),
            ]
        )
        == 0
    )
    cfg = load_config(str(out))
    r1, r2 = cfg.arm.null_radii_mm()
    assert abs(r1 - 60.325) < 0.01 and abs(r2 - 117.42) < 0.01
    assert main(["--config", str(out), "--write-config", "-"]) == 0
    assert json.loads(capsys.readouterr().out)["schema"] == "str112-config/1"


def test_actions_only_and_synthetic_label(tmp_path, capsys):
    assert main(["--demo", "--actions-only", "--run-id", "T"]) == 0
    out = capsys.readouterr().out
    assert "CORRECTIVE PROCEDURE" in out and "SYNTHETIC TEST SIGNAL" in out
    assert "ZENITH · LATERAL BANDS" not in out and "IMD DETAIL" not in out
    assert (
        main(
            [
                "--demo",
                "--format",
                "json",
                "--quiet",
                "--out-dir",
                str(tmp_path),
                "--run-id",
                "T",
            ]
        )
        == 0
    )
    data = json.loads((tmp_path / "T-str112-vta-zenith.json").read_text())
    assert data["synthetic"]["vta_error_deg"] == 1.5
    assert data["bands"]  # JSON stays complete


def test_actions_only_from_config():
    cfg = config_from_dict({"output": {"actions_only": True}})
    assert cfg.actions_only
    args = build_parser().parse_args(["--no-actions-only"])
    assert effective_config(args).actions_only is False


def test_info_credits_original_author(capsys):
    assert main(["--info"]) == 0
    out = capsys.readouterr().out
    assert "Balle Clorin" in out and "audiosciencereview.com" in out and "MIT" in out


def test_reports_do_not_name_original_author(capsys):
    assert main(["--demo", "--format", "ascii,md,json"]) == 0
    assert "Clorin" not in capsys.readouterr().out
