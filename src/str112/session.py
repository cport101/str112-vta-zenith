# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Top-level API: analyse one or more captures into a SessionReport.

Pseudo-code::

    report = analyse_captures(inputs, arm, options)
        for each input (path, optional band label):
            audio, fs = load_capture(path, eq)          inverse RIAA if eq='riaa'
            if label given:   segments = [whole file → label]
            else:             segments = find_bands(audio)   content-based
            for each segment with a band:
                result = analyse_band(segment audio, band, geometric error at r)
        diagnosis = diagnose(results, arm)     zenith, VTA, findings, procedure
        return SessionReport(meta, settings, results, diagnosis)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
from dataclasses import asdict, dataclass, field

import numpy as np
import soundfile as sf

from . import __version__
from .analysis import BandResult, analyse_band
from .bands import THETA_R_VERTICAL_DEG, BandSpec
from .diagnose import Diagnosis, diagnose
from .dsp import inverse_riaa
from .geometry import ArmGeometry, CartridgeMount
from .identify import Segment, find_bands


@dataclass(frozen=True)
class Options:
    """Analysis options (all have command-line equivalents).

    Attributes
    ----------
    eq : {'flat', 'riaa'}
        'riaa' undoes RIAA equalisation of the capture.
    rpm : float
        Turntable speed.
    swap_channels : bool
        L and R are reversed in the capture.
    hta_sign : float
        +1 or −1, horizontal sign convention.
    theta_r_vertical_deg : float
        θR for vertical bands.
    level_offset : str or None
        Band level of the quietest band when a file holds a single
        unlabelled band (default '+6dB').
    min_band_seconds : float
        Shortest run accepted by the band finder.
    """

    eq: str = "flat"
    rpm: float = 33.333
    swap_channels: bool = False
    hta_sign: float = 1.0
    theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG
    min_band_seconds: float = 4.0


@dataclass
class CaptureInfo:
    """Facts about one input file."""

    path: str
    sha256: str
    sample_rate_hz: float
    duration_s: float
    channels: int
    peak_dbfs: float
    segments: list = field(default_factory=list)


@dataclass
class SessionReport:
    """Complete result of one analysis run."""

    tool: str
    version: str
    created_utc: str
    run_id: str
    tag: str
    arm: ArmGeometry
    options: Options
    captures: list
    bands: list
    diagnosis: Diagnosis
    cartridge: dict = field(default_factory=dict)
    config_file: str | None = None
    synthetic: dict | None = None

    def to_dict(self) -> dict:
        """Return a JSON-ready dict."""
        return {
            "schema": "str112-vta-zenith/1",
            "tool": self.tool,
            "version": self.version,
            "created_utc": self.created_utc,
            "run_id": self.run_id,
            "tag": self.tag,
            "arm": {
                **asdict(self.arm),
                "null_radii_mm": self.arm.null_radii_mm(),
                "vta_deg_per_mm": self.arm.vta_deg_per_mm,
            },
            "cartridge": dict(self.cartridge),
            "config_file": self.config_file,
            "synthetic": self.synthetic,
            "options": asdict(self.options),
            "captures": [asdict(c) for c in self.captures],
            "bands": [b.to_dict() for b in self.bands],
            "diagnosis": self.diagnosis.to_dict(),
        }


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_capture(path: str, eq: str = "flat") -> tuple[np.ndarray, float, CaptureInfo]:
    """Read a stereo WAV/FLAC capture.

    Parameters
    ----------
    path : str
        Audio file (anything libsndfile reads).
    eq : {'flat', 'riaa'}
        'riaa' applies the inverse RIAA filter to both channels.

    Returns
    -------
    audio : np.ndarray
        Shape (n, 2), float64.
    fs : float
    info : CaptureInfo

    Raises
    ------
    ValueError
        If the file is not stereo.
    """
    data, fs = sf.read(path, dtype="float64", always_2d=True)
    if data.shape[1] < 2:
        raise ValueError(
            f"{path}: needs a stereo capture (found {data.shape[1]} channel)."
        )
    data = data[:, :2]
    peak = float(np.max(np.abs(data)))
    info = CaptureInfo(
        path=path,
        sha256=_sha256(path),
        sample_rate_hz=float(fs),
        duration_s=len(data) / fs,
        channels=2,
        peak_dbfs=20 * np.log10(max(peak, 1e-12)),
    )
    if eq == "riaa":
        data = np.column_stack([inverse_riaa(data[:, i], fs) for i in (0, 1)])
    return data, float(fs), info


def analyse_audio(
    audio: np.ndarray,
    fs: float,
    arm: ArmGeometry,
    options: Options,
    band: BandSpec | None = None,
    source: str = "",
) -> tuple[list[BandResult], list[Segment]]:
    """Analyse one stereo capture (already loaded and equalised).

    With ``band`` given the whole capture is treated as that band (1 s is
    trimmed from each end). Otherwise bands are found by content.
    """
    if band is not None:
        trim = int(fs)
        seg = audio[trim:-trim] if len(audio) > 4 * trim else audio
        segs = [
            Segment(
                trim / fs,
                (trim + len(seg)) / fs,
                band.modulation,
                int(band.f_low),
                0.0,
                band,
            )
        ]
    else:
        segs = find_bands(
            audio, fs, options.min_band_seconds, options.theta_r_vertical_deg
        )
    results = []
    for s in segs:
        if s.spec is None:
            continue
        a = audio[int(s.start_s * fs) : int(s.end_s * fs)]
        geo = (
            arm.tracking_error_deg(s.spec.groove_radius_m)
            if s.spec.modulation == "lateral"
            else None
        )
        results.append(
            analyse_band(
                a,
                fs,
                s.spec,
                source=source,
                start_s=s.start_s,
                rpm=options.rpm,
                swap_channels=options.swap_channels,
                hta_sign=options.hta_sign,
                geometric_error_deg=geo,
                identified_by="user" if band is not None else "auto",
            )
        )
    return results, segs


def analyse_captures(
    inputs: list[tuple[str, BandSpec | None]],
    arm: ArmGeometry | None = None,
    options: Options | None = None,
    tag: str = "vta-zenith",
    run_id: str = "",
    cartridge: dict | None = None,
    config_file: str | None = None,
    synthetic: dict | None = None,
    mount: CartridgeMount | None = None,
) -> SessionReport:
    """Analyse one or more captures and diagnose the set-up.

    Parameters
    ----------
    inputs : list of (path, BandSpec or None)
        Each file with its band, or None to find bands by content.
    arm : ArmGeometry, optional
        Defaults to the Kuzma 313 Baerwald set-up.
    options : Options, optional
    tag : str
        Label used in output file names.
    run_id : str
        Calibration run id (free text).
    cartridge : dict, optional
        Cartridge attributes to copy into the reports (from a config file).
    config_file : str, optional
        Path of the configuration used, for the record.
    synthetic : dict, optional
        For demo runs: the planted errors. Reports then say plainly that the
        input is a synthetic signal, not a recording.
    mount : CartridgeMount, optional
        Headshell screw spacing and stylus position; zenith corrections are
        also given as screw moves (default ½-inch mount, inner screw fixed).

    Returns
    -------
    SessionReport
    """
    arm = arm or ArmGeometry()
    options = options or Options()
    captures, bands, notes = [], [], []
    for path, spec in inputs:
        audio, fs, info = load_capture(path, options.eq)
        res, segs = analyse_audio(
            audio, fs, arm, options, spec, source=os.path.basename(path)
        )
        info.segments = [
            {
                "start_s": s.start_s,
                "end_s": s.end_s,
                "modulation": s.modulation,
                "tone_hz": s.tone,
                "level_dbfs": s.level_dbfs,
                "band": s.spec.label if s.spec else None,
                "reason": s.reason,
            }
            for s in segs
        ]
        if info.peak_dbfs > -0.1:
            notes.append(
                f"{info.path}: peak {info.peak_dbfs:.2f} dBFS, capture may be clipped."
            )
        if not res:
            notes.append(f"{os.path.basename(path)}: no STR-112 two-tone band found.")
        captures.append(info)
        bands.extend(res)
    bands.sort(key=lambda b: (b.spec.modulation != "lateral", -b.spec.groove_radius_m))
    now = dt.datetime.now(dt.timezone.utc)
    return SessionReport(
        tool="str112-vta-zenith",
        version=__version__,
        created_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        run_id=run_id or now.strftime("%Y%m%dT%H%M%SZ"),
        tag=tag,
        arm=arm,
        options=options,
        captures=captures,
        bands=bands,
        diagnosis=diagnose(bands, arm, notes, options.eq, mount),
        cartridge=dict(cartridge or {}),
        config_file=config_file,
        synthetic=synthetic,
    )
