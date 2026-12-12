# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Find and identify STR-112 bands in a capture by their content.

Bands are recognised from what they contain, not from level gaps (which
split bands on in-track level dips, as seen in earlier runs):

* low tone: 200 Hz or 400 Hz, at least 10 dB above the other;
* carrier: a 4 kHz tone present with the low tone;
* modulation: the low tone is in phase in L and R (lateral) or in
  opposite phase (vertical);
* level: within one (modulation, tone) group, bands are ranked by the
  low-tone level and labelled +6, +9, +12, (+15) dB from the quietest,
  in 3 dB steps.

Pseudo-code::

    for each 0.5 s block:
        classify block → (modulation, tone, level) or None
    join consecutive blocks with the same class and level (±1.5 dB)
    drop runs shorter than min_seconds; trim one block at each edge
    for each (modulation, tone) group:
        index = round((level − quietest level) / 3 dB) → +6/+9/+12/+15 dB
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .bands import BAND_TABLE, THETA_R_VERTICAL_DEG, BandSpec, band_spec

BLOCK_S = 0.5
LEVEL_STEP_DB = 3.0


@dataclass(frozen=True)
class Segment:
    """A run of blocks with one band's content.

    Attributes
    ----------
    start_s, end_s : float
        Span in the capture, seconds (edges already trimmed).
    modulation : str
    tone : int
    level_dbfs : float
        Mean low-tone level, dBFS.
    spec : BandSpec or None
        Assigned band, or None if the segment could not be labelled.
    reason : str
        Why the segment was not used (empty when it was).
    """

    start_s: float
    end_s: float
    modulation: str
    tone: int
    level_dbfs: float
    spec: BandSpec | None = None
    reason: str = ""


def _block_class(blk: np.ndarray, fs: float) -> tuple[str, int, float] | None:
    """Return (modulation, tone, level dBFS) for one stereo block, or None."""
    w = np.hanning(len(blk))
    norm = 2.0 / np.sum(w)
    specs = [np.fft.rfft(blk[:, i] * w) * norm for i in (0, 1)]
    f = np.fft.rfftfreq(len(blk), 1.0 / fs)

    def peak(s: np.ndarray, fc: float, bw: float) -> complex:
        m = (f >= fc - bw) & (f <= fc + bw)
        idx = np.flatnonzero(m)
        return complex(s[idx[np.argmax(np.abs(s[idx]))]])

    res = []
    for s in specs:
        a200, a400 = abs(peak(s, 200.0, 8.0)), abs(peak(s, 400.0, 12.0))
        car = abs(peak(s, 4000.0, 150.0))
        floor = float(np.median(np.abs(s[(f > 1000) & (f < 6000)]))) + 1e-15
        res.append((a200, a400, car, floor))
    a200 = sum(r[0] for r in res)
    a400 = sum(r[1] for r in res)
    if max(a200, a400) < 10**0.5 * min(a200, a400) + 1e-12:
        return None  # neither tone dominates by 10 dB
    tone = 400 if a400 > a200 else 200
    bw = 12.0 if tone == 400 else 8.0
    pl, pr = peak(specs[0], tone, bw), peak(specs[1], tone, bw)
    if min(abs(pl), abs(pr)) < abs(max(pl, pr, key=abs)) * 10 ** (-10 / 20):
        return None  # single-channel band
    for _, _, car, floor in res:
        if car < 30 * floor:
            return None  # no carrier
    dphi = abs(math.degrees(np.angle(pr * np.conj(pl))))
    if dphi < 45:
        mod = "lateral"
    elif dphi > 135:
        mod = "vertical"
    else:
        return None
    level = 20 * math.log10(0.5 * (abs(pl) + abs(pr)) + 1e-15)
    return mod, tone, level


def find_bands(
    audio: np.ndarray,
    fs: float,
    min_seconds: float = 4.0,
    theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG,
) -> list[Segment]:
    """Find the two-tone bands in a stereo capture.

    Parameters
    ----------
    audio : np.ndarray
        Shape (n, 2), flat response.
    fs : float
        Sample rate, Hz.
    min_seconds : float
        Shortest run accepted as a band.
    theta_r_vertical_deg : float
        θR for vertical bands.

    Returns
    -------
    list of Segment
        In capture order. Segments with ``spec is None`` were found but not
        used; ``reason`` says why.
    """
    n = int(BLOCK_S * fs)
    classes = [
        _block_class(audio[i : i + n], fs) for i in range(0, len(audio) - n + 1, n)
    ]

    runs: list[list] = []  # [start_block, end_block, mod, tone, [levels]]
    for i, c in enumerate(classes):
        if c is None:
            continue
        mod, tone, lvl = c
        if runs:
            r = runs[-1]
            if (
                r[1] == i - 1
                and r[2] == mod
                and r[3] == tone
                and abs(lvl - np.median(r[4])) < 1.5
            ):
                r[1] = i
                r[4].append(lvl)
                continue
        runs.append([i, i, mod, tone, [lvl]])

    segs: list[Segment] = []
    for b0, b1, mod, tone, lvls in runs:
        b0t, b1t = b0 + 1, b1 - 1  # trim edge blocks
        if (b1t - b0t + 1) * BLOCK_S < min_seconds:
            continue
        segs.append(
            Segment(
                b0t * BLOCK_S,
                (b1t + 1) * BLOCK_S,
                mod,
                tone,
                float(np.median(lvls[1:-1])),
            )
        )

    out: list[Segment] = []
    groups: dict[tuple[str, int], list[Segment]] = {}
    for s in segs:
        groups.setdefault((s.modulation, s.tone), []).append(s)
    labelled: dict[int, Segment] = {}
    for (mod, tone), group in groups.items():
        levels = list(BAND_TABLE[mod][tone])
        quietest = min(s.level_dbfs for s in group)
        taken: dict[str, Segment] = {}
        for s in group:
            idx = round((s.level_dbfs - quietest) / LEVEL_STEP_DB)
            if idx >= len(levels):
                labelled[id(s)] = Segment(
                    **{**s.__dict__, "reason": "level above table"}
                )
                continue
            lvl = levels[idx]
            prev = taken.get(lvl)
            if prev is None or (s.end_s - s.start_s) > (prev.end_s - prev.start_s):
                if prev is not None:
                    labelled[id(prev)] = Segment(
                        **{**prev.__dict__, "spec": None, "reason": f"duplicate {lvl}"}
                    )
                taken[lvl] = s
                labelled[id(s)] = Segment(
                    **{
                        **s.__dict__,
                        "spec": band_spec(mod, tone, lvl, theta_r_vertical_deg),
                    }
                )
            else:
                labelled[id(s)] = Segment(
                    **{**s.__dict__, "reason": f"duplicate {lvl}"}
                )
    for s in segs:
        out.append(labelled[id(s)])
    return out
