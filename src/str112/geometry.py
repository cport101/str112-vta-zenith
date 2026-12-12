# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Pivoted tonearm geometry: tracking error, alignments and VTA lever.

Sign convention
---------------
Tracking error is ``asin((r² + L² − d²) / (2·L·r)) − β`` (degrees), where
``L`` is the effective length, ``d = L − overhang`` the pivot-to-spindle
distance and ``β`` the offset angle. It is zero at the two null radii,
positive outside the outer null and negative between the nulls.

A positive error means the stylus needs *more* offset: rotating the
cartridge front toward the spindle (toe-in) reduces it. Zenith error
``z`` is defined with the same sign, so a measured horizontal angle of
``g(r) + z`` means "rotate the stylus z degrees toe-in".

Examples
--------
>>> arm = ArmGeometry()  # Kuzma Stogi REF 313, Baerwald as set up by Charles
>>> round(arm.tracking_error_deg(0.121), 2)
0.0
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# IEC 98 groove radii (mm) used by the classic alignments.
IEC_INNER_MM = 60.325
IEC_OUTER_MM = 146.05

# Null radii (mm) of the common alignments for the IEC groove range.
ALIGNMENT_NULLS_MM = {
    "baerwald": (66.0, 120.9),
    "lofgren-b": (70.3, 116.6),
    "stevenson": (60.325, 117.42),
}


@dataclass(frozen=True)
class ArmGeometry:
    """Effective geometry of a pivoted tonearm.

    Attributes
    ----------
    effective_length_mm : float
        Pivot-to-stylus distance L, mm.
    offset_deg : float
        Offset angle β, degrees.
    overhang_mm : float
        Overhang L − d, mm.
    name : str
        Free-text label for reports.
    """

    effective_length_mm: float = 313.0
    offset_deg: float = 17.4
    overhang_mm: float = 13.0
    name: str = "Kuzma Stogi REF 313, Baerwald (66/121 mm)"

    @property
    def mounting_distance_mm(self) -> float:
        """Pivot-to-spindle distance d, mm."""
        return self.effective_length_mm - self.overhang_mm

    def tracking_error_deg(
        self, radius_m: float, overhang_mm: float | None = None
    ) -> float:
        """Return the geometric tracking error at a groove radius.

        Parameters
        ----------
        radius_m : float
            Groove radius, m.
        overhang_mm : float, optional
            Overhang to use instead of ``self.overhang_mm``.

        Returns
        -------
        float
            Tracking error in degrees (sign convention in the module notes).
        """
        L = self.effective_length_mm
        d = L - (self.overhang_mm if overhang_mm is None else overhang_mm)
        r = radius_m * 1000.0
        arg = (r * r + L * L - d * d) / (2.0 * L * r)
        return math.degrees(math.asin(max(-1.0, min(1.0, arg)))) - self.offset_deg

    def d_error_d_overhang(self, radius_m: float, step_mm: float = 0.05) -> float:
        """Return ∂(tracking error)/∂(overhang) at a radius, degrees per mm."""
        o = self.overhang_mm
        hi = self.tracking_error_deg(radius_m, o + step_mm)
        lo = self.tracking_error_deg(radius_m, o - step_mm)
        return (hi - lo) / (2.0 * step_mm)

    def null_radii_mm(self) -> tuple[float, float] | None:
        """Return the two null radii (mm) of this geometry, or None."""
        L, d = self.effective_length_mm, self.mounting_distance_mm
        s = 2.0 * L * math.sin(math.radians(self.offset_deg))  # r1 + r2
        p = L * L - d * d  # r1 · r2
        disc = s * s - 4.0 * p
        if disc < 0:
            return None
        root = math.sqrt(disc)
        return (s - root) / 2.0, (s + root) / 2.0

    @property
    def vta_deg_per_mm(self) -> float:
        """Change of arm angle per mm of pivot height, degrees."""
        return math.degrees(1.0 / self.effective_length_mm)


def geometry_from_nulls(
    effective_length_mm: float, r1_mm: float, r2_mm: float, name: str = ""
) -> ArmGeometry:
    """Build the geometry that puts the nulls at r1 and r2.

    Uses ``L² − d² = r1·r2`` and ``sin β = (r1 + r2) / (2L)``.
    """
    L = effective_length_mm
    d = math.sqrt(L * L - r1_mm * r2_mm)
    beta = math.degrees(math.asin((r1_mm + r2_mm) / (2.0 * L)))
    return ArmGeometry(
        effective_length_mm=L,
        offset_deg=beta,
        overhang_mm=L - d,
        name=name or f"{L:.0f} mm, nulls {r1_mm:.1f}/{r2_mm:.1f} mm",
    )


def geometry_from_alignment(effective_length_mm: float, alignment: str) -> ArmGeometry:
    """Build the geometry for a named alignment (baerwald, lofgren-b, stevenson).

    Raises
    ------
    ValueError
        If the alignment name is unknown.
    """
    key = alignment.lower()
    if key not in ALIGNMENT_NULLS_MM:
        raise ValueError(
            f"Unknown alignment '{alignment}'. Choose from "
            f"{sorted(ALIGNMENT_NULLS_MM)}."
        )
    r1, r2 = ALIGNMENT_NULLS_MM[key]
    return geometry_from_nulls(
        effective_length_mm, r1, r2, name=f"{effective_length_mm:.0f} mm, {alignment}"
    )
