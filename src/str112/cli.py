# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""Command-line interface: ``str112`` / ``python -m str112``.

Pseudo-code::

    main(argv):
        args = parse(argv)
        if --list-bands: print table, exit
        if --self-test:  synthetic side with known errors → check, exit
        arm  = geometry from --alignment or --arm-length/--offset/--overhang
        inputs = [(path, band or None) for each positional]  # path@band allowed
        report = analyse_captures(inputs, arm, options)      # or demo audio
        print ASCII (unless --quiet); write .txt/.md/.json to --out-dir
        exit 0, or 2 if no band was analysed
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile

import numpy as np
import soundfile as sf

from . import __version__
from .bands import THETA_R_VERTICAL_DEG, band_table_text, parse_band
from .geometry import ALIGNMENT_NULLS_MM, ArmGeometry, geometry_from_alignment
from .report import render_ascii, render_json, render_markdown
from .session import Options, analyse_captures
from .synth import SyntheticTruth, side_audio

FORMATS = ("ascii", "md", "json")
_EXT = {"ascii": "txt", "md": "md", "json": "json"}

EPILOG = """\
examples:
  str112 side_b.wav                         find every band by content
  str112 lat400.wav@lat400+6 v6.wav@vert400+6   one file per band
  str112 band.wav --band lat200+9           a single band
  str112 side_b.wav --eq riaa               capture made through a RIAA stage
  str112 side_b.wav --format md,json --out-dir ~/MISC/JSON/calibration_runs/RUN/analysis
  str112 --demo --demo-zenith 0.8           synthetic side with a known zenith error
  str112 --list-bands                       STR-112 band table
"""


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    d = ArmGeometry()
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

    g = p.add_argument_group("output")
    g.add_argument("--format", default="ascii", help="ascii, md, json, or a comma list")
    g.add_argument("--out-dir", help="write <run>-str112-<tag>.{txt,md,json} here")
    g.add_argument("--tag", default="vta-zenith", help="label in output file names")
    g.add_argument("--run-id", default="", help="run id (default: UTC time stamp)")
    g.add_argument("--quiet", action="store_true", help="do not print the ASCII report")

    g = p.add_argument_group("capture")
    g.add_argument(
        "--eq",
        choices=("flat", "riaa"),
        default="flat",
        help="flat = preamp bypass/flat; riaa = undo RIAA (default flat)",
    )
    g.add_argument("--rpm", type=float, default=33.333)
    g.add_argument("--swap-channels", action="store_true", help="L and R reversed")
    g.add_argument(
        "--hta-sign",
        type=float,
        choices=(1.0, -1.0),
        default=1.0,
        help="horizontal sign convention (+1 or -1)",
    )
    g.add_argument(
        "--theta-r-vertical",
        type=float,
        default=THETA_R_VERTICAL_DEG,
        help="record's vertical angle θR in degrees (default 16.5)",
    )
    g.add_argument("--min-band-seconds", type=float, default=4.0)

    g = p.add_argument_group("arm geometry (defaults: Kuzma 313, Baerwald)")
    g.add_argument(
        "--arm-length",
        type=float,
        default=d.effective_length_mm,
        help="effective length, mm",
    )
    g.add_argument(
        "--offset", type=float, default=d.offset_deg, help="offset angle, degrees"
    )
    g.add_argument("--overhang", type=float, default=d.overhang_mm, help="overhang, mm")
    g.add_argument(
        "--alignment",
        choices=sorted(ALIGNMENT_NULLS_MM),
        help="compute offset and overhang from the arm length",
    )
    g.add_argument("--arm-name", default=None, help="label for reports")

    g = p.add_argument_group("checks")
    g.add_argument("--demo", action="store_true", help="analyse a synthetic side")
    g.add_argument("--demo-zenith", type=float, default=0.8)
    g.add_argument("--demo-vta-error", type=float, default=1.5)
    g.add_argument(
        "--self-test", action="store_true", help="verify the analyser and exit"
    )
    g.add_argument(
        "--list-bands", action="store_true", help="print the band table and exit"
    )
    return p


def arm_from_args(args: argparse.Namespace) -> ArmGeometry:
    """Build the arm geometry from the command line."""
    if args.alignment:
        arm = geometry_from_alignment(args.arm_length, args.alignment)
    else:
        d = ArmGeometry()
        custom = (args.arm_length, args.offset, args.overhang) != (
            d.effective_length_mm,
            d.offset_deg,
            d.overhang_mm,
        )
        arm = ArmGeometry(
            args.arm_length,
            args.offset,
            args.overhang,
            f"{args.arm_length:.0f} mm, offset {args.offset}°, overhang "
            f"{args.overhang} mm"
            if custom
            else d.name,
        )
    if args.arm_name:
        arm = ArmGeometry(
            arm.effective_length_mm, arm.offset_deg, arm.overhang_mm, args.arm_name
        )
    return arm


def parse_inputs(args: argparse.Namespace) -> list:
    """Return [(path, BandSpec or None)] from positionals and --band."""
    default = parse_band(args.band, args.theta_r_vertical) if args.band else None
    out = []
    for item in args.inputs:
        path, _, label = item.partition("@")
        if not os.path.isfile(path):
            raise FileNotFoundError(f"No such capture: {path}")
        out.append(
            (path, parse_band(label, args.theta_r_vertical) if label else default)
        )
    return out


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
    if args.list_bands:
        print(band_table_text())
        return 0
    if args.self_test:
        return 0 if run_self_test() else 1

    formats = [f.strip() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        print(
            f"str112: unknown format(s) {bad}; choose from {FORMATS}", file=sys.stderr
        )
        return 2
    if not args.inputs and not args.demo:
        build_parser().print_usage(sys.stderr)
        print("str112: give a capture file, or --demo / --self-test", file=sys.stderr)
        return 2

    arm = arm_from_args(args)
    opts = Options(
        eq=args.eq,
        rpm=args.rpm,
        swap_channels=args.swap_channels,
        hta_sign=args.hta_sign,
        theta_r_vertical_deg=args.theta_r_vertical,
        min_band_seconds=args.min_band_seconds,
    )
    try:
        if args.demo:
            truth = SyntheticTruth(args.demo_zenith, args.demo_vta_error, 0.0)
            audio, _ = side_audio(arm, truth, rpm=args.rpm)
            tmp = tempfile.mkdtemp()
            path = os.path.join(tmp, "demo_side_b.wav")
            sf.write(path, audio.astype(np.float32), 48000, subtype="FLOAT")
            inputs = [(path, None)]
            print(
                f"[demo] synthetic side: zenith {args.demo_zenith:+.2f}°, "
                f"VTA error {args.demo_vta_error:+.2f}°",
                file=sys.stderr,
            )
        else:
            inputs = parse_inputs(args)
        report = analyse_captures(inputs, arm, opts, tag=args.tag, run_id=args.run_id)
    except (FileNotFoundError, ValueError) as exc:
        print(f"str112: {exc}", file=sys.stderr)
        return 2

    rendered = {
        "ascii": render_ascii(report),
        "md": render_markdown(report),
        "json": render_json(report),
    }
    if not args.quiet:
        if args.out_dir or formats == ["ascii"]:
            print(rendered["ascii"])
        else:
            for f in formats:
                print(rendered[f])
    if args.out_dir:
        os.makedirs(os.path.expanduser(args.out_dir), exist_ok=True)
        stem = f"{report.run_id}-str112-{args.tag}"
        for f in formats:
            path = os.path.join(os.path.expanduser(args.out_dir), f"{stem}.{_EXT[f]}")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(rendered[f])
            print(f"wrote {path}", file=sys.stderr)
    return 0 if report.bands else 2


if __name__ == "__main__":
    sys.exit(main())
