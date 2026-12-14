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


SCREW_SPACING_MM = 12.7  # standard ½-inch mount
STYLUS_FORWARD_MM = 9.5  # stylus ahead of the screw line; measure your cartridge


@dataclass(frozen=True)
class CartridgeMount:
    """How the cartridge is pivoted in the headshell for a sweep.

    Attributes
    ----------
    screw_spacing_mm : float
        Distance between the two mounting screws (12.7 mm on a ½-inch mount).
    fixed_screw : {'inner', 'outer'}
        The screw that stays put and acts as the pivot. 'inner' is the
        spindle side. Keeping the inner screw fixed moves the stylus least.
    stylus_forward_mm : float
        Distance from the line through the screws forward to the stylus tip.
        It only sets the small overhang shift and a ~3 % scale term.
    """

    screw_spacing_mm: float = SCREW_SPACING_MM
    fixed_screw: str = "inner"
    stylus_forward_mm: float = STYLUS_FORWARD_MM

    def __post_init__(self) -> None:
        """Validate the values."""
        if self.fixed_screw not in ("inner", "outer"):
            raise ValueError(f"fixed_screw must be inner or outer: {self.fixed_screw}")
        if self.screw_spacing_mm <= 0 or self.stylus_forward_mm < 0:
            raise ValueError("screw spacing must be > 0 and stylus distance ≥ 0")

    @property
    def moving_screw(self) -> str:
        """The screw that is moved."""
        return "outer" if self.fixed_screw == "inner" else "inner"

    def toe_deg(self, toe_mm: float) -> float:
        """Cartridge rotation for a movement ``toe_mm`` at the moving screw."""
        return math.degrees(math.atan(toe_mm / self.screw_spacing_mm))

    def toe_mm(self, toe_deg: float) -> float:
        """Movement at the moving screw for a cartridge rotation, mm."""
        return self.screw_spacing_mm * math.tan(math.radians(toe_deg))

    def _lever(self, arm: ArmGeometry) -> tuple[float, float]:
        """Return (ΔL per radian, ∂(D·n) per radian) for this mount and arm."""
        fy = self.screw_spacing_mm / 2 * (1 if self.fixed_screw == "inner" else -1)
        a = self.stylus_forward_mm
        b = math.radians(arm.offset_deg)
        return (
            fy * math.cos(b) - a * math.sin(b),
            fy * math.sin(b) + a * math.cos(b),
        )

    def beta_per_toe(self, arm: ArmGeometry) -> float:
        """Offset change per degree of cartridge rotation (≈ 0.96–0.97)."""
        return 1.0 - self._lever(arm)[1] / arm.effective_length_mm

    def step(self, toe_mm: float, arm: ArmGeometry) -> tuple[float, float, float]:
        """Return (rotation φ °, offset change Δβ °, length change ΔL mm).

        ``toe_mm`` > 0 is toe-in (front of the cartridge toward the spindle).
        """
        phi = self.toe_deg(toe_mm)
        dl = self._lever(arm)[0] * math.radians(phi)
        return phi, phi * self.beta_per_toe(arm), dl

    def screw_direction(self, toe_mm: float) -> str:
        """Plain words for moving the screw by ``toe_mm`` (+ = toe-in)."""
        toe = "toe-in" if toe_mm > 0 else "toe-out"
        fwd = (toe_mm > 0) == (self.moving_screw == "outer")
        way = "forward (away from the arm pivot)" if fwd else "back (toward the pivot)"
        return f"{toe}: move the {self.moving_screw} screw {way}"

    def neutral_pivot_mm(self, arm: ArmGeometry) -> float:
        """Point on the screw line to rotate about so overhang stays put, mm.

        Measured from the midpoint between the screws toward the inner
        (spindle-side) screw: ``a · tan β``.
        """
        return self.stylus_forward_mm * math.tan(math.radians(arm.offset_deg))

    def _pivot_rotation(
        self, pivot_mm: float, delta_beta_deg: float, arm: ArmGeometry
    ) -> dict:
        """Screw moves for an offset change Δβ about a pivot on the screw line.

        ``pivot_mm`` is measured from the screws' midpoint toward the inner
        screw. Screw moves are along the slots, + = forward (away from the arm
        pivot), − = back (toward it).
        """
        a, s = self.stylus_forward_mm, self.screw_spacing_mm
        b = math.radians(arm.offset_deg)
        ratio = 1.0 - (pivot_mm * math.sin(b) + a * math.cos(b)) / (
            arm.effective_length_mm
        )
        theta = math.radians(delta_beta_deg / ratio)
        return {
            "rotation_deg": math.degrees(theta),
            "inner_mm": -(s / 2 - pivot_mm) * math.sin(theta),
            "outer_mm": (s / 2 + pivot_mm) * math.sin(theta),
            "overhang_change_mm": (pivot_mm * math.cos(b) - a * math.sin(b)) * theta,
        }

    def screw_moves(self, delta_beta_deg: float, arm: ArmGeometry) -> dict:
        """Express an offset (zenith) correction as moves of the two screws.

        Parameters
        ----------
        delta_beta_deg : float
            Correction to make, degrees; + = toe-in (the zenith reading).
        arm : ArmGeometry

        Returns
        -------
        dict
            ``overhang_neutral`` (rotate about the point that keeps the
            stylus on its arc: both screws move, by different amounts),
            ``equal`` (both screws move the same distance), ``one_fixed``
            (the ``fixed_screw`` stays put, as in a sweep) and
            ``per_0p1_deg`` (the overhang-neutral moves for 0.1°). Each gives
            ``rotation_deg``, ``inner_mm``, ``outer_mm`` (+ = forward, away
            from the arm pivot) and ``overhang_change_mm``.
        """
        p = self.neutral_pivot_mm(arm)
        fixed = self.screw_spacing_mm / 2 * (1 if self.fixed_screw == "inner" else -1)
        return {
            "delta_beta_deg": delta_beta_deg,
            "sign": "+ = forward (away from the arm pivot), - = back (toward it)",
            "neutral_pivot_mm": p,
            "overhang_neutral": self._pivot_rotation(p, delta_beta_deg, arm),
            "equal": self._pivot_rotation(0.0, delta_beta_deg, arm),
            "one_fixed": {
                "fixed_screw": self.fixed_screw,
                **self._pivot_rotation(fixed, delta_beta_deg, arm),
            },
            "per_0p1_deg": self._pivot_rotation(p, 0.1, arm),
        }

    def screw_text(self, delta_beta_deg: float, arm: ArmGeometry) -> str:
        """Plain words for the screw moves that make a zenith correction."""
        m = self.screw_moves(delta_beta_deg, arm)
        n, o, per = m["overhang_neutral"], m["one_fixed"], m["per_0p1_deg"]

        def way(x: float) -> str:
            return "forward" if x > 0 else "back"

        moving = self.moving_screw
        mv = o[f"{moving}_mm"]
        return (
            f"At the headshell screws, keeping overhang unchanged: move the inner "
            f"(spindle-side) screw {abs(n['inner_mm']):.2f} mm {way(n['inner_mm'])} "
            f"and the outer screw {abs(n['outer_mm']):.2f} mm {way(n['outer_mm'])} "
            f"(forward = away from the arm pivot; per 0.1°: "
            f"{abs(per['inner_mm']):.3f} mm and {abs(per['outer_mm']):.3f} mm). "
            f"Or, pivoting on the {self.fixed_screw} screw as in --sweep: move the "
            f"{moving} screw {abs(mv):.2f} mm {way(mv)}; overhang then changes by "
            f"{o['overhang_change_mm']:+.2f} mm."
        )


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
