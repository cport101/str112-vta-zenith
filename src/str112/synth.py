# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Synthetic STR-112 captures with known errors, for tests and ``--demo``.

Each band is a low tone plus a carrier 12 dB lower. The carrier is
frequency-modulated by the tracking-angle error (the inverse of the
patent formula) and amplitude-modulated by a small tracing term::

    F      = V · (tan(θR + error) − tan θR) / (C · R)
    carrier(t) = A_c · (1 + m·cos(ωt + φ_m)) · cos(2π f_c t − (F/f_low)·cos ωt)

For vertical bands the left channel is inverted, as the groove walls move
in opposite directions; for lateral bands both channels are in phase.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .bands import BandSpec, all_bands
from .dsp import fm_from_angle
from .geometry import ArmGeometry


@dataclass(frozen=True)
class SyntheticTruth:
    """Errors injected into a synthetic capture."""

    zenith_deg: float = 1.0
    vta_error_deg: float = 2.0
    lr_lateral_diff_deg: float = 0.0
    am_index: float = 0.01
    noise_dbfs: float = -90.0


def band_audio(
    spec: BandSpec,
    fs: float,
    duration_s: float,
    error_deg: float,
    lr_diff_deg: float = 0.0,
    am_index: float = 0.01,
    noise_dbfs: float = -90.0,
    rpm: float = 33.333,
    seed: int = 0,
) -> np.ndarray:
    """Synthesise one band (stereo).

    Parameters
    ----------
    spec : BandSpec
    fs, duration_s : float
    error_deg : float
        Angle error to encode (horizontal angle for lateral bands, VTA error
        for vertical bands).
    lr_diff_deg : float
        Left minus right angle difference.
    am_index : float
        AM (tracing) modulation index.
    noise_dbfs : float
        White-noise level.
    rpm : float
    seed : int

    Returns
    -------
    np.ndarray
        Shape (n, 2).
    """
    rng = np.random.default_rng(seed)
    t = np.arange(int(fs * duration_s)) / fs
    w = 2 * math.pi * spec.f_low * t
    a_low = 0.1 * 10 ** ((spec.level_db - 6.0) / 20.0)
    out = []
    for ch, half in (("L", +0.5), ("R", -0.5)):
        err = error_deg + half * lr_diff_deg
        F = fm_from_angle(
            spec.theta_r_deg + err,
            spec.groove_radius_m,
            spec.peak_vel,
            spec.theta_r_deg,
            spec.f_carrier,
            rpm,
        )
        carrier = (
            a_low
            / 4.0
            * (1.0 + am_index * np.cos(w + 0.3))
            * np.cos(2 * math.pi * spec.f_carrier * t - (F / spec.f_low) * np.cos(w))
        )
        x = a_low * np.sin(w) + carrier
        if spec.modulation == "vertical" and ch == "L":
            x = -x
        x = x + 10 ** (noise_dbfs / 20) * rng.standard_normal(len(t))
        out.append(x)
    return np.column_stack(out)


def side_audio(
    arm: ArmGeometry,
    truth: SyntheticTruth,
    fs: float = 48000.0,
    band_seconds: float = 10.0,
    gap_seconds: float = 1.5,
    bands: list[BandSpec] | None = None,
    rpm: float = 33.333,
) -> tuple[np.ndarray, list[BandSpec]]:
    """Synthesise a whole side: every band in turn, separated by silent gaps.

    Lateral bands carry ``arm tracking error + zenith``; vertical bands carry
    ``vta_error_deg``.

    Returns
    -------
    audio : np.ndarray
        Shape (n, 2).
    bands : list of BandSpec
        The bands in capture order.
    """
    bands = bands or all_bands()
    rng = np.random.default_rng(1)
    parts = []
    gap = int(fs * gap_seconds)
    for i, b in enumerate(bands):
        if b.modulation == "lateral":
            err = arm.tracking_error_deg(b.groove_radius_m) + truth.zenith_deg
            diff = truth.lr_lateral_diff_deg
        else:
            err, diff = truth.vta_error_deg, 0.0
        parts.append(10 ** (truth.noise_dbfs / 20) * rng.standard_normal((gap, 2)))
        parts.append(
            band_audio(
                b,
                fs,
                band_seconds,
                err,
                diff,
                truth.am_index,
                truth.noise_dbfs,
                rpm,
                seed=i,
            )
        )
    parts.append(10 ** (truth.noise_dbfs / 20) * rng.standard_normal((gap, 2)))
    return np.vstack(parts), bands
