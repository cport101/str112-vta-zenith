# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Signal processing building blocks.

Most of this module is taken from the VTA analyzer REV-23, which implements
the signal chain of US Patent 4,359,768 (Abbagnaro & Gust, CBS, 1982) in
DSP: an FM discriminator on the carrier (path A), a square-wave reference
from the low tone (path B), and a chopper plus low-pass filter whose DC
output is proportional to the tracking-angle error. New here are the AM
envelope demodulator (so IMD can be split into FM and AM parts), REW-style
sideband readings up to the third order, and an inverse-RIAA filter for
captures made through a RIAA phono stage.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import signal as sig
from scipy import special

# RIAA time constants (s).
_T_3180 = 3180e-6
_T_318 = 318e-6
_T_75 = 75e-6


# ── Filters (REV-23) ─────────────────────────────────────────────────────────


def sos_bp(fs: float, fc: float, bw: float, order: int = 4) -> np.ndarray:
    """Butterworth band-pass centred on fc with total width bw (Hz), as SOS."""
    lo = max(fc - bw / 2, 1.0)
    hi = min(fc + bw / 2, fs / 2 - 1)
    return sig.butter(order, [lo, hi], btype="bandpass", fs=fs, output="sos")


def sos_hp(fs: float, fc: float, order: int = 4) -> np.ndarray:
    """Butterworth high-pass at fc (Hz), as SOS."""
    return sig.butter(order, min(fc, fs / 2 - 1), btype="high", fs=fs, output="sos")


def sos_lp(fs: float, fc: float, order: int = 4) -> np.ndarray:
    """Butterworth low-pass at fc (Hz), as SOS."""
    return sig.butter(order, min(fc, fs / 2 - 1), btype="low", fs=fs, output="sos")


def sos_notch(fs: float, fc: float, Q: float = 30.0) -> np.ndarray:
    """IIR notch at fc (Hz) with quality factor Q, as SOS."""
    b, a = sig.iirnotch(fc, Q, fs)
    return sig.tf2sos(b, a)


def zero_phase(sos: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Filter x forward and backward (no phase shift)."""
    return sig.sosfiltfilt(sos, x)


def inverse_riaa(x: np.ndarray, fs: float) -> np.ndarray:
    """Undo RIAA playback equalisation (magnitude and phase).

    The analog RIAA de-emphasis is ``(1 + sT2) / ((1 + sT1)(1 + sT3))``
    with T1 = 3180 µs, T2 = 318 µs, T3 = 75 µs. Its inverse has one zero
    too many, so an extra pole is placed at 0.45·fs. The filter is causal,
    so it also reverses the phase shift of the phono stage, which matters
    for the sign of the tracking reading.

    Parameters
    ----------
    x : np.ndarray
        One channel of audio captured through a RIAA phono stage.
    fs : float
        Sample rate, Hz.

    Returns
    -------
    np.ndarray
        Audio with flat (velocity) response, normalised to 0 dB at 1 kHz.
    """
    p_extra = 2 * np.pi * 0.45 * fs
    zeros = np.array([-1 / _T_3180, -1 / _T_75])
    poles = np.array([-1 / _T_318, -p_extra])
    gain = (_T_3180 * _T_75) / _T_318 * p_extra
    z, p, k = sig.bilinear_zpk(zeros, poles, gain, fs)
    sos = sig.zpk2sos(z, p, k)
    w1k = 2 * np.pi * 1000.0 / fs
    _, h = sig.sosfreqz(sos, worN=[w1k])
    return sig.sosfilt(sos, x) / abs(h[0])


def riaa_gain_db(f: float) -> float:
    """Return the RIAA playback gain at f (Hz), dB re 1 kHz."""

    def mag(freq: float) -> float:
        s = 2j * np.pi * freq
        return abs((1 + s * _T_318) / ((1 + s * _T_3180) * (1 + s * _T_75)))

    return 20 * math.log10(mag(f) / mag(1000.0))


# ── Spectrum helpers ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Spectrum:
    """Peak-amplitude spectrum of a Hann-windowed signal."""

    freqs: np.ndarray
    amps: np.ndarray

    @classmethod
    def of(cls, x: np.ndarray, fs: float) -> Spectrum:
        """Compute the spectrum of x."""
        w = np.hanning(len(x))
        amps = np.abs(np.fft.rfft(x * w)) * 2.0 / np.sum(w)
        return cls(np.fft.rfftfreq(len(x), 1.0 / fs), amps)

    def peak(self, f: float, search_hz: float) -> tuple[float, float]:
        """Return (amplitude, frequency) of the largest peak within f ± search_hz.

        Parabolic interpolation refines both values between bins.
        """
        m = (self.freqs >= f - search_hz) & (self.freqs <= f + search_hz)
        if not np.any(m):
            return 0.0, f
        idx = int(np.flatnonzero(m)[np.argmax(self.amps[m])])
        idx = max(1, min(len(self.amps) - 2, idx))
        a, b, g = self.amps[idx - 1], self.amps[idx], self.amps[idx + 1]
        den = a - 2 * b + g
        corr = 0.5 * (a - g) / den if den != 0 else 0.0
        amp = max(float(b - 0.25 * (a - g) * corr), 0.0)
        return amp, float(self.freqs[idx] + corr * (self.freqs[1] - self.freqs[0]))


def detect_frequency(
    x: np.ndarray, fs: float, f_nominal: float, search_frac: float = 0.05
) -> float:
    """Return the actual frequency of the tone near f_nominal (REV-23).

    Corrects for turntable speed error and off-nominal cutting frequencies.
    Falls back to f_nominal when no peak is found in the window.
    """
    amp, f = Spectrum.of(x, fs).peak(f_nominal, max(f_nominal * search_frac, 5.0))
    return f if amp > 0 else f_nominal


def db(x: float, floor: float = 1e-12) -> float:
    """Return 20·log10(x), floored."""
    return 20.0 * math.log10(max(x, floor))


# ── Patent signal chain (REV-23) ─────────────────────────────────────────────


def carrier_band(x: np.ndarray, fs: float, f_low: float) -> np.ndarray:
    """Return the carrier and its sidebands: 2 kHz HPF plus f_low notch (block 44)."""
    hpf = zero_phase(sos_hp(fs, 2000.0), x)
    return zero_phase(sos_notch(fs, f_low, Q=20), hpf)


def path_a(x: np.ndarray, fs: float, f_low: float, f_high: float) -> np.ndarray:
    """FM discriminator, blocks 44→52: carrier frequency deviation (Hz) at f_low.

    The Hilbert-transform instantaneous frequency stands in for the axis-
    crossing detector and discriminator; it has no residual phase error at
    f_low, so the hardware phase compensator (block 52) is not needed.
    """
    analytic = sig.hilbert(carrier_band(x, fs, f_low))
    inst_freq = np.diff(np.unwrap(np.angle(analytic)), prepend=0.0) * fs / (2 * np.pi)
    inst_freq[0] = f_high
    return zero_phase(sos_lp(fs, f_low * 2.5), inst_freq - f_high)


def low_tone(x: np.ndarray, fs: float, f_low: float) -> np.ndarray:
    """Return the cleaned low tone (block 54): LPF then band-pass at f_low."""
    y = zero_phase(sos_lp(fs, f_low * 3), x)
    return zero_phase(sos_bp(fs, f_low, f_low * 0.8), y)


def path_b(
    x: np.ndarray, fs: float, f_low: float, quadrature: bool = False
) -> np.ndarray:
    """Square-wave reference from the low tone, blocks 54→57→56.

    With ``quadrature=True`` the reference is shifted 90° (tracing mode).
    """
    ref = low_tone(x, fs, f_low)
    if quadrature:
        ref = np.imag(sig.hilbert(ref))
    sq = np.sign(ref)
    sq[sq == 0] = 1.0
    return sq


def chopper_dc(
    deviation: np.ndarray, square: np.ndarray, fs: float, f_low: float
) -> float:
    """Chopper (block 58) and LPF (block 60): DC of deviation × square.

    The LPF cut-off is f_low/40 (about 40 cycles), as in the patent hardware.
    The first quarter is skipped as filter transient. For a sinusoidal
    deviation of amplitude F and phase φ the DC equals (2/π)·F·cos φ.
    """
    dc = zero_phase(sos_lp(fs, f_low / 40), deviation * square)
    return float(np.mean(dc[len(dc) // 4 :]))


def angle_from_fm(
    F_signed_hz: float,
    radius_m: float,
    peak_vel: float,
    theta_r_deg: float,
    f_carrier: float,
    rpm: float,
) -> float:
    """Playback angle from the signed FM deviation (patent col. 3-4).

    θP = arctan[tan θR + C·R·F / V],  C = 2π·rpm / (60·f_carrier·cos θR).

    Parameters
    ----------
    F_signed_hz : float
        Signed in-phase FM deviation of the carrier, Hz (peak).
    radius_m, peak_vel : float
        Groove radius (m) and peak velocity of the low tone (m/s).
    theta_r_deg : float
        Recording angle θR, degrees (0 for lateral bands).
    f_carrier, rpm : float
        Carrier frequency (Hz) and turntable speed.

    Returns
    -------
    float
        Playback angle θP in degrees (horizontal tracking angle for θR = 0).
    """
    th = math.radians(theta_r_deg)
    C = 2.0 * math.pi * rpm / (60.0 * f_carrier * math.cos(th))
    return math.degrees(math.atan(math.tan(th) + C * radius_m * F_signed_hz / peak_vel))


def fm_from_angle(
    angle_deg: float,
    radius_m: float,
    peak_vel: float,
    theta_r_deg: float,
    f_carrier: float,
    rpm: float,
) -> float:
    """Inverse of :func:`angle_from_fm`: FM deviation (Hz) for a playback angle."""
    th = math.radians(theta_r_deg)
    C = 2.0 * math.pi * rpm / (60.0 * f_carrier * math.cos(th))
    return (
        peak_vel * (math.tan(math.radians(angle_deg)) - math.tan(th)) / (C * radius_m)
    )


# ── Lock-in phasors ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Phasor:
    """Coherently averaged phasor of a signal relative to the low tone.

    Attributes
    ----------
    value : complex
        Mean phasor; real part in phase with the low tone.
    sigma : float
        Standard error of the mean (same units as ``value``).
    n_segments : int
        Number of segments averaged.
    """

    value: complex
    sigma: float
    n_segments: int

    @property
    def magnitude(self) -> float:
        """Phasor magnitude."""
        return abs(self.value)

    @property
    def phase_deg(self) -> float:
        """Phase lead relative to the low tone, degrees."""
        return math.degrees(math.atan2(self.value.imag, self.value.real))

    @property
    def snr_db(self) -> float:
        """Magnitude over standard error, dB."""
        return db(self.magnitude) - db(max(self.sigma, 1e-9))


def relative_phasor(
    x: np.ndarray,
    reference: np.ndarray,
    fs: float,
    f: float,
    seg_seconds: float = 1.0,
) -> Phasor:
    """Lock-in phasor of x at f, expressed relative to the reference tone's phase.

    This is the REV-20 coherent estimator: each segment's phasor is rotated
    by the reference phasor's phase, then the complex values are averaged,
    so noise averages out instead of being rectified.
    """
    t = np.arange(len(x)) / fs
    lo = np.exp(-2j * np.pi * f * t)
    seg = max(int(fs * seg_seconds), int(20 * fs / f))
    vals = []
    for i in range(max(1, len(x) // seg)):
        sl = slice(i * seg, (i + 1) * seg)
        n = len(x[sl])
        if n < seg // 2:
            continue
        px = 2.0 / n * np.dot(x[sl], lo[sl])
        pr = 2.0 / n * np.dot(reference[sl], lo[sl])
        vals.append(px * np.conj(pr) / abs(pr) if abs(pr) > 1e-15 else px)
    arr = np.array(vals) if vals else np.array([0j])
    mean = complex(np.mean(arr))
    sigma = float(np.std(arr) / math.sqrt(len(arr))) if len(arr) > 1 else abs(mean)
    return Phasor(mean, sigma, len(arr))


def am_envelope(x: np.ndarray, fs: float, f_low: float, f_high: float) -> np.ndarray:
    """Relative amplitude modulation of the carrier, a(t)/mean(a) − 1."""
    bw = min(7.0 * f_low, 2.0 * (f_high - 1.5 * f_low))
    band = zero_phase(sos_bp(fs, f_high, bw), carrier_band(x, fs, f_low))
    env = np.abs(sig.hilbert(band))
    core = env[len(env) // 20 : -len(env) // 20 or None]
    mean = float(np.mean(core)) if len(core) else 1.0
    return env / max(mean, 1e-15) - 1.0


# ── Spectral IMD and harmonics ───────────────────────────────────────────────


def sidebands(
    x: np.ndarray, fs: float, f_low: float, f_high: float, orders: int = 3
) -> dict:
    """REW-style intermodulation sidebands of the carrier.

    REW names the sideband at ``f_high ∓ n·f_low`` as ``d(n+1)L`` / ``d(n+1)H``.

    Returns
    -------
    dict
        ``carrier_dbfs``, ``carrier_hz``, ``imd_pct`` (root-sum-square of all
        sidebands over the carrier, SMPTE/IEC style) and ``bands``, a list of
        ``{name, order, side, freq_hz, pct, dbc}``.
    """
    spec = Spectrum.of(x, fs)
    search = max(3.0, 0.004 * f_high)
    car, car_f = spec.peak(f_high, search)
    car = max(car, 1e-15)
    out = []
    total = 0.0
    for n in range(1, orders + 1):
        for side, sign in (("L", -1), ("H", +1)):
            a, f = spec.peak(car_f + sign * n * f_low, search)
            total += a * a
            out.append(
                {
                    "name": f"d{n + 1}{side}",
                    "order": n,
                    "side": side,
                    "freq_hz": f,
                    "pct": 100.0 * a / car,
                    "dbc": db(a / car),
                }
            )
    return {
        "carrier_dbfs": db(car),
        "carrier_hz": car_f,
        "imd_pct": 100.0 * math.sqrt(total) / car,
        "bands": out,
    }


def harmonics(x: np.ndarray, fs: float, f_low: float, n_max: int = 5) -> dict:
    """Harmonics of the low tone, measured below the carrier band.

    Returns
    -------
    dict
        ``fundamental_dbfs``, ``thd_pct`` and ``by_order`` {n: dBc} for n = 2…n_max.
    """
    y = zero_phase(sos_lp(fs, min(f_low * (n_max + 1.5), 0.4 * fs)), x)
    spec = Spectrum.of(y, fs)
    fund, f1 = spec.peak(f_low, max(3.0, 0.01 * f_low))
    fund = max(fund, 1e-15)
    by_order = {}
    tot = 0.0
    for n in range(2, n_max + 1):
        a, _ = spec.peak(n * f1, max(3.0, 0.01 * f_low))
        by_order[n] = db(a / fund)
        tot += a * a
    return {
        "fundamental_dbfs": db(fund),
        "thd_pct": 100.0 * math.sqrt(tot) / fund,
        "by_order": by_order,
    }


def fm_sideband_ratio(F_hz: float, f_low: float) -> float:
    """First FM sideband over carrier, J1(β)/J0(β) with β = F/f_low."""
    beta = abs(F_hz) / f_low
    return float(abs(special.jv(1, beta) / special.jv(0, beta)))
