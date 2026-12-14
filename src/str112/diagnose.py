# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Turn band measurements into estimates, findings and a corrective procedure.

Zenith model (lateral bands)::

    measured HTA(r_i) = g(r_i) + z + s_i · Δo + noise
        g(r)  geometric tracking error of the arm as set up
        z     zenith error (constant angle; + means rotate toe-in)
        s_i   ∂g/∂overhang at r_i,   Δo  overhang error (mm)

    Weighted least squares on the band means (weights 1/σ²). Δo is fitted
    only when the bands span at least 20 mm of radius and there are at
    least three of them; otherwise it is fixed at 0 and z absorbs it.

    Polarity check: fit HTA = a + b · g(r). With the right sign convention
    b ≈ +1. A clearly negative b means the horizontal sign is inverted.

VTA (vertical bands)::

    VTA error = inverse-variance mean of the band errors
    tower change (mm) = −error / (degrees per mm), degrees per mm = 1/L rad
"""

from __future__ import annotations

import itertools
import math
from dataclasses import asdict, dataclass, field

import numpy as np

from .analysis import BandResult
from .geometry import ArmGeometry, CartridgeMount

# Decision thresholds.
ZENITH_TOL_DEG = 0.25  # below this a rotation is not worth making
VTA_TOL_DEG = 0.5
OVERHANG_TOL_MM = 0.5
LR_FM_TOL_DEG = 0.3
ASYM_TOL_DB = 1.5
TOWER_RANGE_MM = 10.0
MISTRACK_GROWTH = 2.0  # IMD growth per 3 dB step beyond this × expected (1.41)
H3_JUMP_DB = 10.0
QUAD_RATIO = 0.7  # tracing FM above this fraction of tracking FM is suspect


@dataclass
class ZenithEstimate:
    """Zenith (and optional overhang) fit over the lateral bands."""

    n_bands: int
    radius_span_mm: float
    zenith_deg: float | None
    zenith_sigma_deg: float | None
    overhang_error_mm: float | None
    overhang_sigma_mm: float | None
    slope_vs_geometry: float | None
    slope_sigma: float | None
    polarity_ok: bool | None
    residuals_deg: dict = field(default_factory=dict)
    zenith_joint_deg: float | None = None
    zenith_joint_sigma_deg: float | None = None
    lr_fm_diff_deg: float | None = None
    lr_fm_diff_sigma_deg: float | None = None
    method: str = ""


@dataclass
class VTAEstimate:
    """VTA estimate over the vertical bands."""

    n_bands: int
    theta_r_deg: float
    vta_deg: float | None
    error_deg: float | None
    sigma_deg: float | None
    tower_change_mm: float | None
    deg_per_mm: float
    lr_diff_deg: float | None = None


@dataclass
class Finding:
    """One diagnostic finding with its recommended action.

    Attributes
    ----------
    priority : int
        1 = do first. Capture problems come before adjustments.
    area : str
        'capture', 'zenith', 'overhang', 'vta', 'tracking', 'stylus', 'imd'.
    status : str
        'ACTION', 'CHECK' or 'OK'.
    title : str
        One-line summary.
    action : str
        What to do, with the amount.
    evidence : str
        The numbers behind it.
    confidence : str
        'HIGH', 'MEDIUM' or 'LOW'.
    """

    priority: int
    area: str
    status: str
    title: str
    action: str
    evidence: str
    confidence: str


@dataclass
class Diagnosis:
    """Everything the reports need beyond the raw band results."""

    zenith: ZenithEstimate
    vta: VTAEstimate
    findings: list
    procedure: list
    limits: list
    zenith_screws: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Return a JSON-ready dict."""
        return asdict(self)


def _conf(sigma: float | None, tol: float) -> str:
    if sigma is None:
        return "LOW"
    if sigma < tol / 2:
        return "HIGH"
    if sigma < tol:
        return "MEDIUM"
    return "LOW"


def _wls(
    X: np.ndarray, y: np.ndarray, sig: np.ndarray
) -> tuple[np.ndarray, np.ndarray, float]:
    """Weighted least squares; covariance scaled by reduced χ² when it exceeds 1."""
    w = 1.0 / np.maximum(sig, 1e-3) ** 2
    A = X * np.sqrt(w)[:, None]
    b = y * np.sqrt(w)
    coef, *_ = np.linalg.lstsq(A, b, rcond=None)
    cov = np.linalg.pinv(A.T @ A)
    dof = len(y) - X.shape[1]
    chi2 = float(np.sum(((X @ coef - y) ** 2) * w))
    if dof > 0:
        cov *= max(1.0, chi2 / dof)
    return coef, cov, chi2


def estimate_zenith(bands: list[BandResult], arm: ArmGeometry) -> ZenithEstimate:
    """Fit zenith error (and overhang when possible) over the lateral bands."""
    lat = [b for b in bands if b.spec.modulation == "lateral"]
    if not lat:
        return ZenithEstimate(
            0, 0.0, None, None, None, None, None, None, None, method="none"
        )
    r = np.array([b.spec.groove_radius_m for b in lat])
    y = np.array([b.angle_error_deg for b in lat])
    s = np.array([b.angle_sigma_deg for b in lat])
    g = np.array([arm.tracking_error_deg(ri) for ri in r])
    span = float((r.max() - r.min()) * 1000)

    # Primary: zenith only (overhang taken as set with the protractor).
    coef, cov, _ = _wls(np.ones((len(r), 1)), y - g, s)
    z, dz = float(coef[0]), float(math.sqrt(cov[0, 0]))
    if len(lat) == 1:
        dz = max(dz, float(s[0]))
    resid = y - g - z
    method = "zenith only (overhang taken as set)"

    # Secondary: zenith and overhang together, when the radii allow it.
    do = ddo = zj = dzj = None
    if len(lat) >= 3 and span >= 20.0:
        X = np.column_stack([np.ones_like(r), [arm.d_error_d_overhang(ri) for ri in r]])
        cj, covj, _ = _wls(X, y - g, s)
        zj, dzj = float(cj[0]), float(math.sqrt(covj[0, 0]))
        do, ddo = float(cj[1]), float(math.sqrt(covj[1, 1]))
        method += "; overhang check by joint fit"

    slope = slope_s = None
    polarity_ok = None
    if len(lat) >= 2 and span >= 20.0:
        c2, cov2, _ = _wls(np.column_stack([np.ones_like(g), g]), y, s)
        slope, slope_s = float(c2[1]), float(math.sqrt(cov2[1, 1]))
        polarity_ok = not (slope < 0 and slope + 2 * slope_s < 0)

    diffs = np.array([b.lr_angle_diff_deg for b in lat])
    dsig = np.array(
        [
            math.hypot(b.channels["L"].angle_sigma_deg, b.channels["R"].angle_sigma_deg)
            for b in lat
        ]
    )
    w = 1 / np.maximum(dsig, 1e-3) ** 2
    lr = float(np.sum(w * diffs) / np.sum(w))
    lr_s = float(max(1 / math.sqrt(np.sum(w)), np.std(diffs) / math.sqrt(len(diffs))))

    return ZenithEstimate(
        n_bands=len(lat),
        radius_span_mm=span,
        zenith_deg=z,
        zenith_sigma_deg=dz,
        overhang_error_mm=do,
        overhang_sigma_mm=ddo,
        slope_vs_geometry=slope,
        slope_sigma=slope_s,
        polarity_ok=polarity_ok,
        residuals_deg={b.spec.label: float(v) for b, v in zip(lat, resid, strict=True)},
        zenith_joint_deg=zj,
        zenith_joint_sigma_deg=dzj,
        lr_fm_diff_deg=lr,
        lr_fm_diff_sigma_deg=lr_s,
        method=method,
    )


def estimate_vta(bands: list[BandResult], arm: ArmGeometry) -> VTAEstimate:
    """Combine the vertical bands into one VTA estimate."""
    ver = [b for b in bands if b.spec.modulation == "vertical"]
    theta_r = ver[0].spec.theta_r_deg if ver else 16.5
    if not ver:
        return VTAEstimate(0, theta_r, None, None, None, None, arm.vta_deg_per_mm)
    e = np.array([b.angle_error_deg for b in ver])
    s = np.array([b.angle_sigma_deg for b in ver])
    w = 1 / np.maximum(s, 1e-3) ** 2
    err = float(np.sum(w * e) / np.sum(w))
    sig = float(max(1 / math.sqrt(np.sum(w)), np.std(e) / math.sqrt(len(e))))
    lr = float(np.mean([b.lr_angle_diff_deg for b in ver]))
    return VTAEstimate(
        n_bands=len(ver),
        theta_r_deg=theta_r,
        vta_deg=theta_r + err,
        error_deg=err,
        sigma_deg=sig,
        tower_change_mm=-err / arm.vta_deg_per_mm,
        deg_per_mm=arm.vta_deg_per_mm,
        lr_diff_deg=lr,
    )


def _tracking_findings(bands: list[BandResult]) -> list[Finding]:
    """Look for IMD or H3 growing faster than the level steps allow."""
    out = []
    groups: dict[tuple[str, float], list[BandResult]] = {}
    for b in bands:
        groups.setdefault((b.spec.modulation, b.spec.f_low), []).append(b)
    for (mod, tone), grp in groups.items():
        ordered = sorted(grp, key=lambda b: b.spec.level_db)
        for lo, hi in itertools.pairwise(ordered):
            steps = (hi.spec.level_db - lo.spec.level_db) / 3.0
            expected = math.sqrt(2.0) ** steps
            for ch in ("L", "R"):
                a, c = lo.channels[ch], hi.channels[ch]
                growth = c.imd_pct / max(a.imd_pct, 1e-6)
                h3_jump = c.harmonics_dbc.get(3, -120) - a.harmonics_dbc.get(3, -120)
                if growth > MISTRACK_GROWTH * expected or h3_jump > H3_JUMP_DB:
                    wall = "outer (right)" if ch == "R" else "inner (left)"
                    hint = (
                        "Right channel first usually means too little anti-skate "
                        "(or a right-wall/stylus issue)."
                        if ch == "R"
                        else "Left channel first usually means too much anti-skate."
                    )
                    if mod == "vertical":
                        hint = (
                            "Vertical mistracking points to VTF too low or VTA far off."
                        )
                    out.append(
                        Finding(
                            priority=3,
                            area="tracking",
                            status="CHECK",
                            title=f"Mistracking onset at {hi.spec.label}, channel {ch}",
                            action=(
                                f"Check VTF and anti-skate. {hint} Re-run the "
                                f"{mod} {int(tone)} Hz bands after a change."
                            ),
                            evidence=(
                                f"{ch} IMD {a.imd_pct:.2f}% → {c.imd_pct:.2f}% "
                                f"({growth:.1f}×, expected {expected:.2f}×); "
                                f"H3 {a.harmonics_dbc.get(3, 0):.1f} → "
                                f"{c.harmonics_dbc.get(3, 0):.1f} dBc; {wall} groove "
                                "wall."
                            ),
                            confidence="MEDIUM",
                        )
                    )
                    break
    return out


def diagnose(
    bands: list[BandResult],
    arm: ArmGeometry,
    capture_notes: list[str] | None = None,
    eq: str = "flat",
    mount: CartridgeMount | None = None,
) -> Diagnosis:
    """Estimate zenith and VTA, list findings, and build the corrective procedure.

    Parameters
    ----------
    bands : list of BandResult
    arm : ArmGeometry
        Geometry as set up (the reference for zenith).
    capture_notes : list of str, optional
        Capture-level problems found while loading.
    eq : {'flat', 'riaa'}
        Equalisation of the capture, as given by the user.
    mount : CartridgeMount, optional
        Headshell screw spacing and stylus position, used to express a zenith
        correction as screw moves (default ½-inch mount).

    Returns
    -------
    Diagnosis
    """
    mount = mount or CartridgeMount()
    zen = estimate_zenith(bands, arm)
    vta = estimate_vta(bands, arm)
    screws = (
        mount.screw_moves(zen.zenith_deg, arm) if zen.zenith_deg is not None else {}
    )
    f: list[Finding] = []

    # ── Capture problems first ───────────────────────────────────────────
    for note in capture_notes or []:
        f.append(Finding(1, "capture", "CHECK", "Capture issue", note, note, "HIGH"))
    for b in bands:
        for note in b.notes:
            f.append(
                Finding(
                    1,
                    "capture",
                    "CHECK",
                    f"{b.spec.label}: data quality",
                    note,
                    note,
                    "HIGH",
                )
            )
    if zen.polarity_ok is False:
        f.append(
            Finding(
                1,
                "capture",
                "ACTION",
                "Horizontal sign looks inverted",
                "Re-run with --hta-sign -1 (or check cartridge/phono polarity); "
                "until then the toe-in/toe-out direction below is reversed.",
                f"HTA vs arm-geometry slope = {zen.slope_vs_geometry:+.2f} ± "
                f"{zen.slope_sigma:.2f} (expected ≈ +1).",
                "MEDIUM",
            )
        )
    quad = [
        (b.spec.label, c.channel)
        for b in bands
        for c in b.channels.values()
        if abs(c.fm_inphase_hz) > 3 * c.fm_sigma_hz
        and abs(c.fm_quadrature_hz) > QUAD_RATIO * abs(c.fm_inphase_hz)
    ]
    if quad:
        f.append(
            Finding(
                1,
                "capture",
                "CHECK",
                "FM is far from the in-phase axis (capture EQ?)",
                (
                    "The capture is analysed as RIAA-equalised; check that it really "
                    "went "
                    "through a RIAA stage, or re-run with --eq flat."
                    if eq == "riaa"
                    else "If the capture went through a RIAA phono stage, re-run with "
                    "--eq riaa: RIAA shifts the low-tone phase and tilts d2L/d2H by "
                    "about 1.5 dB. If it is flat, tracing FM is unusually large."
                ),
                "Quadrature FM above "
                f"{QUAD_RATIO:.0%} of in-phase FM on "
                + ", ".join(f"{lbl} {ch}" for lbl, ch in quad),
                "MEDIUM",
            )
        )

    # ── Zenith ───────────────────────────────────────────────────────────
    if zen.zenith_deg is not None:
        z, dz = zen.zenith_deg, zen.zenith_sigma_deg or 0.0
        direction = (
            "toe-in (front of the cartridge toward the spindle)"
            if z > 0
            else ("toe-out (front of the cartridge away from the spindle)")
        )
        z_tol = max(ZENITH_TOL_DEG, 2 * dz)
        sig_ok = abs(z) > z_tol
        single = zen.n_bands == 1
        f.append(
            Finding(
                2,
                "zenith",
                "ACTION" if sig_ok else "OK",
                f"Zenith error {z:+.2f}° ± {dz:.2f}°",
                (
                    f"Rotate the cartridge {abs(z):.2f}° {direction}. "
                    + mount.screw_text(z, arm)
                    + " Align by the stylus/cantilever, not the body edges."
                    if sig_ok
                    else f"No rotation needed (|z| within {z_tol:.2f}°)."
                ),
                (
                    f"{zen.n_bands} lateral band(s) over {zen.radius_span_mm:.0f} mm; "
                    f"{zen.method}."
                    + (
                        " One band cannot separate zenith from overhang error."
                        if single
                        else ""
                    )
                ),
                "LOW" if single else _conf(dz, ZENITH_TOL_DEG),
            )
        )
    if zen.overhang_error_mm is not None:
        do, ddo = zen.overhang_error_mm, zen.overhang_sigma_mm or 0.0
        if abs(do) > max(OVERHANG_TOL_MM, 2 * ddo):
            f.append(
                Finding(
                    2,
                    "overhang",
                    "ACTION",
                    f"Overhang looks {abs(do):.1f} mm {'long' if do > 0 else 'short'}",
                    f"Move the cartridge {abs(do):.1f} mm "
                    f"{'back toward the pivot' if do > 0 else 'forward, away from it'}"
                    f", then re-check zenith (they interact).",
                    f"Fitted overhang error {do:+.2f} ± {ddo:.2f} mm.",
                    _conf(ddo, OVERHANG_TOL_MM),
                )
            )
    if zen.lr_fm_diff_deg is not None and zen.n_bands:
        d, ds = zen.lr_fm_diff_deg, zen.lr_fm_diff_sigma_deg or 0.0
        if abs(d) > max(LR_FM_TOL_DEG, 2 * ds):
            f.append(
                Finding(
                    3,
                    "stylus",
                    "CHECK",
                    f"Left and right see different horizontal angles ({d:+.2f}°)",
                    "Zenith is the same for both walls, so a channel difference points "
                    "to the stylus sitting rotated on the cantilever or a coil "
                    "asymmetry. "
                    "The zenith setting above splits the difference; have the stylus "
                    "inspected under a microscope.",
                    f"L−R horizontal angle {d:+.2f} ± {ds:.2f}° over {zen.n_bands} "
                    "band(s).",
                    _conf(ds, LR_FM_TOL_DEG),
                )
            )

    # ── VTA ──────────────────────────────────────────────────────────────
    if vta.error_deg is not None:
        e, de, mm = vta.error_deg, vta.sigma_deg or 0.0, vta.tower_change_mm or 0.0
        need = abs(e) > max(VTA_TOL_DEG, 2 * de)
        direction = "Lower" if mm < 0 else "Raise"
        status = "ACTION" if need else "OK"
        if not need:
            action = "No VTA change needed."
        elif abs(mm) <= TOWER_RANGE_MM:
            action = (
                f"{direction} the arm pivot (VTA tower) by {abs(mm):.1f} mm "
                f"({vta.deg_per_mm:.3f}°/mm)."
            )
        else:
            status = "CHECK"
            action = (
                f"The reading implies {direction.lower()}ing the pivot {abs(mm):.0f} "
                "mm, "
                f"beyond any tower range (±{TOWER_RANGE_MM:.0f} mm). Do not chase it: "
                "either the cartridge's built-in angle differs from the record's "
                f"θR = {vta.theta_r_deg}°, or the capture EQ/phase is off. Keep this "
                "run as "
                f"the baseline and use small tower steps ({direction.lower()} first) "
                "to "
                "minimise vertical FM-IM between runs."
            )
        f.append(
            Finding(
                2,
                "vta",
                status,
                f"VTA {vta.vta_deg:.2f}° (error {e:+.2f}° ± {de:.2f}° vs θR "
                f"{vta.theta_r_deg}°)",
                action,
                f"{vta.n_bands} vertical band(s); L−R {vta.lr_diff_deg:+.2f}°.",
                _conf(de, VTA_TOL_DEG),
            )
        )

    f.extend(_tracking_findings(bands))

    # ── IMD character ────────────────────────────────────────────────────
    for b in bands:
        for c in b.channels.values():
            if (
                abs(c.sideband_asymmetry_db) > ASYM_TOL_DB
                and c.am_im_pct > 0.5 * c.fm_im_pct
            ):
                f.append(
                    Finding(
                        4,
                        "imd",
                        "CHECK",
                        f"{b.spec.label} {c.channel}: d2L/d2H differ by "
                        f"{c.sideband_asymmetry_db:+.1f} dB",
                        "Unequal sidebands mean AM (tracing) and FM (angle) IMD are "
                        "both "
                        "present. Angle changes only reduce the FM part; the AM part "
                        "comes "
                        "from stylus profile/SRA and tracing.",
                        f"FM-IM {c.fm_im_pct:.2f}%, AM-IM {c.am_im_pct:.2f}%, "
                        f"AM phase {c.am_phase_deg:+.0f}°.",
                        "MEDIUM",
                    )
                )
                break

    f.sort(key=lambda x: (x.priority, x.status != "ACTION"))
    return Diagnosis(
        zen,
        vta,
        f,
        build_procedure(f, zen, vta, bands),
        limits(zen, vta),
        zenith_screws=screws,
    )


def build_procedure(
    findings: list[Finding],
    zen: ZenithEstimate,
    vta: VTAEstimate,
    bands: list[BandResult],
) -> list[str]:
    """Write the corrective procedure as ordered steps."""
    steps = []
    acts = {x.area: x for x in findings if x.status == "ACTION"}
    if any(x.area == "capture" for x in findings):
        steps.append(
            "Resolve the capture issues listed under Findings before adjusting "
            "anything."
        )
    steps.append(
        "Lift the arm and stop the platter before every mechanical adjustment."
    )
    if "overhang" in acts:
        steps.append(acts["overhang"].action)
    if "zenith" in acts:
        steps.append(acts["zenith"].action)
    if "vta" in acts:
        steps.append(acts["vta"].action)
    vta_check = next(
        (x for x in findings if x.area == "vta" and x.status == "CHECK"), None
    )
    if vta_check:
        steps.append(vta_check.action)
    if acts.keys() & {"zenith", "overhang", "vta"}:
        steps.append(
            "Re-check VTF and azimuth after moving the cartridge or the tower."
        )
        labels = list(dict.fromkeys(b.spec.label for b in bands))
        which = f"all {len(labels)} bands" if len(labels) > 4 else " ".join(labels)
        steps.append(
            f"Capture the same bands again ({which}) and re-run this analysis."
        )
        steps.append(
            "Stop when zenith is within ±0.25°, VTA within ±0.5° (or stable between "
            "runs) "
            "and lateral IMD no longer falls."
        )
    elif vta_check:
        steps.append(
            "After each small tower step, capture the vertical bands again and keep "
            "the setting with the lowest vertical FM-IM."
        )
    else:
        steps.append(
            "No geometric adjustment is indicated. Keep this report as the baseline."
        )
    lateral_hint = (
        "400 Hz and 200 Hz, +6 to +12 dB: they span 89–138 mm and let zenith and "
        "overhang be separated"
    )
    if zen.n_bands == 0:
        steps.append(f"To measure zenith, capture the lateral bands ({lateral_hint}).")
    elif zen.n_bands < 3:
        steps.append(
            f"For a firmer zenith result, capture more lateral bands ({lateral_hint})."
        )
    return steps


def limits(zen: ZenithEstimate, vta: VTAEstimate) -> list[str]:
    """List what this capture cannot tell."""
    out = [
        "Zenith and overhang both appear as a horizontal angle; they separate only "
        "with lateral bands at several radii.",
        "VTA is the effective vertical angle (SRA, cantilever and arm together); "
        "it cannot be split into its parts.",
        "Absolute angles depend on the record's θR and band data (White & Gust 1979); "
        "changes between runs are more reliable than absolute values.",
        "Toe-in/toe-out direction is only right if the capture polarity is right.",
        "L/R differences on lateral bands point to azimuth, stylus mounting or coil "
        "asymmetry, not to zenith.",
    ]
    if zen.n_bands == 0:
        out.insert(0, "No lateral bands analysed: zenith cannot be estimated.")
    if vta.n_bands == 0:
        out.insert(0, "No vertical bands analysed: VTA cannot be estimated.")
    return out
