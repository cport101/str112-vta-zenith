# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Tests: geometry, band table, DSP round trips and full synthetic sides."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from str112 import ArmGeometry, Options, geometry_from_alignment, parse_band
from str112.analysis import analyse_band
from str112.dsp import angle_from_fm, fm_from_angle, inverse_riaa, riaa_gain_db
from str112.identify import find_bands
from str112.report import render_ascii, render_json, render_markdown
from str112.session import SessionReport, analyse_audio
from str112.synth import SyntheticTruth, band_audio, side_audio

FS = 48000.0


def test_baerwald_nulls_have_zero_error():
    arm = geometry_from_alignment(313.0, "baerwald")
    for r in (66.0, 120.9):
        assert abs(arm.tracking_error_deg(r / 1000)) < 1e-6


def test_default_arm_matches_setup():
    arm = ArmGeometry()
    r1, r2 = arm.null_radii_mm()
    assert abs(r1 - 66) < 1 and abs(r2 - 121) < 1
    assert abs(arm.vta_deg_per_mm - 0.183) < 0.001


def test_parse_band_variants():
    assert parse_band("lat400+9").groove_radius_m == 0.135
    assert parse_band("vertical:200:+12dB").modulation == "vertical"
    with pytest.raises(ValueError):
        parse_band("vert400+15")  # not on the record


@pytest.mark.parametrize("theta_r", [0.0, 16.5])
def test_angle_fm_round_trip(theta_r):
    F = fm_from_angle(theta_r + 1.3, 0.12, 0.0563, theta_r, 4000.0, 33.333)
    assert (
        abs(angle_from_fm(F, 0.12, 0.0563, theta_r, 4000.0, 33.333) - theta_r - 1.3)
        < 1e-9
    )


def test_inverse_riaa_flattens_riaa():
    t = np.arange(int(FS)) / FS
    for f in (400.0, 4000.0):
        x = np.sin(2 * math.pi * f * t) * 10 ** (riaa_gain_db(f) / 20)
        y = inverse_riaa(x, FS)[int(FS / 2) :]
        assert abs(20 * math.log10(np.std(y) * math.sqrt(2))) < 0.3


@pytest.mark.parametrize(
    "label,err", [("lat400+6", 0.9), ("vert400+9", -1.2), ("lat200+12", 0.4)]
)
def test_single_band_angle(label, err):
    spec = parse_band(label)
    audio = band_audio(spec, FS, 8.0, err)
    res = analyse_band(audio, FS, spec)
    assert abs(res.angle_error_deg - err) < 0.08
    assert abs(res.lr_angle_diff_deg) < 0.05


def test_find_bands_labels_whole_side():
    arm = ArmGeometry()
    audio, bands = side_audio(arm, SyntheticTruth(), fs=FS, band_seconds=6.0)
    segs = find_bands(audio, FS)
    assert [s.spec.label for s in segs] == [b.label for b in bands]


@pytest.fixture(scope="module")
def side_report():
    arm = ArmGeometry()
    truth = SyntheticTruth(zenith_deg=-0.6, vta_error_deg=0.8, lr_lateral_diff_deg=0.5)
    audio, _ = side_audio(arm, truth, fs=FS, band_seconds=6.0)
    bands, _ = analyse_audio(audio, FS, arm, Options())
    from str112.diagnose import diagnose

    return truth, bands, diagnose(bands, arm)


def test_zenith_vta_and_lr_recovered(side_report):
    truth, _, dg = side_report
    assert abs(dg.zenith.zenith_deg - truth.zenith_deg) < 0.1
    assert abs(dg.vta.error_deg - truth.vta_error_deg) < 0.1
    assert abs(dg.zenith.lr_fm_diff_deg - truth.lr_lateral_diff_deg) < 0.1
    assert dg.zenith.polarity_ok
    zen = next(f for f in dg.findings if f.area == "zenith")
    assert zen.status == "ACTION" and "toe-out" in zen.action
    assert any(f.area == "stylus" for f in dg.findings)


def test_inverted_polarity_is_flagged():
    arm = ArmGeometry()
    audio, _ = side_audio(arm, SyntheticTruth(zenith_deg=0.0), fs=FS, band_seconds=6.0)
    bands, _ = analyse_audio(audio, FS, arm, Options(hta_sign=-1.0))
    from str112.diagnose import diagnose

    dg = diagnose(bands, arm)
    assert dg.zenith.polarity_ok is False


def test_reports_render(side_report, tmp_path):
    import datetime as dt

    from str112.session import CaptureInfo

    _, bands, dg = side_report
    rep = SessionReport(
        "str112-vta-zenith",
        "test",
        dt.datetime.now().isoformat(),
        "T",
        "t",
        ArmGeometry(),
        Options(),
        [CaptureInfo("x.wav", "0", FS, 1.0, 2, -6.0)],
        bands,
        dg,
    )
    txt = render_ascii(rep)
    assert "CORRECTIVE PROCEDURE" in txt
    assert all(len(line) == 80 for line in txt.splitlines() if line.startswith("║"))
    assert "## 2. Corrective procedure" in render_markdown(rep)
    data = json.loads(render_json(rep))
    assert data["schema"] == "str112-vta-zenith/1"
    assert len(data["bands"]) == 14
