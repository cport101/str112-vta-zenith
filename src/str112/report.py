# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Text reports: ASCII (terminal), Markdown and JSON.

All three are built from the same SessionReport. The order is the same in
ASCII and Markdown: verdict and corrective procedure first, then the
zenith and VTA evidence, then REW-style IMD tables, then data quality and
limits.
"""

from __future__ import annotations

import json
import math
import textwrap

import numpy as np

from .analysis import BandResult
from .session import SessionReport

REPORT_WIDTH = 78  # inner width of every ASCII box
LABEL_WIDTH = 26

_STATUS = {"ACTION": "[ACTION]", "CHECK": "[CHECK] ", "OK": "[OK]    "}


# ── ASCII box (adapted from REV-23's ReportBox; returns text) ────────────────


class ReportBox:
    """Fixed-width text box with uniform borders, collected as lines.

    Examples
    --------
    >>> box = ReportBox(30)
    >>> box.top("TITLE")
    >>> box.field("Zenith", "+0.40°")
    >>> box.bottom()
    >>> print(box.text())  # doctest: +SKIP
    """

    def __init__(self, width: int = REPORT_WIDTH) -> None:
        self.width = width
        self.lines: list[str] = []

    def _row(self, text: str, hang: int = 2) -> None:
        """Wrap text; continuation rows sit ``hang`` columns right of its indent."""
        lead = len(text) - len(text.lstrip(" "))
        wrapped = textwrap.wrap(
            text.strip(),
            width=self.width - 1,
            initial_indent=" " * lead,
            subsequent_indent=" " * (lead + hang),
            break_on_hyphens=False,
        ) or [""]
        self.lines.extend("║" + w.ljust(self.width) + "║" for w in wrapped)

    def top(self, title: str = "") -> None:
        """Top border with an optional centred title."""
        self.lines.append("╔" + "═" * self.width + "╗")
        if title:
            self.lines.append("║" + title.center(self.width) + "║")
            self.rule()

    def rule(self) -> None:
        """Horizontal divider."""
        self.lines.append("╠" + "═" * self.width + "╣")

    def row(self, text: str = "", hang: int = 2) -> None:
        """Free text, indented two spaces and wrapped with a hanging indent."""
        self._row("  " + text, hang)

    def raw(self, text: str) -> None:
        """Add a pre-formatted row (cut, not wrapped)."""
        self.lines.append("║" + text[: self.width].ljust(self.width) + "║")

    def field(self, label: str, value: str) -> None:
        """Aligned ``label : value`` row; wrapped values stay in the value column."""
        pad = " " * (LABEL_WIDTH + 5)
        wrapped = textwrap.wrap(
            value, width=self.width - 1 - len(pad), break_on_hyphens=False
        ) or [""]
        sep = ":" if label else " "
        self.lines.append(
            "║" + f"  {label:<{LABEL_WIDTH}} {sep} {wrapped[0]}".ljust(self.width) + "║"
        )
        self.lines.extend("║" + (pad + w).ljust(self.width) + "║" for w in wrapped[1:])

    def bottom(self) -> None:
        """Bottom border."""
        self.lines.append("╚" + "═" * self.width + "╝")

    def text(self) -> str:
        """Return the box as one string."""
        return "\n".join(self.lines)


# ── Formatting helpers ───────────────────────────────────────────────────────


def _f(x: float | None, fmt: str = "+.2f", none: str = "—") -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return none
    return format(x, fmt)


def _pm(x: float | None, s: float | None, unit: str = "°") -> str:
    if x is None:
        return "—"
    return f"{x:+.2f}{unit} ± {s or 0:.2f}{unit}"


def _sb(c, name: str) -> float:
    return next(b["dbc"] for b in c.sidebands if b["name"] == name)


def _diagnosis_rows(box: ReportBox, dg) -> None:
    """Add the findings and the corrective procedure to a box."""
    for x in dg.findings:
        box.row(f"{_STATUS[x.status]} {x.title}  ({x.confidence})", hang=9)
        if x.action != x.evidence:
            box.row(f"         → {x.action}", hang=2)
        box.row(f"           {x.evidence}", hang=0)
    box.rule()
    box.row("CORRECTIVE PROCEDURE")
    for i, s in enumerate(dg.procedure, 1):
        box.row(f"{i:>2}. {s}", hang=3)


def _screw_line(m: dict) -> str:
    """One line of screw moves (+ = forward, away from the arm pivot)."""
    n, e, o = m["overhang_neutral"], m["equal"], m["one_fixed"]
    moving = "outer" if o["fixed_screw"] == "inner" else "inner"
    return (
        f"overhang-neutral: inner {n['inner_mm']:+.3f} mm, outer {n['outer_mm']:+.3f} "
        f"mm; equal: ±{abs(e['inner_mm']):.3f} mm (overhang "
        f"{e['overhang_change_mm']:+.3f} mm); {o['fixed_screw']} fixed: {moving} "
        f"{o[moving + '_mm']:+.3f} mm (overhang {o['overhang_change_mm']:+.3f} mm). "
        "+ = forward, away from the arm pivot."
    )


def _cartridge_text(cart: dict) -> str:
    """One line from free-form cartridge attributes, name first."""
    name = str(cart.get("name", ""))
    rest = ", ".join(f"{k} {v}" for k, v in cart.items() if k != "name")
    return f"{name} ({rest})" if name and rest else name or rest


def _worst(*conf: str) -> str:
    return max(conf, key=["HIGH", "MEDIUM", "LOW"].index)


def _lat(rep: SessionReport) -> list[BandResult]:
    return [b for b in rep.bands if b.spec.modulation == "lateral"]


def _ver(rep: SessionReport) -> list[BandResult]:
    return [b for b in rep.bands if b.spec.modulation == "vertical"]


# ── ASCII ────────────────────────────────────────────────────────────────────


def _synthetic_text(syn: dict) -> str:
    """One sentence that says a report comes from a synthetic signal."""
    return (
        "SYNTHETIC TEST SIGNAL (--demo): generated in software, not a recording. "
        f"Planted errors: zenith {syn['zenith_deg']:+.2f}°, VTA error "
        f"{syn['vta_error_deg']:+.2f}° (so VTA reads θR + error = "
        f"{syn['theta_r_vertical_deg'] + syn['vta_error_deg']:.2f}°). "
        "The numbers show the analyser recovering known errors, not a real cartridge."
    )


def render_ascii(
    rep: SessionReport, width: int = REPORT_WIDTH, actions_only: bool = False
) -> str:
    """Render the report for a terminal.

    With ``actions_only`` only the diagnosis and corrective procedure are
    rendered (plus the synthetic-signal warning for demo runs).
    """
    out = []
    dg = rep.diagnosis

    if actions_only:
        box = ReportBox(width)
        box.top(f"STR-112 · WHAT TO ADJUST · run {rep.run_id}")
        if rep.synthetic:
            box.row(_synthetic_text(rep.synthetic), hang=2)
            box.rule()
        _diagnosis_rows(box, dg)
        box.bottom()
        return box.text() + "\n"

    box = ReportBox(width)
    box.top(f"CBS STR-112 · VTA & ZENITH REPORT · {rep.tool} {rep.version}")
    if rep.synthetic:
        box.row(_synthetic_text(rep.synthetic), hang=2)
        box.rule()
    box.field("Run", f"{rep.run_id}  ({rep.created_utc})")
    for c in rep.captures:
        box.field(
            "Capture",
            f"{c.path.rsplit('/', 1)[-1]}  {c.sample_rate_hz:.0f} Hz, "
            f"{c.duration_s:.1f} s, peak {c.peak_dbfs:.1f} dBFS",
        )
    if rep.cartridge:
        box.field("Cartridge", _cartridge_text(rep.cartridge))
    if rep.config_file:
        box.field("Config", rep.config_file)
    box.field("Arm geometry", rep.arm.name)
    nulls = rep.arm.null_radii_mm()
    box.field(
        "",
        f"L {rep.arm.effective_length_mm:.1f} mm, offset {rep.arm.offset_deg:.2f}°, "
        f"overhang {rep.arm.overhang_mm:.2f} mm"
        + (f", nulls {nulls[0]:.1f}/{nulls[1]:.1f} mm" if nulls else ""),
    )
    box.field("Capture EQ / speed", f"{rep.options.eq} / {rep.options.rpm:g} rpm")
    box.field("Bands analysed", " ".join(b.spec.label for b in rep.bands) or "none")
    box.bottom()
    out.append(box.text())

    # Verdict and procedure.
    box = ReportBox(width)
    box.top("DIAGNOSIS · WHAT TO ADJUST")
    _diagnosis_rows(box, dg)
    box.bottom()
    out.append(box.text())

    # Zenith evidence.
    z = dg.zenith
    box = ReportBox(width)
    box.top("ZENITH · LATERAL BANDS (horizontal tracking angle)")
    if _lat(rep):
        box.raw(
            "  Band        r mm  Arm err  HTA L  HTA R    Mean ± σ    Resid  IMD L/R %"
        )
        for b in _lat(rep):
            L, R = b.channels["L"], b.channels["R"]
            box.raw(
                f"  {b.spec.label:<10} {b.spec.groove_radius_m * 1000:5.0f}  "
                f"{_f(b.geometric_error_deg):>7}  {L.angle_error_deg:+5.2f}  "
                f"{R.angle_error_deg:+5.2f}  {b.angle_error_deg:+6.2f} ± "
                f"{b.angle_sigma_deg:4.2f}  "
                f"{_f(z.residuals_deg.get(b.spec.label)):>6} "
                f"{L.imd_pct:5.2f}/{R.imd_pct:<5.2f}"
            )
        box.rule()
        box.field(
            "Zenith error",
            _pm(z.zenith_deg, z.zenith_sigma_deg) + "  (+ = rotate toe-in)",
        )
        if dg.zenith_screws:
            box.field("Screw moves", _screw_line(dg.zenith_screws))
        if z.overhang_error_mm is not None:
            box.field(
                "Overhang check (joint)",
                _pm(z.overhang_error_mm, z.overhang_sigma_mm, " mm")
                + f"; zenith then {_pm(z.zenith_joint_deg, z.zenith_joint_sigma_deg)}",
            )
        box.field(
            "Fit", f"{z.method}; {z.n_bands} band(s) over {z.radius_span_mm:.0f} mm"
        )
        if z.slope_vs_geometry is not None:
            box.field(
                "Polarity check",
                f"slope vs arm geometry {z.slope_vs_geometry:+.2f} ± "
                f"{z.slope_sigma:.2f} "
                f"({'OK' if z.polarity_ok else 'INVERTED?'})",
            )
        box.field("L−R horizontal angle", _pm(z.lr_fm_diff_deg, z.lr_fm_diff_sigma_deg))
    else:
        box.row("No lateral bands in this run: zenith not estimated.")
    box.bottom()
    out.append(box.text())

    # VTA evidence.
    v = dg.vta
    box = ReportBox(width)
    box.top(f"VTA · VERTICAL BANDS (θR = {v.theta_r_deg}°)")
    if _ver(rep):
        box.raw(
            "  Band        r mm   VTA L    VTA R    Error ± σ     Conf    IMD L / R %"
        )
        for b in _ver(rep):
            L, R = b.channels["L"], b.channels["R"]
            box.raw(
                f"  {b.spec.label:<10} {b.spec.groove_radius_m * 1000:5.0f}  "
                f"{L.angle_deg:7.2f}  {R.angle_deg:7.2f}  "
                f"{b.angle_error_deg:+6.2f} ± {b.angle_sigma_deg:4.2f}  "
                f"{_worst(L.confidence, R.confidence):<6}  "
                f"{L.imd_pct:5.2f} / {R.imd_pct:<5.2f}"
            )
        box.rule()
        box.field("VTA", f"{v.vta_deg:.2f}°  (error {_pm(v.error_deg, v.sigma_deg)})")
        box.field(
            "Tower change",
            f"{v.tower_change_mm:+.1f} mm  ({v.deg_per_mm:.3f}°/mm; − = lower the "
            "pivot)",
        )
        box.field("L−R VTA", f"{v.lr_diff_deg:+.2f}°")
    else:
        box.row("No vertical bands in this run: VTA not estimated.")
    box.bottom()
    out.append(box.text())

    # REW-style IMD table.
    box = ReportBox(width)
    box.top("IMD DETAIL (REW-style, dBc re carrier)")
    box.raw(
        "  Band       Ch IMD %   d2L   d2H   d3L   d3H FM-IM% AM-IM%    H2    H3  THD%"
    )
    for b in rep.bands:
        for ch in ("L", "R"):
            c = b.channels[ch]
            box.raw(
                f"  {b.spec.label if ch == 'L' else '':<10} {ch} {c.imd_pct:5.2f} "
                f"{_sb(c, 'd2L'):5.1f} {_sb(c, 'd2H'):5.1f} {_sb(c, 'd3L'):5.1f} "
                f"{_sb(c, 'd3H'):5.1f} {c.fm_im_pct:6.2f} {c.am_im_pct:6.2f} "
                f"{c.harmonics_dbc.get(2, 0):5.1f} {c.harmonics_dbc.get(3, 0):5.1f} "
                f"{c.thd_pct:5.2f}"
            )
    box.rule()
    box.row(
        "IMD % = RSS of sidebands n=1…3 over carrier. FM-IM = part explained by the "
        "tracking angle; AM-IM = tracing/amplitude part. Hn = harmonics of the low "
        "tone.",
        hang=2,
    )
    box.bottom()
    out.append(box.text())

    # Measurement detail per channel.
    box = ReportBox(width)
    box.top("MEASUREMENT DETAIL")
    box.raw(
        "  Band       Ch f_low Hz f_car Hz  Speed %  Tone/car dB  F_in Hz  F_quad  SNR"
    )
    for b in rep.bands:
        for ch in ("L", "R"):
            c = b.channels[ch]
            snr = 20 * math.log10(
                max(abs(c.fm_inphase_hz), 1e-6) / max(c.fm_sigma_hz, 1e-6)
            )
            box.raw(
                f"  {b.spec.label if ch == 'L' else '':<10} {ch} {c.f_low_hz:8.2f} "
                f"{c.f_carrier_hz:8.2f}  {c.speed_error_pct:+6.2f}   "
                f"{c.tone_ratio_db:9.1f}  "
                f"{c.fm_inphase_hz:+7.2f}  {c.fm_quadrature_hz:+6.2f}  {snr:4.0f}"
            )
    box.rule()
    for b in rep.bands:
        box.row(
            f"{b.spec.label}: {b.source} {b.start_s:.1f}–{b.end_s:.1f} s "
            f"({b.identified_by}); L/R phase {b.lr_phase_deg:+.0f}°, "
            f"balance {b.lr_balance_db:+.2f} dB",
            hang=4,
        )
    box.bottom()
    out.append(box.text())

    # Limits.
    box = ReportBox(width)
    box.top("WHAT THIS RUN CANNOT TELL")
    for s in dg.limits:
        box.row(f"• {s}", hang=2)
    box.bottom()
    out.append(box.text())
    return "\n\n".join(out) + "\n"


# ── Markdown ─────────────────────────────────────────────────────────────────


def render_markdown(rep: SessionReport, actions_only: bool = False) -> str:
    """Render the report as Markdown, in the layout of the calibration reports.

    With ``actions_only`` only the header, summary and corrective procedure
    are rendered.
    """
    dg, z, v = rep.diagnosis, rep.diagnosis.zenith, rep.diagnosis.vta
    nulls = rep.arm.null_radii_mm()
    md = [
        "# CBS STR-112 VTA and zenith report",
        "",
        "| | |",
        "|---|---|",
        f"| Run ID | `{rep.run_id}` |",
        f"| Created | {rep.created_utc} |",
        f"| Tool | {rep.tool} {rep.version} |",
        *(
            [f"| Cartridge | {_cartridge_text(rep.cartridge)} |"]
            if rep.cartridge
            else []
        ),
        *([f"| Config | `{rep.config_file}` |"] if rep.config_file else []),
        f"| Arm | {rep.arm.name}: L {rep.arm.effective_length_mm:.1f} mm, offset "
        f"{rep.arm.offset_deg:.2f}°, overhang {rep.arm.overhang_mm:.2f} mm"
        + (f", nulls {nulls[0]:.1f}/{nulls[1]:.1f} mm |" if nulls else " |"),
        f"| Capture EQ / speed | {rep.options.eq} / {rep.options.rpm:g} rpm |",
        f"| Bands | {' '.join(b.spec.label for b in rep.bands) or 'none'} |",
        "",
        *([f"> **{_synthetic_text(rep.synthetic)}**", ""] if rep.synthetic else []),
        "## 1. Summary",
        "",
    ]
    for x in dg.findings:
        if x.area in ("zenith", "vta", "overhang") or x.status == "ACTION":
            md.append(f"- **{x.title}** ({x.confidence}). {x.action}")
    md += ["", "## 2. Corrective procedure", ""]
    md += [f"{i}. {s}" for i, s in enumerate(dg.procedure, 1)]
    if actions_only:
        return "\n".join([*md, ""])
    md += [
        "",
        "## 3. Findings",
        "",
        "| # | Status | Area | Finding | Action | Evidence | Confidence |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, x in enumerate(dg.findings, 1):
        md.append(
            f"| {i} | {x.status} | {x.area} | {x.title} | {x.action} | {x.evidence} "
            f"| {x.confidence} |"
        )

    md += ["", "## 4. Zenith: lateral bands", ""]
    if _lat(rep):
        md += [
            "| Band | Radius (mm) | Arm error (°) | HTA L (°) | HTA R (°) | Mean ± σ "
            "(°) | Residual (°) | IMD L / R (%) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for b in _lat(rep):
            L, R = b.channels["L"], b.channels["R"]
            md.append(
                f"| {b.spec.label} | {b.spec.groove_radius_m * 1000:.0f} | "
                f"{_f(b.geometric_error_deg)} | {L.angle_error_deg:+.2f} | "
                f"{R.angle_error_deg:+.2f} | "
                f"{b.angle_error_deg:+.2f} ± {b.angle_sigma_deg:.2f} | "
                f"{_f(z.residuals_deg.get(b.spec.label))} | {L.imd_pct:.2f} / "
                f"{R.imd_pct:.2f} |"
            )
        md += [
            "",
            f"- **Zenith error:** {_pm(z.zenith_deg, z.zenith_sigma_deg)} (+ = "
            f"rotate toe-in), {z.method}.",
        ]
        if dg.zenith_screws:
            md.append(f"- **Screw moves:** {_screw_line(dg.zenith_screws)}")
        if z.overhang_error_mm is not None:
            md.append(
                "- **Overhang check (joint fit):** "
                f"{_pm(z.overhang_error_mm, z.overhang_sigma_mm, ' mm')}; "
                "zenith in that fit "
                f"{_pm(z.zenith_joint_deg, z.zenith_joint_sigma_deg)}."
            )
        if z.slope_vs_geometry is not None:
            md.append(
                "- **Polarity check:** slope against arm geometry "
                f"{z.slope_vs_geometry:+.2f} ± "
                f"{z.slope_sigma:.2f} "
                f"({'consistent' if z.polarity_ok else 'looks inverted'})."
            )
        md.append(
            "- **L−R horizontal angle:** "
            f"{_pm(z.lr_fm_diff_deg, z.lr_fm_diff_sigma_deg)}."
        )
    else:
        md.append("No lateral bands in this run, so zenith was not estimated.")

    md += ["", f"## 5. VTA: vertical bands (θR = {v.theta_r_deg}°)", ""]
    if _ver(rep):
        md += [
            "| Band | Radius (mm) | VTA L (°) | VTA R (°) | Error ± σ (°) | IMD L / "
            "R (%) |",
            "|---|---|---|---|---|---|",
        ]
        for b in _ver(rep):
            L, R = b.channels["L"], b.channels["R"]
            md.append(
                f"| {b.spec.label} | {b.spec.groove_radius_m * 1000:.0f} | "
                f"{L.angle_deg:.2f} | "
                f"{R.angle_deg:.2f} | {b.angle_error_deg:+.2f} ± "
                f"{b.angle_sigma_deg:.2f} | "
                f"{L.imd_pct:.2f} / {R.imd_pct:.2f} |"
            )
        md += [
            "",
            f"- **VTA:** {v.vta_deg:.2f}°, error {_pm(v.error_deg, v.sigma_deg)}.",
            f"- **Tower change:** {v.tower_change_mm:+.1f} mm at "
            f"{v.deg_per_mm:.3f}°/mm "
            "(negative = lower the pivot).",
            f"- **L−R VTA:** {v.lr_diff_deg:+.2f}°.",
        ]
    else:
        md.append("No vertical bands in this run, so VTA was not estimated.")

    md += [
        "",
        "## 6. IMD detail (REW-style)",
        "",
        "Sidebands in dBc re carrier. IMD % is the root-sum-square of sidebands n = "
        "1–3. "
        "FM-IM is the part explained by the tracking angle, AM-IM the tracing part.",
        "",
        "| Band | Ch | IMD % | d2L | d2H | d3L | d3H | d4L | d4H | FM-IM % | AM-IM % "
        "| H2 dBc | H3 dBc | THD % |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for b in rep.bands:
        for ch in ("L", "R"):
            c = b.channels[ch]
            md.append(
                f"| {b.spec.label} | {ch} | {c.imd_pct:.2f} | {_sb(c, 'd2L'):.1f} | "
                f"{_sb(c, 'd2H'):.1f} | "
                f"{_sb(c, 'd3L'):.1f} | {_sb(c, 'd3H'):.1f} | {_sb(c, 'd4L'):.1f} | "
                f"{_sb(c, 'd4H'):.1f} | "
                f"{c.fm_im_pct:.2f} | {c.am_im_pct:.2f} | "
                f"{c.harmonics_dbc.get(2, 0):.1f} | "
                f"{c.harmonics_dbc.get(3, 0):.1f} | {c.thd_pct:.2f} |"
            )

    md += [
        "",
        "## 7. Data quality",
        "",
        "| Band | Source | Span (s) | Found by | L/R phase | Balance L−R | f_low L "
        "(Hz) | f_carrier L (Hz) | Speed | Conf L / R |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for b in rep.bands:
        L, R = b.channels["L"], b.channels["R"]
        md.append(
            f"| {b.spec.label} | {b.source} | {b.start_s:.1f}–{b.end_s:.1f} | "
            f"{b.identified_by} | "
            f"{b.lr_phase_deg:+.0f}° | {b.lr_balance_db:+.2f} dB | {L.f_low_hz:.2f} | "
            f"{L.f_carrier_hz:.2f} | {L.speed_error_pct:+.2f} % | {L.confidence} / "
            f"{R.confidence} |"
        )
    skipped = [
        (c.path.rsplit("/", 1)[-1], s)
        for c in rep.captures
        for s in c.segments
        if s["band"] is None
    ]
    if skipped:
        md += ["", "Segments found but not used:", ""]
        md += [
            f"- {f}: {s['modulation']} {s['tone_hz']} Hz at "
            f"{s['start_s']:.1f}–{s['end_s']:.1f} s "
            f"({s['reason']})"
            for f, s in skipped
        ]
    md += ["", "## 8. Limits of this run", ""]
    md += [f"- {s}" for s in dg.limits]
    md.append("")
    return "\n".join(md)


# ── JSON ─────────────────────────────────────────────────────────────────────


def _jsonable(o: object) -> object:
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, complex):
        return [o.real, o.imag]
    raise TypeError(f"not JSON serialisable: {type(o)}")


def render_json(rep: SessionReport) -> str:
    """Render the full report as JSON (schema ``str112-vta-zenith/1``)."""
    return (
        json.dumps(rep.to_dict(), indent=2, default=_jsonable, ensure_ascii=False)
        + "\n"
    )
