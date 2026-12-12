# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Per-band measurement: tracking angle, FM/AM split of IMD, harmonics.

For each channel of one band the measurement is::

    f_low, f_high  = detect actual tone frequencies     (speed / cut offsets)
    dev            = path_a(x)                          FM deviation Δf(t)
    F_in           = (π/2) · chopper_dc(dev, path_b(x)) in-phase FM (tracking)
    F_quad         = (π/2) · chopper_dc(dev, path_b(x, 90°))  tracing FM
    angle          = angle_from_fm(sign · F_in, R, V, θR)
    m              = lock-in of the AM envelope at f_low     AM index (tracing)
    sidebands      = REW d2L/d2H … d4L/d4H, IMD %
    harmonics      = H2…H5 of the low tone, THD %
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from . import dsp
from .bands import BandSpec

# Angle-uncertainty limits for the confidence label (degrees, 1σ).
CONF_HIGH_DEG = 0.15
CONF_MEDIUM_DEG = 0.40
CLIP_LEVEL = 0.999
SYSTEMATIC_FLOOR_DEG = 0.05


@dataclass
class ChannelResult:
    """Measurement of one channel of one band.

    All angles are in degrees, frequencies in Hz, levels in dBFS or dBc.
    ``angle_error_deg`` is the playback angle minus θR: the VTA error for
    vertical bands, the horizontal tracking angle for lateral bands.
    """

    channel: str
    f_low_hz: float
    f_carrier_hz: float
    speed_error_pct: float
    low_tone_dbfs: float
    carrier_dbfs: float
    tone_ratio_db: float
    fm_inphase_hz: float
    fm_quadrature_hz: float
    fm_sigma_hz: float
    angle_deg: float
    angle_error_deg: float
    angle_sigma_deg: float
    confidence: str
    sign_stability: float
    am_index_pct: float
    am_phase_deg: float
    fm_im_pct: float
    am_im_pct: float
    imd_pct: float
    sideband_asymmetry_db: float
    sidebands: list = field(default_factory=list)
    harmonics_dbc: dict = field(default_factory=dict)
    thd_pct: float = 0.0
    clipped: bool = False


@dataclass
class BandResult:
    """Measurement of one STR-112 band (both channels).

    Attributes
    ----------
    spec : BandSpec
    source : str
        File the band came from.
    start_s, end_s : float
        Analysed span within the file, seconds.
    channels : dict
        ``{'L': ChannelResult, 'R': ChannelResult}``.
    lr_phase_deg : float
        Phase of the right low tone relative to the left (≈0 lateral,
        ≈180 vertical).
    lr_balance_db : float
        Left minus right low-tone level, dB.
    angle_error_deg, angle_sigma_deg : float
        Inverse-variance mean of the two channels and its 1σ.
    lr_angle_diff_deg : float
        Left minus right angle error.
    geometric_error_deg : float or None
        Arm tracking error expected at this radius (lateral bands).
    identified_by : str
        ``'user'`` or ``'auto'``.
    notes : list of str
        Data-quality notes.
    """

    spec: BandSpec
    source: str
    start_s: float
    end_s: float
    channels: dict
    lr_phase_deg: float
    lr_balance_db: float
    angle_error_deg: float
    angle_sigma_deg: float
    lr_angle_diff_deg: float
    geometric_error_deg: float | None = None
    identified_by: str = "user"
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        """Return a JSON-ready dict."""
        d = asdict(self)
        d["spec"]["label"] = self.spec.label
        return d


def _confidence(sigma_deg: float) -> str:
    if sigma_deg < CONF_HIGH_DEG:
        return "HIGH"
    if sigma_deg < CONF_MEDIUM_DEG:
        return "MEDIUM"
    return "LOW"


def channel_sign(
    modulation: str, channel: str, swap_channels: bool, hta_sign: float
) -> float:
    """Sign that turns the chopper DC into a signed angle error.

    Vertical modulation moves the two groove walls in opposite directions,
    so the left channel is inverted (White & Gust Table 1). Lateral
    modulation moves both walls together; ``hta_sign`` (+1 or −1) sets the
    horizontal sign convention.
    """
    if modulation == "lateral":
        return hta_sign
    is_left = (channel.upper() == "L") != swap_channels
    return -1.0 if is_left else 1.0


def analyse_channel(
    x: np.ndarray,
    fs: float,
    spec: BandSpec,
    channel: str,
    rpm: float = 33.333,
    swap_channels: bool = False,
    hta_sign: float = 1.0,
) -> ChannelResult:
    """Measure one channel of one band.

    Parameters
    ----------
    x : np.ndarray
        One channel, flat (velocity) response, any scale.
    fs : float
        Sample rate, Hz.
    spec : BandSpec
        The band being played.
    channel : {'L', 'R'}
    rpm : float
        Turntable speed.
    swap_channels : bool
        Capture has L and R reversed.
    hta_sign : float
        +1 or −1, horizontal sign convention.

    Returns
    -------
    ChannelResult
    """
    clipped = bool(np.max(np.abs(x)) >= CLIP_LEVEL)

    # Actual tone frequencies (speed error, off-nominal cut).
    f_low = dsp.detect_frequency(
        dsp.zero_phase(dsp.sos_bp(fs, spec.f_low, spec.f_low * 0.3), x), fs, spec.f_low
    )
    f_high = dsp.detect_frequency(
        dsp.zero_phase(dsp.sos_hp(fs, spec.f_low * 3.0), x), fs, spec.f_carrier
    )

    # Patent chain: FM discriminator, chopper in tracking and tracing modes.
    dev = dsp.path_a(x, fs, f_low, f_high)
    dc_in = dsp.chopper_dc(dev, dsp.path_b(x, fs, f_low), fs, f_low)
    dc_q = dsp.chopper_dc(dev, dsp.path_b(x, fs, f_low, quadrature=True), fs, f_low)
    sign = channel_sign(spec.modulation, channel, swap_channels, hta_sign)
    F_in = sign * dc_in * math.pi / 2.0
    F_q = sign * dc_q * math.pi / 2.0

    # Lock-in phasors (relative to the low tone) for uncertainty and AM.
    ref = dsp.low_tone(x, fs, f_low)
    dev_bp = dsp.zero_phase(dsp.sos_bp(fs, f_low, f_low * 0.25), dev)
    fm_ph = dsp.relative_phasor(dev_bp, ref, fs, f_low)
    am_ph = dsp.relative_phasor(dsp.am_envelope(x, fs, f_low, f_high), ref, fs, f_low)

    def angle(F: float) -> float:
        return dsp.angle_from_fm(
            F,
            spec.groove_radius_m,
            spec.peak_vel,
            spec.theta_r_deg,
            spec.f_carrier,
            rpm,
        )

    ang = angle(F_in)
    sigma = abs(angle(F_in + fm_ph.sigma) - angle(F_in - fm_ph.sigma)) / 2.0

    # Sign stability over 2 s segments (diagnostic, REV-21).
    seg = int(fs * 2.0)
    agree, total = 0, 0
    for i in range(len(x) // seg):
        xs = x[i * seg : (i + 1) * seg]
        d = dsp.chopper_dc(
            dsp.path_a(xs, fs, f_low, f_high), dsp.path_b(xs, fs, f_low), fs, f_low
        )
        total += 1
        agree += int(np.sign(d) == np.sign(dc_in))
    stability = agree / total if total else 1.0

    sb = dsp.sidebands(x, fs, f_low, f_high)
    hm = dsp.harmonics(x, fs, f_low)
    d2l = next(b for b in sb["bands"] if b["name"] == "d2L")
    d2h = next(b for b in sb["bands"] if b["name"] == "d2H")

    return ChannelResult(
        channel=channel,
        f_low_hz=f_low,
        f_carrier_hz=f_high,
        speed_error_pct=100.0 * (f_low / spec.f_low - 1.0),
        low_tone_dbfs=hm["fundamental_dbfs"],
        carrier_dbfs=sb["carrier_dbfs"],
        tone_ratio_db=hm["fundamental_dbfs"] - sb["carrier_dbfs"],
        fm_inphase_hz=F_in,
        fm_quadrature_hz=F_q,
        fm_sigma_hz=fm_ph.sigma,
        angle_deg=ang,
        angle_error_deg=ang - spec.theta_r_deg,
        angle_sigma_deg=sigma,
        confidence=_confidence(sigma),
        sign_stability=stability,
        am_index_pct=100.0 * am_ph.magnitude,
        am_phase_deg=am_ph.phase_deg,
        fm_im_pct=100.0 * dsp.fm_sideband_ratio(F_in, f_low),
        am_im_pct=50.0 * am_ph.magnitude,
        imd_pct=sb["imd_pct"],
        sideband_asymmetry_db=d2l["dbc"] - d2h["dbc"],
        sidebands=sb["bands"],
        harmonics_dbc={int(k): v for k, v in hm["by_order"].items()},
        thd_pct=hm["thd_pct"],
        clipped=clipped,
    )


def analyse_band(
    audio: np.ndarray,
    fs: float,
    spec: BandSpec,
    *,
    source: str = "",
    start_s: float = 0.0,
    rpm: float = 33.333,
    swap_channels: bool = False,
    hta_sign: float = 1.0,
    geometric_error_deg: float | None = None,
    identified_by: str = "user",
) -> BandResult:
    """Measure both channels of one band.

    Parameters
    ----------
    audio : np.ndarray
        Shape (n, 2), flat response, the band only (lead-in trimmed).
    fs : float
        Sample rate, Hz.
    spec : BandSpec
    source, start_s : str, float
        Provenance for the report.
    rpm, swap_channels, hta_sign
        See :func:`analyse_channel`.
    geometric_error_deg : float, optional
        Arm tracking error expected at this band's radius.
    identified_by : {'user', 'auto'}

    Returns
    -------
    BandResult
    """
    chans = {
        ch: analyse_channel(audio[:, i], fs, spec, ch, rpm, swap_channels, hta_sign)
        for i, ch in enumerate(("L", "R"))
    }
    L, R = chans["L"], chans["R"]

    f_low = 0.5 * (L.f_low_hz + R.f_low_hz)
    t = np.arange(len(audio)) / fs
    lo = np.exp(-2j * np.pi * f_low * t)
    pl = np.dot(dsp.low_tone(audio[:, 0], fs, f_low), lo)
    pr = np.dot(dsp.low_tone(audio[:, 1], fs, f_low), lo)
    lr_phase = math.degrees(np.angle(pr * np.conj(pl)))

    w = [1.0 / max(c.angle_sigma_deg, 1e-3) ** 2 for c in (L, R)]
    mean = (w[0] * L.angle_error_deg + w[1] * R.angle_error_deg) / sum(w)
    # Statistical 1σ with a floor for systematic effects (record cut,
    # band data). A real L/R difference is reported separately.
    sigma = max(1.0 / math.sqrt(sum(w)), SYSTEMATIC_FLOOR_DEG)

    notes = []
    expect_phase = 0.0 if spec.modulation == "lateral" else 180.0
    phase_off = abs((lr_phase - expect_phase + 180.0) % 360.0 - 180.0)
    if phase_off > 45.0:
        notes.append(
            f"L/R low-tone phase is {lr_phase:+.0f}° (expected ≈{expect_phase:.0f}° "
            f"for {spec.modulation}): wrong band, or one channel's polarity is "
            "inverted."
        )
    for c in (L, R):
        if c.clipped:
            notes.append(
                f"Channel {c.channel} is clipped; IMD and harmonics are unreliable."
            )
        if c.sign_stability < 0.6 and c.confidence != "LOW":
            notes.append(
                f"Channel {c.channel}: only {c.sign_stability:.0%} of 2 s segments "
                "agree "
                "on the FM sign; the groove may be worn or the capture unstable."
            )
    dur = len(audio) / fs
    if dur < 8.0:
        notes.append(f"Only {dur:.1f} s analysed; uncertainty is larger.")

    return BandResult(
        spec=spec,
        source=source,
        start_s=start_s,
        end_s=start_s + dur,
        channels=chans,
        lr_phase_deg=lr_phase,
        lr_balance_db=L.low_tone_dbfs - R.low_tone_dbfs,
        angle_error_deg=mean,
        angle_sigma_deg=sigma,
        lr_angle_diff_deg=L.angle_error_deg - R.angle_error_deg,
        geometric_error_deg=geometric_error_deg,
        identified_by=identified_by,
        notes=notes,
    )
