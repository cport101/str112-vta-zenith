# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""CBS STR-112 VTA and zenith diagnostics.

Library use::

    from str112 import ArmGeometry, analyse_captures, render_markdown

    report = analyse_captures([("side_b.wav", None)], ArmGeometry())
    print(render_markdown(report))
    print(report.diagnosis.zenith.zenith_deg)
"""

__version__ = "1.1.0"

from .bands import BandSpec, band_spec, parse_band
from .config import Config, ConfigError, load_config
from .geometry import ArmGeometry, geometry_from_alignment
from .report import render_ascii, render_json, render_markdown
from .session import Options, SessionReport, analyse_captures

__all__ = [
    "ArmGeometry",
    "BandSpec",
    "Config",
    "ConfigError",
    "Options",
    "SessionReport",
    "__version__",
    "analyse_captures",
    "band_spec",
    "geometry_from_alignment",
    "load_config",
    "parse_band",
    "render_ascii",
    "render_json",
    "render_markdown",
]
