# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Zenith sweep: mount geometry, step parsing and synthetic sweeps."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf

from str112.bands import parse_band
from str112.cli import main
from str112.config import config_from_dict
from str112.geometry import ArmGeometry
from str112.sweep import (
    CartridgeMount,
    SweepStep,
    analyse_sweep,
    group_steps,
    parse_step,
    sweep_plan,
)
from str112.sweep_report import render_sweep_ascii, render_sweep_markdown
from str112.synth import SyntheticTruth, side_audio

ARM = ArmGeometry()
BANDS = [parse_band("lat400+6"), parse_band("lat200+6")]
SEQ = [("base", 0.0), ("in0.1", 0.1), ("base2", 0.0), ("out0.1", -0.1), ("base3", 0.0)]


def _sweep(tmp_path, mount, zenith, seq=SEQ, drift=None, label_sign=1):
    """Write a synthetic sweep; ``drift`` adds a zenith drift per capture."""
    steps = []
    for i, (name, mm) in enumerate(seq):
        _, dbeta, dl = mount.step(mm, ARM)
        arm_t = replace(
            ARM,
            effective_length_mm=ARM.effective_length_mm + dl,
            overhang_mm=ARM.overhang_mm + dl,
        )
        z = zenith - dbeta + (drift * i if drift else 0.0)
        audio, _ = side_audio(
            arm_t, SyntheticTruth(z, 0.0), band_seconds=6, bands=BANDS
        )
        path = tmp_path / f"{i}_{name}.wav"
        sf.write(path, audio.astype(np.float32), 48000, subtype="FLOAT")
        steps.append(SweepStep(name, label_sign * mm, [(str(path), None)]))
    return steps


def test_mount_geometry():
    m = CartridgeMount()
    assert m.toe_deg(0.1) == pytest.approx(math.degrees(math.atan(0.1 / 12.7)))
    assert m.toe_mm(m.toe_deg(0.25)) == pytest.approx(0.25)
    phi, dbeta, dl = m.step(0.1, ARM)
    assert phi == pytest.approx(0.451, abs=1e-3)
    assert 0.95 < dbeta / phi < 0.98
    assert dl == pytest.approx(0.025, abs=0.003)  # inner fixed: stylus moves forward
    _, _, dl_out = CartridgeMount(fixed_screw="outer").step(0.1, ARM)
    assert dl_out == pytest.approx(-0.070, abs=0.003)
    assert "outer screw forward" in m.screw_direction(0.1)
    assert "inner screw back" in CartridgeMount(fixed_screw="outer").screw_direction(
        0.1
    )
    with pytest.raises(ValueError):
        CartridgeMount(fixed_screw="left")


def test_parse_and_group_steps():
    assert parse_step("base") == parse_step("base2") == 0.0
    assert parse_step("in0.1") == 0.1
    assert parse_step("out0.25") == -0.25
    assert parse_step("-0.1") == -0.1
    with pytest.raises(ValueError):
        parse_step("left0.1")
    steps = group_steps(
        [("base", "a", None), ("base", "b", None), ("in0.1", "c", None)]
    )
    assert [(s.name, len(s.inputs)) for s in steps] == [("base", 2), ("in0.1", 1)]


@pytest.mark.parametrize("fixed", ["inner", "outer"])
def test_sweep_recovers_toe(tmp_path, fixed):
    mount = CartridgeMount(fixed_screw=fixed)
    rep = analyse_sweep(_sweep(tmp_path, mount, 0.6), ARM, mount)
    want = mount.toe_mm(0.6 / mount.beta_per_toe(ARM))
    assert rep.recommendation["toe_mm"] == pytest.approx(want, abs=0.01)
    assert rep.fm.slope == pytest.approx(-1.0, abs=0.1)
    assert rep.imd.zenith_deg == pytest.approx(0.6, abs=0.05)
    # IMD alone is pulled by the arm's tracking error at the played radii.
    assert abs(rep.imd.raw_minimum_deg - 0.6) > 0.1
    assert any(f.area == "zenith" and f.status == "ACTION" for f in rep.findings)
    text = render_sweep_ascii(rep)
    assert "SUGGESTED POSITIONING SEQUENCE" in text
    assert "## 5. Suggested positioning sequence" in render_sweep_markdown(rep)
    data = json.loads(json.dumps(rep.to_dict(), default=float))
    assert data["schema"] == "str112-sweep/1"
    assert len(data["points"]) == 5


def test_sweep_drift_and_wrong_labels(tmp_path):
    mount = CartridgeMount()
    rep = analyse_sweep(_sweep(tmp_path, mount, 0.6, drift=0.05), ARM, mount)
    # Drift of 0.05°/capture is removed; the result is referred to the mean base.
    assert rep.fm.baseline_zenith_deg == pytest.approx(0.7, abs=0.05)
    assert rep.baseline["zenith_drift_deg"] == pytest.approx(0.2, abs=0.05)
    swapped = analyse_sweep(_sweep(tmp_path, mount, 0.6, label_sign=-1), ARM, mount)
    assert any(f.area == "sign" and f.status == "ACTION" for f in swapped.findings)


def test_sweep_plan_and_config():
    plan = sweep_plan(0.1)
    assert any("B2 and B10" in s for s in plan)
    assert any("base → in0.1 → base2 → out0.1 → base3" in s for s in plan)
    cfg = config_from_dict(
        {"mount": {"fixed_screw": "outer", "screw_spacing_mm": 12.7}}
    )
    assert cfg.mount.fixed_screw == "outer"
    assert cfg.to_dict()["mount"]["fixed_screw"] == "outer"
    with pytest.raises(ValueError):
        config_from_dict({"mount": {"fixed_screw": "left"}})


def test_cli_sweep(tmp_path, capsys):
    steps = _sweep(tmp_path, CartridgeMount(), 0.4)
    argv = ["--sweep", "--format", "json", "--quiet", "--out-dir", str(tmp_path)]
    argv += [f"{s.name}:{s.inputs[0][0]}" for s in steps]
    assert main([*argv, "--run-id", "T"]) == 0
    data = json.loads((tmp_path / "T-str112-zenith-sweep.json").read_text())
    assert data["recommendation"]["toe_mm"] > 0
    assert main(["--sweep-plan"]) == 0
    assert "Suggested zenith sweep" in capsys.readouterr().out
    assert main(["--sweep", "nocolon.wav"]) == 2
