# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""ASCII, Markdown and JSON renderers for a zenith sweep.

Layout, in both text formats::

    header (run, arm, mount, cartridge)
    DIAGNOSIS · WHAT TO ADJUST     findings, then the corrective procedure
    SWEEP POINTS                   one row per capture position
    FITS                           FM line, IMD parabolas, repeatability
    SUGGESTED POSITIONING SEQUENCE the plan for this mount and step size
"""

from __future__ import annotations

import json

from .report import (
    _STATUS,
    REPORT_WIDTH,
    ReportBox,
    _cartridge_text,
    _f,
    _jsonable,
)
from .sweep import SweepReport


def _synthetic_text(syn: dict) -> str:
    return (
        "SYNTHETIC SWEEP (--sweep-demo): generated in software, not a recording. "
        f"Planted zenith at the mark {syn['zenith_deg']:+.2f}°."
    )


def _header(rep: SweepReport) -> list[tuple[str, str]]:
    m, a = rep.mount, rep.arm
    rows = [
        ("Run", f"{rep.run_id}  ({rep.created_utc}, {rep.tool} {rep.version})"),
        (
            "Arm",
            f"{a.name}: L {a.effective_length_mm:.1f} mm, offset {a.offset_deg:.2f}°, "
            f"overhang {a.overhang_mm:.2f} mm",
        ),
        (
            "Mount",
            f"screws {m.screw_spacing_mm:g} mm apart, {m.fixed_screw} fixed (pivot), "
            f"{m.moving_screw} moved; stylus {m.stylus_forward_mm:g} mm ahead of the "
            f"screws; Δβ/φ = {m.beta_per_toe(a):.3f}",
        ),
    ]
    if rep.cartridge:
        rows.append(("Cartridge", _cartridge_text(rep.cartridge)))
    if rep.config_file:
        rows.append(("Config", rep.config_file))
    rows.append(("Capture EQ / speed", f"{rep.options.eq} / {rep.options.rpm:g} rpm"))
    return rows


def _point_rows(rep: SweepReport) -> list[list[str]]:
    rows = []
    for p in rep.points:
        rows.append(
            [
                str(p.index + 1),
                p.name,
                f"{p.toe_mm:+.2f}",
                f"{p.delta_beta_deg:+.2f}",
                f"{p.delta_length_mm:+.3f}",
                (
                    f"{p.zenith_deg:+.2f} ± {p.zenith_sigma_deg or 0:.2f}"
                    if p.zenith_deg is not None
                    else "—"
                ),
                _f(p.zenith_corr_deg),
                _f(p.imd_pct, ".3f"),
                _f(p.fm_im_pct, ".3f"),
                str(p.n_lateral),
            ]
        )
    return rows


_COLS = [
    "#",
    "Step",
    "Toe mm",
    "Δβ °",
    "ΔL mm",
    "Zenith °",
    "Drift-corr °",
    "IMD %",
    "FM-IM %",
    "Bands",
]


_ASCII_COLS = [
    "#",
    "Step",
    "Toe mm",
    "Δβ °",
    "ΔL mm",
    "Zenith ± σ °",
    "Corr °",
    "IMD %",
    "FM-IM %",
    "Bands",
]


def _fit_lines(rep: SweepReport) -> list[tuple[str, str]]:
    fm, imd, b, rec = rep.fm, rep.imd, rep.baseline, rep.recommendation
    out = [
        (
            "Zenith at the mark (FM)",
            f"{_f(fm.baseline_zenith_deg)}° ± {_f(fm.baseline_sigma_deg, '.2f')}°",
        ),
        (
            "Slope per applied degree",
            (f"{fm.slope:+.3f} ± {fm.slope_sigma:.3f} (expected −1); using {fm.method}")
            if fm.slope is not None
            else f"not measured; using {fm.method}",
        ),
        (
            "Best Δβ / toe",
            f"{_f(rec.get('delta_beta_deg'))}° ± {_f(rec.get('sigma_deg'), '.2f')}° "
            f"→ {_f(rec.get('toe_mm'))} mm ± {_f(rec.get('toe_mm_sigma'), '.2f')} mm "
            f"at the {rep.mount.moving_screw} screw",
        ),
        (
            "Base repeatability",
            f"{b['n']} captures, zenith spread "
            f"{_f(b.get('zenith_spread_deg'), '.3f')}°, IMD spread "
            f"{_f(b.get('imd_spread_pct'), '.3f')} %, drift "
            f"{_f(b.get('zenith_drift_deg'), '+.3f')}°",
        ),
    ]
    if imd:
        out.append(
            (
                "Zenith from IMD minima",
                f"{_f(imd.zenith_deg)}° ± {_f(imd.zenith_sigma_deg, '.2f')}° "
                "(each band's minimum minus its arm error)",
            )
        )
        for k, v in imd.per_band.items():
            out.append(
                (
                    f"  {k}",
                    f"IMD minimum at Δβ {_f(v['minimum_delta_beta_deg'])}°, arm error "
                    f"{_f(v['geometric_error_deg'])}° → zenith {_f(v['zenith_deg'])}°",
                )
            )
        if imd.raw_minimum_deg is not None:
            raw_mm = rep.mount.toe_mm(
                imd.raw_minimum_deg / rep.mount.beta_per_toe(rep.arm)
            )
            out.append(
                (
                    "Uncorrected IMD minimum",
                    f"Δβ {imd.raw_minimum_deg:+.2f}° ({raw_mm:+.2f} mm). This is where "
                    "IMD alone would put the cartridge: it also offsets the arm's "
                    "tracking error at the played radii.",
                )
            )
        if imd.note:
            out.append(("IMD note", imd.note))
    return out


# ── ASCII ────────────────────────────────────────────────────────────────────


def render_sweep_ascii(
    rep: SweepReport, width: int = REPORT_WIDTH, actions_only: bool = False
) -> str:
    """Render a sweep report as boxed ASCII text."""
    box = ReportBox(width)
    box.top("CBS STR-112 ZENITH SWEEP")
    for k, v in _header(rep):
        box.field(k, v)
    if rep.synthetic:
        box.rule()
        box.row(_synthetic_text(rep.synthetic))
    box.rule()
    box.row("DIAGNOSIS · WHAT TO ADJUST")
    for x in rep.findings:
        box.row(f"{_STATUS[x.status]} {x.title}  ({x.confidence})", hang=9)
        if x.action != x.evidence:
            box.row(f"         → {x.action}", hang=2)
        box.row(f"           {x.evidence}", hang=0)
    box.rule()
    box.row("CORRECTIVE PROCEDURE")
    for i, s in enumerate(rep.procedure, 1):
        box.row(f"{i:>2}. {s}", hang=3)
    if not actions_only:
        box.rule()
        box.row("SWEEP POINTS (Δβ = offset change, ΔL = overhang change)")
        w = [2, 7, 6, 6, 7, 13, 7, 6, 7, 5]
        head = " ".join(c.ljust(n) for c, n in zip(_ASCII_COLS, w, strict=True))
        box.raw("  " + head)
        for r in _point_rows(rep):
            r[1] = r[1][:7]
            r[6] = r[6][:7]
            box.raw("  " + " ".join(c.ljust(n) for c, n in zip(r, w, strict=True)))
        box.rule()
        box.row("FITS")
        for k, v in _fit_lines(rep):
            box.field(k, v)
        box.rule()
        box.row("SUGGESTED POSITIONING SEQUENCE")
        for i, s in enumerate(rep.plan, 1):
            box.row(f"{i:>2}. {s}", hang=3 if i < 10 else 4)
    box.bottom()
    return box.text()


# ── Markdown ─────────────────────────────────────────────────────────────────


def render_sweep_markdown(rep: SweepReport, actions_only: bool = False) -> str:
    """Render a sweep report as Markdown."""
    md = ["# CBS STR-112 zenith sweep", "", "| | |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in _header(rep)]
    md.append("")
    if rep.synthetic:
        md += [f"> **{_synthetic_text(rep.synthetic)}**", ""]
    md += ["## 1. What to adjust", ""]
    for x in rep.findings:
        md.append(
            f"- **[{x.status}] {x.title}** ({x.confidence}). {x.action} {x.evidence}"
        )
    md += ["", "## 2. Corrective procedure", ""]
    md += [f"{i}. {s}" for i, s in enumerate(rep.procedure, 1)]
    if actions_only:
        return "\n".join([*md, ""])
    md += [
        "",
        "## 3. Sweep points",
        "",
        "| " + " | ".join(_COLS) + " |",
        "|" + "---|" * len(_COLS),
    ]
    md += ["| " + " | ".join(r) + " |" for r in _point_rows(rep)]
    md += ["", "## 4. Fits", "", "| | |", "|---|---|"]
    md += [f"| {k.strip()} | {v} |" for k, v in _fit_lines(rep)]
    md += ["", "## 5. Suggested positioning sequence", ""]
    md += [f"{i}. {s}" for i, s in enumerate(rep.plan, 1)]
    md.append("")
    return "\n".join(md)


# ── JSON ─────────────────────────────────────────────────────────────────────


def render_sweep_json(rep: SweepReport) -> str:
    """Render the full sweep as JSON (schema ``str112-sweep/1``)."""
    return (
        json.dumps(rep.to_dict(), indent=2, default=_jsonable, ensure_ascii=False)
        + "\n"
    )
