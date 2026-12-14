# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Command-line interface: ``str112`` / ``python -m str112``.

Pseudo-code::

    main(argv):
        args = parse(argv)
        if --info:       print version, credits and licence, exit
        if --list-bands: print table, exit
        if --self-test:  synthetic side with known errors → check, exit
        if --sweep-plan: print the positioning sequence, exit
        arm  = geometry from --alignment or --arm-length/--offset/--overhang
        inputs = [(path, band or None) for each positional]  # path@band allowed
        report = analyse_captures(inputs, arm, options)      # or demo audio
        with --sweep: inputs are STEP:FILE[@BAND]; group by step →
                      analyse_sweep(steps, arm, mount) → sweep report
        print ASCII (unless --quiet); write .txt/.md/.json to --out-dir
        exit 0, or 2 if no band was analysed
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from dataclasses import replace

import numpy as np
import soundfile as sf

from . import __version__
from .bands import band_table_text, parse_band
from .config import Config, ConfigError, dump_config, load_config, options_dict
from .config import parse_formats as _parse_formats
from .geometry import ALIGNMENT_NULLS_MM, ArmGeometry, geometry_from_alignment
from .report import render_ascii, render_json, render_markdown
from .session import Options, analyse_captures
from .sweep import CartridgeMount, SweepStep, analyse_sweep, group_steps, sweep_plan
from .sweep_report import (
    render_sweep_ascii,
    render_sweep_json,
    render_sweep_markdown,
)
from .synth import SyntheticTruth, side_audio

_EXT = {"ascii": "txt", "md": "md", "json": "json"}

EPILOG = """\
examples:
  str112 side_b.wav                         find every band by content
  str112 lat400.wav@lat400+6 v6.wav@vert400+6   one file per band
  str112 band.wav --band lat200+9           a single band
  str112 side_b.wav --eq riaa               capture made through a RIAA stage
  str112 side_b.wav --format md,json --out-dir ~/MISC/JSON/calibration_runs/RUN/analysis
  str112 side_b.wav --config my_rig.json    arm, cartridge and outputs from a file
  str112 --config my_rig.json --write-config -   show the settings that would be used
  str112 side_b.wav --actions-only          only the adjustments and the procedure
  str112 --demo --demo-zenith 0.8           SYNTHETIC side with planted errors (no WAV)
  str112 --sweep base:b1.wav in0.1:b2.wav base2:b3.wav out0.1:b4.wav base3:b5.wav
                                            zenith sweep: toe steps at one screw
  str112 --sweep-plan --sweep-step 0.1      suggested positioning sequence
  str112 --list-bands                       STR-112 band table
  str112 --info                             version, credits and licence
"""


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    p = argparse.ArgumentParser(
        prog="str112",
        description=(
            "VTA and zenith diagnostics from CBS STR-112 two-tone bands. "
            "Text output (ASCII, Markdown, JSON) with a corrective procedure."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "inputs", nargs="*", help="capture file(s); append @BAND to label one"
    )
    p.add_argument("--band", help="band of every unlabelled input, e.g. lat400+9")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    g = p.add_argument_group("configuration")
    g.add_argument(
        "--config",
        metavar="FILE",
        help="JSON file with arm, cartridge, capture and output settings; "
        "options given on the command line override it",
    )
    g.add_argument(
        "--write-config",
        metavar="FILE",
        help="write the effective settings as a config file ('-' = stdout); "
        "exits unless captures are given",
    )

    g = p.add_argument_group("output")
    g.add_argument("--format", help="ascii, md, json, or a comma list (default ascii)")
    g.add_argument("--out-dir", help="write <run>-str112-<tag>.{txt,md,json} here")
    g.add_argument("--tag", help="label in output file names (default vta-zenith)")
    g.add_argument("--run-id", default="", help="run id (default: UTC time stamp)")
    g.add_argument("--quiet", action="store_true", help="do not print the ASCII report")
    g.add_argument(
        "--actions-only",
        action=argparse.BooleanOptionalAction,
        help="ASCII and Markdown show only the adjustments and corrective procedure "
        "(JSON stays complete)",
    )

    g = p.add_argument_group("capture")
    g.add_argument(
        "--eq",
        choices=("flat", "riaa"),
        help="flat = preamp bypass/flat; riaa = undo RIAA (default flat)",
    )
    g.add_argument("--rpm", type=float, help="turntable speed (default 33.333)")
    g.add_argument(
        "--swap-channels",
        action=argparse.BooleanOptionalAction,
        help="L and R reversed in the capture",
    )
    g.add_argument(
        "--hta-sign",
        type=float,
        choices=(1.0, -1.0),
        help="horizontal sign convention, +1 or -1 (default +1)",
    )
    g.add_argument(
        "--theta-r-vertical",
        type=float,
        help="record's vertical angle θR in degrees (default 16.5)",
    )
    g.add_argument("--min-band-seconds", type=float, help="default 4")

    g = p.add_argument_group("arm geometry (defaults: Kuzma 313, Baerwald)")
    g.add_argument("--arm-length", type=float, help="effective length, mm")
    g.add_argument("--offset", type=float, help="offset angle, degrees")
    g.add_argument("--overhang", type=float, help="overhang, mm")
    g.add_argument(
        "--alignment",
        choices=sorted(ALIGNMENT_NULLS_MM),
        help="compute offset and overhang from the arm length",
    )
    g.add_argument("--arm-name", default=None, help="label for reports")

    g = p.add_argument_group("zenith sweep (cartridge pivoted on one screw)")
    g.add_argument(
        "--sweep",
        action="store_true",
        help="inputs are STEP:FILE[@BAND] with STEP base, base2, in0.1, out0.1 "
        "(mm at the moving screw; in = toe-in); fit the best toe setting",
    )
    g.add_argument(
        "--sweep-plan",
        action="store_true",
        help="print the suggested positioning sequence and exit",
    )
    g.add_argument(
        "--sweep-step", type=float, default=0.1, help="step for --sweep-plan, mm"
    )
    g.add_argument(
        "--screw-spacing", type=float, help="mounting screw spacing, mm (12.7)"
    )
    g.add_argument(
        "--fixed-screw",
        choices=("inner", "outer"),
        help="screw that stays put (pivot); inner = spindle side (default inner)",
    )
    g.add_argument(
        "--stylus-forward",
        type=float,
        help="stylus tip ahead of the screw line, mm (default 9.5)",
    )
    g.add_argument(
        "--sweep-demo",
        action="store_true",
        help="analyse a SYNTHETIC 5-step sweep (zenith from --demo-zenith)",
    )

    g = p.add_argument_group("checks")
    g.add_argument(
        "--demo",
        action="store_true",
        help="analyse a SYNTHETIC side with planted errors (not a recording)",
    )
    g.add_argument("--demo-zenith", type=float, default=0.8)
    g.add_argument("--demo-vta-error", type=float, default=1.5)
    g.add_argument(
        "--self-test", action="store_true", help="verify the analyser and exit"
    )
    g.add_argument(
        "--list-bands", action="store_true", help="print the band table and exit"
    )
    g.add_argument(
        "--info",
        action="store_true",
        help="print version, credits and licence, and exit",
    )
    return p


def arm_from_args(
    args: argparse.Namespace, base: ArmGeometry | None = None
) -> ArmGeometry:
    """Apply the command-line arm options on top of ``base`` (config or default).

    ``--alignment`` recomputes offset and overhang for the arm length; then
    each of ``--arm-length``, ``--offset`` and ``--overhang`` that was given
    replaces that one value.
    """
    arm = base or ArmGeometry()
    length = args.arm_length if args.arm_length is not None else arm.effective_length_mm
    changed = False
    if args.alignment:
        arm = geometry_from_alignment(length, args.alignment)
        changed = True
    for attr, value in (
        ("effective_length_mm", args.arm_length),
        ("offset_deg", args.offset),
        ("overhang_mm", args.overhang),
    ):
        if value is not None and value != getattr(arm, attr):
            arm = replace(arm, **{attr: value})
            changed = True
    if changed and not args.arm_name:
        arm = replace(
            arm,
            name=f"{arm.effective_length_mm:.0f} mm, offset {arm.offset_deg:.2f}°, "
            f"overhang {arm.overhang_mm:.2f} mm",
        )
    if args.arm_name:
        arm = replace(arm, name=args.arm_name)
    return arm


def effective_config(args: argparse.Namespace) -> Config:
    """Merge built-in defaults, the --config file and command-line options."""
    cfg = load_config(args.config) if args.config else Config()
    updates = {
        "eq": args.eq,
        "rpm": args.rpm,
        "swap_channels": args.swap_channels,
        "hta_sign": args.hta_sign,
        "theta_r_vertical_deg": args.theta_r_vertical,
        "min_band_seconds": args.min_band_seconds,
        "out_dir": args.out_dir,
        "tag": args.tag,
        "actions_only": args.actions_only,
    }
    cfg = replace(cfg, **{k: v for k, v in updates.items() if v is not None})
    mount = {
        "screw_spacing_mm": args.screw_spacing,
        "fixed_screw": args.fixed_screw,
        "stylus_forward_mm": args.stylus_forward,
    }
    mount = {k: v for k, v in mount.items() if v is not None}
    if mount:
        cfg = replace(cfg, mount=replace(cfg.mount, **mount))
    if args.format:
        cfg = replace(cfg, formats=_parse_formats(args.format))
    return replace(cfg, arm=arm_from_args(args, cfg.arm))


def parse_inputs(args: argparse.Namespace, theta_r_vertical: float) -> list:
    """Return [(path, BandSpec or None)] from positionals and --band."""
    default = parse_band(args.band, theta_r_vertical) if args.band else None
    out = []
    for item in args.inputs:
        path, _, label = item.partition("@")
        if not os.path.isfile(path):
            raise FileNotFoundError(f"No such capture: {path}")
        out.append((path, parse_band(label, theta_r_vertical) if label else default))
    return out


def parse_sweep_inputs(args: argparse.Namespace, theta_r_vertical: float) -> list:
    """Return sweep steps from ``STEP:FILE[@BAND]`` positionals."""
    default = parse_band(args.band, theta_r_vertical) if args.band else None
    items = []
    for item in args.inputs:
        step, sep, rest = item.partition(":")
        if not sep:
            raise ValueError(
                f"sweep input {item!r} must be STEP:FILE, e.g. base:b1.wav"
            )
        path, _, label = rest.partition("@")
        if not os.path.isfile(path):
            raise FileNotFoundError(f"No such capture: {path}")
        spec = parse_band(label, theta_r_vertical) if label else default
        items.append((step, path, spec))
    return group_steps(items)


def demo_sweep_steps(
    arm: ArmGeometry, mount: CartridgeMount, zenith_deg: float, rpm: float, tmp: str
) -> list[SweepStep]:
    """Write a SYNTHETIC 5-step sweep (B2 and B10) to ``tmp`` and return its steps."""
    bands = [parse_band("lat400+6"), parse_band("lat200+6")]
    steps = []
    for i, (name, mm) in enumerate(
        [("base", 0.0), ("in0.1", 0.1), ("base2", 0.0), ("out0.1", -0.1), ("base3", 0)]
    ):
        _, dbeta, dl = mount.step(mm, arm)
        arm_t = replace(
            arm,
            effective_length_mm=arm.effective_length_mm + dl,
            overhang_mm=arm.overhang_mm + dl,
        )
        truth = SyntheticTruth(zenith_deg - dbeta, 0.0, 0.0)
        audio, _ = side_audio(arm_t, truth, band_seconds=6.0, bands=bands, rpm=rpm)
        path = os.path.join(tmp, f"SYNTHETIC_sweep_{i + 1}_{name}.wav")
        sf.write(path, audio.astype(np.float32), 48000, subtype="FLOAT")
        steps.append(SweepStep(name, mm, [(path, None)]))
    return steps


def run_sweep(args: argparse.Namespace, cfg: Config, opts: Options) -> int:
    """Run ``--sweep`` / ``--sweep-demo`` and write its reports."""
    try:
        if args.sweep_demo:
            steps = demo_sweep_steps(
                cfg.arm, cfg.mount, args.demo_zenith, cfg.rpm, tempfile.mkdtemp()
            )
            print(
                "[sweep-demo] SYNTHETIC signal, not a recording: planted zenith "
                f"{args.demo_zenith:+.2f}° at the mark",
                file=sys.stderr,
            )
        else:
            steps = parse_sweep_inputs(args, cfg.theta_r_vertical_deg)
        tag = cfg.tag if cfg.tag != "vta-zenith" else "zenith-sweep"
        report = analyse_sweep(
            steps,
            cfg.arm,
            cfg.mount,
            opts,
            tag=tag,
            run_id=args.run_id,
            cartridge=cfg.cartridge,
            config_file=cfg.source,
            synthetic={"zenith_deg": args.demo_zenith} if args.sweep_demo else None,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"str112: {exc}", file=sys.stderr)
        return 2
    rendered = {
        "ascii": render_sweep_ascii(report, actions_only=cfg.actions_only),
        "md": render_sweep_markdown(report, actions_only=cfg.actions_only),
        "json": render_sweep_json(report),
    }
    _emit(rendered, cfg.formats, cfg.out_dir, f"{report.run_id}-str112-{tag}", args)
    return 0 if any(p.n_lateral for p in report.points) else 2


def _emit(rendered: dict, formats, out_dir, stem: str, args) -> None:
    """Print and write rendered reports."""
    formats = list(formats)
    if not args.quiet:
        if out_dir or formats == ["ascii"]:
            print(rendered["ascii"])
        else:
            for f in formats:
                print(rendered[f])
    if out_dir:
        os.makedirs(os.path.expanduser(out_dir), exist_ok=True)
        for f in formats:
            path = os.path.join(os.path.expanduser(out_dir), f"{stem}.{_EXT[f]}")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(rendered[f])
            print(f"wrote {path}", file=sys.stderr)


ORIGINAL_SCRIPT_URL = (
    "https://www.audiosciencereview.com/forum/index.php?threads/s"
    "cript-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496"
)


def info_text() -> str:
    """Return the ``--info`` text: version, credits, references and licence.

    This is the only place in the program output that names the original
    author; the analysis reports do not.
    """
    return "\n".join(
        [
            f"str112-vta-zenith {__version__}",
            "VTA and zenith diagnostics from CBS STR-112 test-record captures.",
            "",
            "Credits",
            '  With thanks to Balle Clorin ("ersol") for his inspirational',
            "  'Script for intermodulation distortion testing of vinyl playback,",
            "  setting VTA, Zenith etc by test record', published on Audio Science",
            "  Review. This package is reworked from revision REV-23 of that script.",
            f"  {ORIGINAL_SCRIPT_URL}",
            "",
            "References",
            "  US Patent 4,359,768, Vertical tracking angle meter (Abbagnaro and Gust,",
            "  CBS Inc., 1982).",
            "  White and Gust (1979), JAES 27(3) 121-133 and 27(4) 242-249:",
            "  FM distortion and tracking angles measured with the STR-112.",
            "",
            "Licence",
            "  MIT. Copyright (c) 2026 Charles. See LICENSE for the full text and",
            "  the third-party notice.",
            "  https://github.com/cport101/str112-vta-zenith",
        ]
    )


def run_self_test(fs: float = 48000.0) -> bool:
    """Analyse a short synthetic side with known errors and check the readings.

    Injects zenith +0.80°, VTA error +1.50° and an L−R horizontal difference
    of 0.30°, then requires each to be read back within 0.10°.
    """
    arm = ArmGeometry()
    truth = SyntheticTruth(zenith_deg=0.8, vta_error_deg=1.5, lr_lateral_diff_deg=0.3)
    audio, _ = side_audio(arm, truth, fs=fs, band_seconds=7.0)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "selftest.wav")
        sf.write(path, audio.astype(np.float32), int(fs), subtype="FLOAT")
        rep = analyse_captures([(path, None)], arm, Options())
    z, v = rep.diagnosis.zenith, rep.diagnosis.vta
    checks = [
        ("bands found", len(rep.bands), 14, 0),
        ("zenith °", z.zenith_deg, truth.zenith_deg, 0.10),
        ("VTA error °", v.error_deg, truth.vta_error_deg, 0.10),
        ("L−R horizontal °", z.lr_fm_diff_deg, truth.lr_lateral_diff_deg, 0.10),
    ]
    ok = True
    for name, got, want, tol in checks:
        good = got is not None and abs(got - want) <= tol
        ok &= good
        print(
            f"  {'PASS' if good else 'FAIL'}  {name:<18} read {got:+.3f}  injected "
            f"{want:+.3f}"
        )
    print(f"str112 {__version__} self-test {'PASSED' if ok else 'FAILED'}")
    return ok


def main(argv: list[str] | None = None) -> int:
    """Run the command line. Returns the process exit code."""
    args = build_parser().parse_args(argv)
    if args.info:
        print(info_text())
        return 0
    if args.list_bands:
        print(band_table_text())
        return 0
    if args.self_test:
        return 0 if run_self_test() else 1

    try:
        cfg = effective_config(args)
    except ConfigError as exc:
        print(f"str112: {exc}", file=sys.stderr)
        return 2
    if args.write_config:
        text = dump_config(cfg)
        if args.write_config == "-":
            sys.stdout.write(text)
        else:
            with open(
                os.path.expanduser(args.write_config), "w", encoding="utf-8"
            ) as fh:
                fh.write(text)
            print(f"wrote {args.write_config}", file=sys.stderr)
        if not args.inputs and not (args.demo or args.sweep_demo):
            return 0
    if args.sweep_plan:
        print(f"Suggested zenith sweep ({args.sweep_step:g} mm steps)")
        for i, step in enumerate(sweep_plan(args.sweep_step, cfg.mount), 1):
            print(f"{i:>2}. {step}")
        return 0
    if args.sweep or args.sweep_demo:
        return run_sweep(args, cfg, Options(**options_dict(cfg)))
    if not args.inputs and not args.demo:
        build_parser().print_usage(sys.stderr)
        print("str112: give a capture file, or --demo / --self-test", file=sys.stderr)
        return 2

    formats, out_dir, tag = list(cfg.formats), cfg.out_dir, cfg.tag
    opts = Options(**options_dict(cfg))
    try:
        if args.demo:
            truth = SyntheticTruth(args.demo_zenith, args.demo_vta_error, 0.0)
            audio, _ = side_audio(cfg.arm, truth, rpm=cfg.rpm)
            tmp = tempfile.mkdtemp()
            path = os.path.join(tmp, "SYNTHETIC_demo_side_b.wav")
            sf.write(path, audio.astype(np.float32), 48000, subtype="FLOAT")
            inputs = [(path, None)]
            print(
                "[demo] SYNTHETIC signal, not a recording: planted zenith "
                f"{args.demo_zenith:+.2f}°, VTA error {args.demo_vta_error:+.2f}°",
                file=sys.stderr,
            )
        else:
            inputs = parse_inputs(args, cfg.theta_r_vertical_deg)
        report = analyse_captures(
            inputs,
            cfg.arm,
            opts,
            tag=tag,
            run_id=args.run_id,
            cartridge=cfg.cartridge,
            config_file=cfg.source,
            synthetic=(
                {
                    "zenith_deg": args.demo_zenith,
                    "vta_error_deg": args.demo_vta_error,
                    "theta_r_vertical_deg": cfg.theta_r_vertical_deg,
                }
                if args.demo
                else None
            ),
            mount=cfg.mount,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"str112: {exc}", file=sys.stderr)
        return 2

    rendered = {
        "ascii": render_ascii(report, actions_only=cfg.actions_only),
        "md": render_markdown(report, actions_only=cfg.actions_only),
        "json": render_json(report),
    }
    _emit(rendered, formats, out_dir, f"{report.run_id}-str112-{tag}", args)
    return 0 if report.bands else 2


if __name__ == "__main__":
    sys.exit(main())
