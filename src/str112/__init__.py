# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""CBS STR-112 VTA and zenith diagnostics.

Library use::

    from str112 import ArmGeometry, analyse_captures, render_markdown

    report = analyse_captures([("side_b.wav", None)], ArmGeometry())
    print(render_markdown(report))
    print(report.diagnosis.zenith.zenith_deg)
"""

__version__ = "1.6.0"

from .bands import BandSpec, band_spec, parse_band
from .config import Config, ConfigError, load_config
from .geometry import ArmGeometry, geometry_from_alignment
from .report import render_ascii, render_json, render_markdown
from .session import Options, SessionReport, analyse_captures
from .sweep import CartridgeMount, SweepReport, analyse_sweep

__all__ = [
    "ArmGeometry",
    "BandSpec",
    "CartridgeMount",
    "Config",
    "ConfigError",
    "Options",
    "SessionReport",
    "SweepReport",
    "__version__",
    "analyse_captures",
    "analyse_sweep",
    "band_spec",
    "geometry_from_alignment",
    "load_config",
    "parse_band",
    "render_ascii",
    "render_json",
    "render_markdown",
]
