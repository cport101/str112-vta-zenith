# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Zenith corrections expressed as headshell screw moves."""

import math

import numpy as np
import pytest
import soundfile as sf

from str112.bands import parse_band
from str112.geometry import ArmGeometry, CartridgeMount
from str112.report import render_ascii, render_json, render_markdown
from str112.session import analyse_captures
from str112.synth import SyntheticTruth, side_audio

ARM = ArmGeometry()


def test_overhang_neutral_moves_keep_overhang():
    m = CartridgeMount().screw_moves(1.34, ARM)
    n = m["overhang_neutral"]
    assert n["overhang_change_mm"] == pytest.approx(0.0, abs=1e-9)
    # Toe-in: the inner (spindle-side) screw goes back, the outer one forward.
    assert n["inner_mm"] < 0 < n["outer_mm"]
    assert n["inner_mm"] == pytest.approx(-0.081, abs=0.002)
    assert n["outer_mm"] == pytest.approx(0.225, abs=0.002)
    # The screws' difference over their spacing is the body rotation.
    rot = math.degrees(math.asin((n["outer_mm"] - n["inner_mm"]) / 12.7))
    assert rot == pytest.approx(n["rotation_deg"], abs=1e-6)
    # Pivot point a·tan β from the screws' midpoint, toward the inner screw.
    assert m["neutral_pivot_mm"] == pytest.approx(9.5 * math.tan(math.radians(17.4)))


def test_equal_and_one_fixed_moves():
    m = CartridgeMount().screw_moves(1.34, ARM)
    e, o = m["equal"], m["one_fixed"]
    assert e["inner_mm"] == pytest.approx(-e["outer_mm"])
    assert abs(e["outer_mm"]) == pytest.approx(0.153, abs=0.002)
    assert e["overhang_change_mm"] == pytest.approx(-0.068, abs=0.003)
    assert o["fixed_screw"] == "inner" and o["inner_mm"] == pytest.approx(0.0)
    # One screw fixed agrees with the sweep's step model.
    mount = CartridgeMount()
    mm = o["outer_mm"]
    _, dbeta, dl = mount.step(mm, ARM)
    assert dbeta == pytest.approx(1.34, abs=0.005)
    assert dl == pytest.approx(o["overhang_change_mm"], abs=0.002)
    outer = CartridgeMount(fixed_screw="outer").screw_moves(1.34, ARM)["one_fixed"]
    assert outer["inner_mm"] < 0 and outer["outer_mm"] == pytest.approx(0.0)
    assert outer["overhang_change_mm"] == pytest.approx(-0.21, abs=0.01)


def test_toe_out_reverses_and_per_step_figure():
    m = CartridgeMount().screw_moves(-0.5, ARM)
    assert m["overhang_neutral"]["inner_mm"] > 0 > m["overhang_neutral"]["outer_mm"]
    per = m["per_0p1_deg"]
    assert abs(per["inner_mm"]) == pytest.approx(0.0061, abs=0.0003)
    assert abs(per["outer_mm"]) == pytest.approx(0.0168, abs=0.0003)


def test_reports_carry_screw_moves(tmp_path):
    bands = [parse_band("lat400+6"), parse_band("lat200+6")]
    audio, _ = side_audio(ARM, SyntheticTruth(1.0, 0.0), band_seconds=6, bands=bands)
    path = tmp_path / "z.wav"
    sf.write(path, audio.astype(np.float32), 48000, subtype="FLOAT")
    rep = analyse_captures([(str(path), None)], ARM, mount=CartridgeMount())
    finding = next(f for f in rep.diagnosis.findings if f.area == "zenith")
    assert "inner (spindle-side) screw" in finding.action
    assert "mm back" in finding.action and "mm forward" in finding.action
    assert any("spindle-side" in s for s in rep.diagnosis.procedure)
    assert "Screw moves" in render_ascii(rep)
    assert "spindle-side" in render_ascii(rep, actions_only=True)
    assert "**Screw moves:**" in render_markdown(rep)
    assert "spindle-side" in render_markdown(rep, actions_only=True)
    assert '"zenith_screws"' in render_json(rep)
