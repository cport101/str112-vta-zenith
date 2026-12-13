# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""CBS STR-112 band table and band specifications.

The STR-112 bands used here are the two-tone intermodulation bands of
Side B: a low tone (400 Hz or 200 Hz) plus a 4 kHz carrier, cut either
laterally (record groups 2B and 4B, tracks B2-B5 and B10-B13: horizontal
tracking) or vertically (groups 3B and 5B, the latter printed '3B' on the
record, tracks B7-B9 and B15-B17: vertical tracking). Band 1B (B1) is the
carrier-only reference and the +18 dB lateral tracks (B6, B14) are not in
the table; see folio/ for the full track map. Peak velocities and groove
radii come from White & Gust (1979), Table 2, as used by the VTA analyzer
REV-23. The 200 Hz velocities are constant-displacement estimates (half the
400 Hz value).

Examples
--------
>>> spec = parse_band("lat400+9")
>>> spec.modulation, spec.f_low, spec.groove_radius_m
('lateral', 400.0, 0.135)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Recording angles θR (degrees).
THETA_R_VERTICAL_DEG = 16.5  # White & Gust (1979), measured with 11 pickups
THETA_R_LATERAL_DEG = 0.0  # standard lateral cut

F_CARRIER_HZ = 4000.0

# {modulation: {tone_pair: {level: (peak_vel m/s, groove_radius m)}}}
BAND_TABLE: dict[str, dict[int, dict[str, tuple[float, float]]]] = {
    "lateral": {  # groups 2B (B2-B5) and 4B (B10-B13) → horizontal angle, zenith
        400: {
            "+6dB": (0.0563, 0.138),
            "+9dB": (0.0796, 0.135),
            "+12dB": (0.1126, 0.132),
            "+15dB": (0.1592, 0.128),
        },
        200: {
            "+6dB": (0.02815, 0.100),
            "+9dB": (0.03980, 0.097),
            "+12dB": (0.05630, 0.094),
            "+15dB": (0.07960, 0.089),
        },
    },
    "vertical": {  # groups 3B (B7-B9) and 5B (B15-B17) → vertical angle, VTA
        400: {
            "+6dB": (0.0563, 0.114),
            "+9dB": (0.0796, 0.110),
            "+12dB": (0.1126, 0.105),
        },
        200: {
            "+6dB": (0.02815, 0.077),
            "+9dB": (0.03980, 0.072),
            "+12dB": (0.05630, 0.067),
        },
    },
}

_BAND_RE = re.compile(
    r"^\s*(lat|lateral|h|vert|vertical|v)\s*[:_-]?\s*(200|400)\s*[:_]?\s*"
    r"(\+?\d{1,2})\s*(db)?\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BandSpec:
    """Physical description of one STR-112 band.

    Attributes
    ----------
    modulation : {'lateral', 'vertical'}
        Lateral bands measure the horizontal tracking angle (zenith),
        vertical bands the vertical tracking angle (VTA).
    f_low : float
        Nominal low (modulating) tone, Hz.
    f_carrier : float
        Nominal carrier, Hz.
    level : str
        Band level label, e.g. ``'+9dB'``.
    peak_vel : float
        Peak groove velocity of the low tone, m/s.
    groove_radius_m : float
        Groove radius of the band, m.
    theta_r_deg : float
        Recording angle θR, degrees (0 for lateral).
    """

    modulation: str
    f_low: float
    f_carrier: float
    level: str
    peak_vel: float
    groove_radius_m: float
    theta_r_deg: float

    @property
    def label(self) -> str:
        """Short label such as ``lat400+9``."""
        prefix = "lat" if self.modulation == "lateral" else "vert"
        return f"{prefix}{int(self.f_low)}{self.level.replace('dB', '')}"

    @property
    def level_db(self) -> float:
        """Band level as a number, e.g. 9.0."""
        return float(self.level.replace("dB", ""))


def band_spec(
    modulation: str,
    tone: int,
    level: str,
    theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG,
) -> BandSpec:
    """Look up one band in the STR-112 table.

    Parameters
    ----------
    modulation : {'lateral', 'vertical'}
    tone : {200, 400}
        Low tone of the band, Hz.
    level : str
        Band level, e.g. ``'+6dB'``.
    theta_r_vertical_deg : float, optional
        θR used for vertical bands (default 16.5°).

    Returns
    -------
    BandSpec

    Raises
    ------
    ValueError
        If the combination is not on the record.
    """
    try:
        peak_vel, radius = BAND_TABLE[modulation][int(tone)][level]
    except KeyError as exc:
        raise ValueError(
            f"No STR-112 band {modulation} {tone}+4000 {level}. "
            f"Valid levels: {list(BAND_TABLE.get(modulation, {}).get(tone, {}))}"
        ) from exc
    theta_r = THETA_R_LATERAL_DEG if modulation == "lateral" else theta_r_vertical_deg
    return BandSpec(
        modulation=modulation,
        f_low=float(tone),
        f_carrier=F_CARRIER_HZ,
        level=level,
        peak_vel=peak_vel,
        groove_radius_m=radius,
        theta_r_deg=theta_r,
    )


def parse_band(
    text: str, theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG
) -> BandSpec:
    """Parse a band label such as ``lat400+9`` or ``vertical:200:+12dB``.

    Parameters
    ----------
    text : str
        ``<lat|vert><200|400><+level>``; separators and the ``dB`` suffix
        are optional.
    theta_r_vertical_deg : float, optional
        θR used for vertical bands.

    Returns
    -------
    BandSpec

    Raises
    ------
    ValueError
        If the text cannot be parsed or names a band that does not exist.
    """
    m = _BAND_RE.match(text)
    if not m:
        raise ValueError(
            f"Cannot parse band '{text}'. Use e.g. lat400+9, vert400+6, lat200+15."
        )
    mod = "lateral" if m.group(1).lower() in ("lat", "lateral", "h") else "vertical"
    level = f"+{int(m.group(3).lstrip('+'))}dB"
    return band_spec(mod, int(m.group(2)), level, theta_r_vertical_deg)


def all_bands(theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG) -> list[BandSpec]:
    """Return every band in the table, lateral first, outer radius first."""
    out = [
        band_spec(mod, tone, level, theta_r_vertical_deg)
        for mod, tones in BAND_TABLE.items()
        for tone, levels in tones.items()
        for level in levels
    ]
    return sorted(out, key=lambda b: (b.modulation != "lateral", -b.groove_radius_m))


def band_table_text() -> str:
    """Return the band table as aligned plain text (for ``--list-bands``)."""
    lines = [
        f"{'BAND':<10} {'MODULATION':<10} {'TONES':<10} "
        f"{'PEAK_VEL m/s':>12} {'RADIUS mm':>10} {'θR °':>6}"
    ]
    for b in all_bands():
        lines.append(
            f"{b.label:<10} {b.modulation:<10} {int(b.f_low)}+4000  "
            f"{b.peak_vel:>12.5f} {b.groove_radius_m * 1000:>10.0f} "
            f"{b.theta_r_deg:>6.1f}"
        )
    return "\n".join(lines)
