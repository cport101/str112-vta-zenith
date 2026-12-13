# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Zenith sweep: captures at known toe settings, fitted to find the best one.

A single capture reads zenith from the FM of the carrier. A sweep adds a
known, deliberate change: the cartridge is pivoted on one of its two
mounting screws by a small, measured distance at the other screw (for
example 0.1 mm), captured, put back on its mark, captured again, and so on.
Because the change is known, the sweep checks the scale and sign of the
zenith reading, measures how well the cartridge returns to its mark, and
finds the IMD minimum independently of the FM angle.

Mount geometry (top view, headshell frame)::

        x  forward, toward the stylus end (away from the arm pivot)
        y  toward the spindle (inner side)

        inner screw  F_in  = (0, +s/2)          stylus S = (a, 0)
        outer screw  F_out = (0, −s/2)

    toe-in φ (front toward the spindle) = counter-clockwise rotation about
    the fixed screw F:    φ = atan(δ / s)      δ = movement at the other screw

    stylus displacement   D = φ · (F_y, a)
    arm line (pivot → stylus), cartridge frame: u = (cos β, −sin β)
                                   normal:      n = (sin β,  cos β)
    effective length      ΔL = D · u = φ (F_y cos β − a sin β)
    offset change         Δβ = φ − (D · n) / L = φ (1 − (F_y sin β + a cos β) / L)

With the inner screw fixed, ΔL is about +0.03 mm per 0.1 mm step and
Δβ = 0.965 φ (Kuzma 313, a = 9.5 mm); with the outer screw fixed ΔL is
about −0.07 mm. Overhang changes by ΔL, so each step is analysed with
``overhang + ΔL`` and ``L + ΔL`` (pivot-to-spindle distance unchanged).

Fits
----
* **FM fit.** The zenith reading changes by −Δβ per step: toe-in by Δβ
  removes Δβ of needed toe-in. A weighted line ``z = c + m · Δβ`` gives the
  baseline zenith ``c``, the scale check ``m`` (expect −1) and the setting
  where zenith is zero, ``Δβ* = −c / m``.
* **IMD fit.** First-order IMD adds in quadrature,
  ``IMD² = AM² + κ² · HTA²``, and HTA at band ``b`` is ``g_b + z − Δβ``.
  A parabola in IMD² per lateral band therefore has its minimum where
  ``HTA_b = 0``, i.e. at ``Δβ = g_b + c``. Subtracting the arm's geometric
  error ``g_b`` turns each band's IMD minimum into a zenith estimate. An
  uncorrected IMD minimum over the played bands lands at ``c + mean(g_b)``:
  it trades zenith against the arm's tracking error at those radii.
* **Drift.** With two or more baselines, the zenith and IMD readings are
  corrected by linear interpolation between neighbouring baselines (in
  capture order), referred to the mean baseline.

Pseudo-code::

    analyse_sweep(steps, arm, mount):
        for each step (name, toe_mm, files):
            φ, Δβ, ΔL = mount.step(toe_mm, arm)
            rep = analyse_captures(files, arm with L+ΔL and overhang+ΔL)
            z, σ = rep zenith;  IMD_b = mean(L, R) per lateral band
        drift-correct z and IMD with the baselines
        FM fit:  z = c + m·Δβ       → Δβ* = −c/m  (model m = −1 if poorly determined)
        IMD fit: IMD_b² = p0 + p1·u + p2·u²  → u_b = −p1/(2 p2);  z_b = u_b − g_b
        toe* = Δβ* / (Δβ/φ);  δ* = s · tan(toe*)   (mm at the moving screw)
        findings: scale/sign, repeatability, step size, range, FM vs IMD
        procedure: move the screw by δ*, confirm with one capture
"""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import asdict, dataclass, field, replace

import numpy as np

from . import __version__
from .bands import BandSpec
from .diagnose import ZENITH_TOL_DEG, Finding
from .geometry import ArmGeometry
from .session import Options, SessionReport, analyse_captures

SCREW_SPACING_MM = 12.7  # standard ½-inch mount
STYLUS_FORWARD_MM = 9.5  # stylus ahead of the screw line; measure your cartridge
SLOPE_MAX_SIGMA = 0.15  # use the fitted FM slope when it is this well determined
SLOPE_TOL = 0.2  # |m + 1| beyond this (and 3σ) is reported as a scale problem
STEP_TO_NOISE = 3.0  # a step should move zenith by at least 3× its repeatability
AGREE_TOL_DEG = 0.15  # FM and IMD estimates agree within this (plus 2σ)

_STEP_RE = re.compile(
    r"^(?:(?P<base>base\w*)|(?P<dir>in|out)(?P<mm>\d+(?:\.\d+)?)|"
    r"(?P<signed>[+-]\d+(?:\.\d+)?))$",
    re.IGNORECASE,
)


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


def parse_step(token: str) -> float:
    """Return the toe movement in mm for a step name.

    ``base``, ``base2``, … → 0; ``in0.1`` → +0.1 (toe-in); ``out0.1`` → −0.1;
    ``+0.1`` / ``-0.1`` are accepted too.

    Raises
    ------
    ValueError
        For anything else.
    """
    m = _STEP_RE.match(token.strip())
    if not m:
        raise ValueError(
            f"bad sweep step {token!r}: use base, base2, in0.1, out0.1, +0.1 or -0.1"
        )
    if m["base"]:
        return 0.0
    if m["signed"]:
        return float(m["signed"])
    return float(m["mm"]) * (1 if m["dir"].lower() == "in" else -1)


@dataclass
class SweepStep:
    """One position of the sweep and the captures made there."""

    name: str
    toe_mm: float
    inputs: list = field(default_factory=list)  # [(path, BandSpec or None)]


def group_steps(items: list[tuple[str, str, BandSpec | None]]) -> list[SweepStep]:
    """Group ``(step, path, band)`` items; consecutive equal steps are one step."""
    steps: list[SweepStep] = []
    for name, path, spec in items:
        if steps and steps[-1].name == name:
            steps[-1].inputs.append((path, spec))
        else:
            steps.append(SweepStep(name, parse_step(name), [(path, spec)]))
    return steps


@dataclass
class SweepPoint:
    """Readings at one sweep position."""

    index: int
    name: str
    toe_mm: float
    toe_deg: float
    delta_beta_deg: float
    delta_length_mm: float
    zenith_deg: float | None
    zenith_sigma_deg: float | None
    imd_pct: float | None
    fm_im_pct: float | None
    zenith_corr_deg: float | None = None
    imd_corr_pct: float | None = None
    bands: dict = field(default_factory=dict)  # label → imd_pct, hta_deg, geo_deg
    files: list = field(default_factory=list)
    n_lateral: int = 0


@dataclass
class FMFit:
    """Zenith readings against the applied offset change."""

    baseline_zenith_deg: float | None
    baseline_sigma_deg: float | None
    slope: float | None
    slope_sigma: float | None
    used_slope: float
    best_delta_beta_deg: float | None
    best_sigma_deg: float | None
    method: str


@dataclass
class IMDFit:
    """IMD parabolas per lateral band and the zenith they imply."""

    per_band: dict
    zenith_deg: float | None
    zenith_sigma_deg: float | None
    raw_minimum_deg: float | None
    note: str = ""


@dataclass
class SweepReport:
    """Result of a sweep run."""

    tool: str
    version: str
    created_utc: str
    run_id: str
    tag: str
    arm: ArmGeometry
    mount: CartridgeMount
    options: Options
    points: list
    baseline: dict
    fm: FMFit
    imd: IMDFit | None
    recommendation: dict
    findings: list
    procedure: list
    plan: list
    step_reports: list = field(default_factory=list)
    cartridge: dict = field(default_factory=dict)
    config_file: str | None = None
    synthetic: dict | None = None

    def to_dict(self) -> dict:
        """Return a JSON-ready dict (schema ``str112-sweep/1``)."""
        return {
            "schema": "str112-sweep/1",
            "tool": self.tool,
            "version": self.version,
            "created_utc": self.created_utc,
            "run_id": self.run_id,
            "tag": self.tag,
            "arm": asdict(self.arm),
            "mount": {
                **asdict(self.mount),
                "moving_screw": self.mount.moving_screw,
                "beta_per_toe": self.mount.beta_per_toe(self.arm),
            },
            "cartridge": dict(self.cartridge),
            "config_file": self.config_file,
            "synthetic": self.synthetic,
            "options": asdict(self.options),
            "points": [asdict(p) for p in self.points],
            "baseline": self.baseline,
            "fm_fit": asdict(self.fm),
            "imd_fit": asdict(self.imd) if self.imd else None,
            "recommendation": self.recommendation,
            "findings": [asdict(f) for f in self.findings],
            "procedure": self.procedure,
            "plan": self.plan,
            "steps": [r.to_dict() for r in self.step_reports],
        }


# ── Plan ─────────────────────────────────────────────────────────────────────


def sweep_plan(step_mm: float = 0.1, mount: CartridgeMount | None = None) -> list[str]:
    """Return the suggested positioning sequence as ordered steps."""
    mount = mount or CartridgeMount()
    d = step_mm
    deg = mount.toe_deg(d)
    return [
        "Warm up the cartridge (a few minutes of play) and keep VTF, anti-skate, "
        "VTA and azimuth unchanged for the whole sweep.",
        f"Mark the cartridge's position at both screws (a fine pencil or scribe line "
        f"on the headshell, or tape against each washer). The {mount.fixed_screw} "
        "(pivot) screw stays snug for the whole sweep; only the "
        f"{mount.moving_screw} screw is loosened, just enough to slide.",
        "Tracks per capture, all Side B: B2–B5 and B10–B13 (play B1 → B13 in one "
        "recording) for the best result, or B2 and B10 for a quick sweep. Use the "
        "same tracks, level and settings for every capture.",
        f"Step size: start with {d:g} mm at the {mount.moving_screw} screw "
        f"(= {deg:.2f}° on a {mount.screw_spacing_mm:g} mm spacing). Measure it with "
        "a feeler gauge or shim against a stop, not by eye.",
        "Sequence (name each capture with its step): base → in"
        f"{d:g} → base2 → out{d:g} → base3. For the most accurate result continue "
        f"with in{2 * d:g} → base4 → out{2 * d:g} → base5.",
        f"{mount.screw_direction(+d)}; {mount.screw_direction(-d)}. Return to the "
        "mark for every base capture.",
        "Tighten both screws to the same light torque and lift the arm before each "
        "move; lower it and capture only after the screws are tight.",
        "If base and base2 differ by more than a third of one step "
        f"({deg / 3:.2f}°), the return to the mark is not repeatable enough: use "
        f"{2 * d:g} mm steps (or re-mark more precisely) and start again.",
        "Run: str112 --sweep base:b1.wav in"
        f"{d:g}:b2.wav base2:b3.wav out{d:g}:b4.wav base3:b5.wav --config RIG.json",
        "Set the cartridge to the recommended position, then make one confirming "
        "capture: zenith should read within ±0.25°.",
    ]


# ── Analysis ─────────────────────────────────────────────────────────────────


def _mean(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None and math.isfinite(x)]
    return float(np.mean(xs)) if xs else None


def _point(i: int, step: SweepStep, rep: SessionReport, arm, mount) -> SweepPoint:
    phi, dbeta, dl = mount.step(step.toe_mm, arm)
    lat = [b for b in rep.bands if b.spec.modulation == "lateral"]
    bands = {}
    for b in lat:
        imd = _mean([c.imd_pct for c in b.channels.values()])
        fm = _mean([c.fm_im_pct for c in b.channels.values()])
        bands[b.spec.label] = {
            "imd_pct": imd,
            "fm_im_pct": fm,
            "hta_deg": b.angle_error_deg,
            "geo_deg": b.geometric_error_deg,
            "radius_mm": b.spec.groove_radius_m * 1000,
        }
    z = rep.diagnosis.zenith
    return SweepPoint(
        index=i,
        name=step.name,
        toe_mm=step.toe_mm,
        toe_deg=phi,
        delta_beta_deg=dbeta,
        delta_length_mm=dl,
        zenith_deg=z.zenith_deg,
        zenith_sigma_deg=z.zenith_sigma_deg,
        imd_pct=_mean([v["imd_pct"] for v in bands.values()]),
        fm_im_pct=_mean([v["fm_im_pct"] for v in bands.values()]),
        bands=bands,
        files=[c.path for c in rep.captures],
        n_lateral=len(lat),
    )


def _drift(points: list[SweepPoint], attr: str) -> tuple[list[float], float | None]:
    """Return per-point drift of ``attr`` (vs mean baseline) and baseline spread."""
    base = [
        (p.index, getattr(p, attr))
        for p in points
        if p.toe_mm == 0 and getattr(p, attr) is not None
    ]
    if len(base) < 2:
        return [0.0] * len(points), None
    idx = np.array([b[0] for b in base], dtype=float)
    val = np.array([b[1] for b in base])
    dev = val - val.mean()
    drift = [float(np.interp(p.index, idx, dev)) for p in points]
    return drift, float(np.std(val, ddof=1))


def _fit_fm(points: list[SweepPoint], rep_sigma: float | None) -> FMFit:
    pts = [p for p in points if p.zenith_corr_deg is not None]
    if not pts:
        return FMFit(None, None, None, None, -1.0, None, None, "no lateral bands")
    x = np.array([p.delta_beta_deg for p in pts])
    y = np.array([p.zenith_corr_deg for p in pts])
    s = np.array(
        [math.hypot(p.zenith_sigma_deg or 0.05, rep_sigma or 0.0) for p in pts]
    )
    w = 1 / np.maximum(s, 1e-3) ** 2
    slope = slope_s = None
    if len(set(np.round(x, 6))) >= 2:
        A = np.column_stack([np.ones_like(x), x]) * np.sqrt(w)[:, None]
        coef, *_ = np.linalg.lstsq(A, y * np.sqrt(w), rcond=None)
        cov = np.linalg.pinv(A.T @ A)
        dof = len(x) - 2
        if dof > 0:
            chi2 = float(np.sum(w * (y - coef[0] - coef[1] * x) ** 2))
            cov *= max(1.0, chi2 / dof)
        slope, slope_s = float(coef[1]), float(math.sqrt(cov[1, 1]))
    use_fit = slope is not None and slope < 0 and slope_s < SLOPE_MAX_SIGMA
    m = slope if use_fit else -1.0
    # Baseline zenith c for the chosen slope: weighted mean of y − m·x.
    c = float(np.sum(w * (y - m * x)) / np.sum(w))
    dc = float(1 / math.sqrt(np.sum(w)))
    if len(pts) > 1:
        dc = max(dc, float(np.std(y - m * x, ddof=1) / math.sqrt(len(pts))))
    best = -c / m
    best_s = math.hypot(dc / abs(m), (c / m**2) * (slope_s or 0.0) if use_fit else 0)
    return FMFit(
        baseline_zenith_deg=c,
        baseline_sigma_deg=dc,
        slope=slope,
        slope_sigma=slope_s,
        used_slope=m,
        best_delta_beta_deg=best,
        best_sigma_deg=best_s,
        method="fitted slope" if use_fit else "model slope −1",
    )


def _parabola(u: np.ndarray, y: np.ndarray) -> tuple[float | None, float | None]:
    """Vertex of y = p0 + p1·u + p2·u² and its 1σ, or (None, None)."""
    if len(set(np.round(u, 6))) < 3:
        return None, None
    X = np.column_stack([np.ones_like(u), u, u * u])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    _, p1, p2 = (float(c) for c in coef)
    if p2 <= 0:
        return None, None
    centre = -p1 / (2 * p2)
    dof = len(u) - 3
    if dof <= 0:
        return centre, None
    var = float(np.sum((X @ coef - y) ** 2)) / dof
    cov = var * np.linalg.pinv(X.T @ X)
    g = np.array([0.0, -1 / (2 * p2), p1 / (2 * p2 * p2)])
    return centre, float(math.sqrt(max(g @ cov @ g, 0.0)))


def _fit_imd(points: list[SweepPoint], drift_imd: list[float]) -> IMDFit | None:
    labels = set.intersection(*(set(p.bands) for p in points)) if points else set()
    labels = sorted(labels, key=lambda k: -points[0].bands[k]["radius_mm"])
    if not labels:
        return None
    base = next((p for p in points if p.toe_mm == 0), points[0])
    per_band = {}
    est, sig = [], []
    for k in labels:
        g0 = base.bands[k]["geo_deg"]
        u, y = [], []
        for p, dr in zip(points, drift_imd, strict=True):
            b = p.bands[k]
            # Offset change plus the small geometric change from ΔL at this radius.
            u.append(p.delta_beta_deg - (b["geo_deg"] - g0))
            y.append(max(b["imd_pct"] - dr, 0.0) ** 2)
        centre, cs = _parabola(np.array(u), np.array(y))
        z = None if centre is None else centre - g0
        per_band[k] = {
            "minimum_delta_beta_deg": centre,
            "sigma_deg": cs,
            "geometric_error_deg": g0,
            "zenith_deg": z,
        }
        if z is not None:
            est.append(z)
            sig.append(cs if cs is not None else 0.1)
    # The uncorrected minimum of the mean IMD² over the played bands.
    u_all = np.array([p.delta_beta_deg for p in points])
    y_all = np.array(
        [
            np.mean([max(p.bands[k]["imd_pct"] - dr, 0.0) ** 2 for k in labels])
            for p, dr in zip(points, drift_imd, strict=True)
        ]
    )
    raw, _ = _parabola(u_all, y_all)
    if not est:
        return IMDFit(
            per_band,
            None,
            None,
            raw,
            "IMD did not form a minimum: need three or more distinct positions "
            "and a step large enough to change IMD.",
        )
    w = 1 / np.maximum(np.array(sig), 0.01) ** 2
    zi = float(np.sum(w * np.array(est)) / np.sum(w))
    zs = float(1 / math.sqrt(np.sum(w)))
    if len(est) > 1:
        zs = max(zs, float(np.std(est, ddof=1) / math.sqrt(len(est))))
    return IMDFit(per_band, zi, zs, raw)


def _findings(
    points, baseline, fm: FMFit, imd: IMDFit | None, rec: dict, mount
) -> list[Finding]:
    f: list[Finding] = []
    xs = [p.delta_beta_deg for p in points]
    step = max((abs(x) for x in xs), default=0.0)
    if any(p.n_lateral == 0 for p in points):
        bad = ", ".join(p.name for p in points if p.n_lateral == 0)
        f.append(
            Finding(
                1,
                "capture",
                "CHECK",
                f"No lateral band in step(s) {bad}",
                "Capture B2–B5 and B10–B13 (or B2 and B10) at every step.",
                "Steps without lateral bands carry no zenith or IMD reading.",
                "HIGH",
            )
        )
    rep = baseline.get("zenith_spread_deg")
    if rep is None:
        f.append(
            Finding(
                2,
                "repeatability",
                "CHECK",
                "Repeatability not measured",
                "Add base captures between the steps (base → in → base → out → base).",
                "Fewer than two base captures.",
                "MEDIUM",
            )
        )
    elif step and step < STEP_TO_NOISE * rep:
        f.append(
            Finding(
                2,
                "repeatability",
                "ACTION",
                "Steps are small compared with the return-to-mark spread",
                f"Use steps of {2 * max(abs(p.toe_mm) for p in points):g} mm, or "
                "mark the position more precisely, and repeat the sweep.",
                f"Largest step {step:.2f}°; base captures spread {rep:.2f}° (1σ). "
                f"A step should be ≥ {STEP_TO_NOISE:g}× the spread.",
                "HIGH",
            )
        )
    else:
        f.append(
            Finding(
                9,
                "repeatability",
                "OK",
                f"Base captures repeat within {rep:.2f}°",
                "No action.",
                f"{baseline['n']} base captures; largest step {step:.2f}°; drift "
                f"{baseline.get('zenith_drift_deg', 0):+.2f}° first to last base.",
                "HIGH",
            )
        )
    if fm.slope is not None:
        if fm.slope > 0 and fm.slope - 2 * (fm.slope_sigma or 0) > 0:
            f.append(
                Finding(
                    1,
                    "sign",
                    "ACTION",
                    "Zenith reading moved the wrong way",
                    "Check that in/out steps were labelled as moved (in = front "
                    "toward the spindle) and which screw was fixed; if they are, "
                    "the capture polarity is inverted (--hta-sign -1).",
                    f"Slope {fm.slope:+.2f} ± {fm.slope_sigma:.2f} per applied degree "
                    "(expected −1).",
                    "HIGH",
                )
            )
        elif abs(fm.slope + 1) > SLOPE_TOL and abs(fm.slope + 1) > 3 * (
            fm.slope_sigma or 0
        ):
            f.append(
                Finding(
                    3,
                    "scale",
                    "CHECK",
                    f"Zenith reading scale {-fm.slope:.2f}× the applied change",
                    "Check the step size actually made and the screw spacing. The "
                    "recommendation uses the fitted slope, which corrects for it.",
                    f"Slope {fm.slope:+.2f} ± {fm.slope_sigma:.2f} (expected −1).",
                    "MEDIUM",
                )
            )
    best = rec.get("delta_beta_deg")
    if best is not None and xs:
        lo, hi = min(xs), max(xs)
        span = (hi - lo) or step or 0.5
        if best < lo - span / 2 or best > hi + span / 2:
            f.append(
                Finding(
                    3,
                    "range",
                    "CHECK",
                    "Best setting lies outside the swept range",
                    f"After moving to the recommended position, repeat the sweep "
                    f"around it ({rec['toe_mm']:+.2f} mm becomes the new base).",
                    f"Best Δβ {best:+.2f}°; swept {lo:+.2f}° to {hi:+.2f}°.",
                    "MEDIUM",
                )
            )
    if imd and imd.zenith_deg is not None and fm.baseline_zenith_deg is not None:
        diff = imd.zenith_deg - fm.baseline_zenith_deg
        tol = AGREE_TOL_DEG + 2 * math.hypot(
            imd.zenith_sigma_deg or 0, fm.baseline_sigma_deg or 0
        )
        ok = abs(diff) <= tol
        f.append(
            Finding(
                4 if not ok else 9,
                "imd",
                "OK" if ok else "CHECK",
                "IMD minimum agrees with the FM zenith"
                if ok
                else "IMD minimum and FM zenith disagree",
                "No action."
                if ok
                else "Repeat the sweep with larger steps; prefer the FM result if "
                "the IMD parabolas are shallow.",
                f"FM {fm.baseline_zenith_deg:+.2f}°, IMD {imd.zenith_deg:+.2f}° ± "
                f"{imd.zenith_sigma_deg or 0:.2f}° (geometry-corrected); uncorrected "
                "IMD minimum "
                + (
                    f"at Δβ {imd.raw_minimum_deg:+.2f}°."
                    if imd.raw_minimum_deg is not None
                    else "not formed."
                ),
                "MEDIUM",
            )
        )
    if best is not None:
        conf = "HIGH" if (fm.best_sigma_deg or 1) < ZENITH_TOL_DEG / 2 else "MEDIUM"
        if rec["action"]:
            f.append(
                Finding(
                    5,
                    "zenith",
                    "ACTION",
                    f"Set toe {rec['toe_mm']:+.2f} mm from the mark "
                    f"({rec['toe_deg']:+.2f}°)",
                    rec["text"],
                    f"Baseline zenith {fm.baseline_zenith_deg:+.2f}° ± "
                    f"{fm.baseline_sigma_deg:.2f}° ({fm.method}); "
                    f"Δβ per degree of toe {mount_ratio(rec):.3f}.",
                    conf,
                )
            )
        else:
            f.append(
                Finding(
                    9,
                    "zenith",
                    "OK",
                    "The marked position is within tolerance",
                    "Leave the cartridge on its mark.",
                    f"Best toe {rec['toe_mm']:+.2f} mm ({rec['toe_deg']:+.2f}°), "
                    f"within ±{ZENITH_TOL_DEG}°.",
                    conf,
                )
            )
    return sorted(f, key=lambda x: (x.priority, x.area))


def mount_ratio(rec: dict) -> float:
    """Δβ per degree of cartridge rotation, from a recommendation dict."""
    return rec.get("beta_per_toe", 1.0)


def analyse_sweep(
    steps: list[SweepStep],
    arm: ArmGeometry | None = None,
    mount: CartridgeMount | None = None,
    options: Options | None = None,
    tag: str = "zenith-sweep",
    run_id: str = "",
    cartridge: dict | None = None,
    config_file: str | None = None,
    synthetic: dict | None = None,
) -> SweepReport:
    """Analyse a zenith sweep.

    Parameters
    ----------
    steps : list of SweepStep
        Positions in capture order, each with its files.
    arm : ArmGeometry, optional
        Geometry at the marked (base) position.
    mount : CartridgeMount, optional
    options : Options, optional
    tag, run_id, cartridge, config_file, synthetic
        As for :func:`str112.session.analyse_captures`.

    Returns
    -------
    SweepReport
    """
    arm = arm or ArmGeometry()
    mount = mount or CartridgeMount()
    options = options or Options()
    if not steps:
        raise ValueError("a sweep needs at least one step")
    reps, points = [], []
    for i, st in enumerate(steps):
        _, _, dl = mount.step(st.toe_mm, arm)
        arm_i = replace(
            arm,
            effective_length_mm=arm.effective_length_mm + dl,
            overhang_mm=arm.overhang_mm + dl,
        )
        rep = analyse_captures(st.inputs, arm_i, options, tag=tag, run_id=run_id)
        reps.append(rep)
        points.append(_point(i, st, rep, arm, mount))

    dz, z_spread = _drift(points, "zenith_deg")
    di, i_spread = _drift(points, "imd_pct")
    for p, a, b in zip(points, dz, di, strict=True):
        p.zenith_corr_deg = None if p.zenith_deg is None else p.zenith_deg - a
        p.imd_corr_pct = None if p.imd_pct is None else p.imd_pct - b
    base_pts = [p for p in points if p.toe_mm == 0 and p.zenith_deg is not None]
    baseline = {
        "n": len(base_pts),
        "zenith_spread_deg": z_spread,
        "imd_spread_pct": i_spread,
        "zenith_drift_deg": (
            base_pts[-1].zenith_deg - base_pts[0].zenith_deg
            if len(base_pts) > 1
            else None
        ),
    }
    fm = _fit_fm(points, z_spread)
    usable = [p for p in points if p.bands]
    imd = (
        _fit_imd(usable, [di[p.index] for p in usable])
        if len(usable) == len(points)
        else None
    )

    ratio = mount.beta_per_toe(arm)
    rec: dict = {"beta_per_toe": ratio, "action": False, "text": ""}
    if fm.best_delta_beta_deg is not None:
        toe_deg = fm.best_delta_beta_deg / ratio
        toe_mm = mount.toe_mm(toe_deg)
        _, _, dl = mount.step(toe_mm, arm)
        rec.update(
            delta_beta_deg=fm.best_delta_beta_deg,
            sigma_deg=fm.best_sigma_deg,
            toe_deg=toe_deg,
            toe_mm=toe_mm,
            toe_mm_sigma=mount.toe_mm(fm.best_sigma_deg or 0.0) / ratio,
            overhang_change_mm=dl,
            action=abs(fm.best_delta_beta_deg) >= ZENITH_TOL_DEG,
        )
        rec["text"] = (
            f"From the marked position, pivot on the {mount.fixed_screw} screw and "
            f"{mount.screw_direction(toe_mm).split(': ', 1)[1]} by "
            f"{abs(toe_mm):.2f} mm ({'toe-in' if toe_mm > 0 else 'toe-out'} "
            f"{abs(toe_deg):.2f}°). Overhang changes by {dl:+.2f} mm as a result."
        )
    findings = _findings(points, baseline, fm, imd, rec, mount)
    procedure = [
        "Lift the arm and stop the platter before moving the cartridge.",
    ]
    procedure += [
        x.action for x in findings if x.status == "ACTION" and x.area != "zenith"
    ]
    if rec["action"]:
        procedure.append(rec["text"])
        procedure.append(
            "Tighten both screws, re-check VTF, then capture the same tracks once "
            "to confirm: zenith should read within "
            f"±{ZENITH_TOL_DEG}° (str112 CAPTURE.wav)."
        )
    elif rec.get("toe_mm") is not None:
        procedure.append("Return the cartridge to its mark and tighten both screws.")
    now = dt.datetime.now(dt.timezone.utc)
    step_mm = max((abs(s.toe_mm) for s in steps), default=0.1) or 0.1
    return SweepReport(
        tool="str112-vta-zenith",
        version=__version__,
        created_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        run_id=run_id or now.strftime("%Y%m%dT%H%M%SZ"),
        tag=tag,
        arm=arm,
        mount=mount,
        options=options,
        points=points,
        baseline=baseline,
        fm=fm,
        imd=imd,
        recommendation=rec,
        findings=findings,
        procedure=procedure,
        plan=sweep_plan(min(step_mm, 0.4), mount),
        step_reports=reps,
        cartridge=dict(cartridge or {}),
        config_file=config_file,
        synthetic=synthetic,
    )
