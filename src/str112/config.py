# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Charles
"""JSON configuration files: arm, cartridge, capture and output settings.

A configuration file keeps the attributes of one set-up (arm geometry,
cartridge, capture chain, preferred outputs) so they don't have to be typed
on every run. Every key is optional. Settings are applied in this order,
later ones winning::

    built-in defaults  →  --config FILE  →  command-line options

Example (``examples/config_kuzma313_anna.json``)::

    {
      "schema": "str112-config/1",
      "arm": {"name": "Kuzma Stogi REF 313", "effective_length_mm": 313.0,
              "offset_deg": 17.4, "overhang_mm": 13.0},
      "cartridge": {"name": "Ortofon MC Anna Boron", "vtf_g": 2.64},
      "capture": {"eq": "flat", "rpm": 33.333},
      "output": {"format": ["ascii", "md", "json"], "tag": "zenith"}
    }

The optional ``mount`` section (``screw_spacing_mm``, ``fixed_screw``,
``stylus_forward_mm``) describes how the cartridge is pivoted for a zenith
sweep (``--sweep``).

The arm can be given in one of three ways: ``offset_deg`` and
``overhang_mm``; ``alignment`` (baerwald, lofgren-b, stevenson); or
``null_radii_mm`` [inner, outer]. ``effective_length_mm`` is needed for the
last two. Unknown keys are rejected so a typo can't be silently ignored.

Pseudo-code::

    load_config(path):
        data = json.load(path); check schema and keys
        arm  = explicit | from alignment | from null radii | default
        return Config(arm, cartridge, capture/record/analysis/output values)

    merge_cli(config, args):          # each CLI option given wins
        arm      = config.arm, then --alignment, then --arm-length/--offset/--overhang
        settings = config value unless the option was given
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace

from .bands import THETA_R_VERTICAL_DEG
from .geometry import (
    ALIGNMENT_NULLS_MM,
    ArmGeometry,
    geometry_from_alignment,
    geometry_from_nulls,
)
from .sweep import CartridgeMount

SCHEMA = "str112-config/1"
FORMATS = ("ascii", "md", "json")

_SECTIONS = {
    "schema": None,
    "arm": {
        "name",
        "effective_length_mm",
        "offset_deg",
        "overhang_mm",
        "alignment",
        "null_radii_mm",
    },
    "cartridge": None,  # free-form: any keys, reported as given
    "capture": {"eq", "rpm", "swap_channels", "hta_sign"},
    "record": {"theta_r_vertical_deg"},
    "analysis": {"min_band_seconds"},
    "output": {"format", "out_dir", "tag", "actions_only"},
    "mount": {"screw_spacing_mm", "fixed_screw", "stylus_forward_mm"},
}


class ConfigError(ValueError):
    """A configuration file is unreadable or invalid."""


@dataclass(frozen=True)
class Config:
    """Effective settings for one run.

    Attributes
    ----------
    arm : ArmGeometry
    mount : CartridgeMount
        How the cartridge is pivoted for a zenith sweep (``--sweep``).
    cartridge : dict
        Free-form cartridge attributes (name, stylus, VTF, notes...), copied
        into the reports.
    eq, rpm, swap_channels, hta_sign : capture settings
    theta_r_vertical_deg : float
        Record's vertical recording angle.
    min_band_seconds : float
    formats : tuple of str
        Report formats to produce.
    out_dir : str or None
        Folder for report files (``~`` is expanded).
    tag : str
        Label in output file names.
    source : str or None
        File the configuration came from.
    """

    arm: ArmGeometry = field(default_factory=ArmGeometry)
    cartridge: dict = field(default_factory=dict)
    mount: CartridgeMount = field(default_factory=CartridgeMount)
    eq: str = "flat"
    rpm: float = 33.333
    swap_channels: bool = False
    hta_sign: float = 1.0
    theta_r_vertical_deg: float = THETA_R_VERTICAL_DEG
    min_band_seconds: float = 4.0
    formats: tuple = ("ascii",)
    out_dir: str | None = None
    tag: str = "vta-zenith"
    actions_only: bool = False
    source: str | None = None

    def to_dict(self) -> dict:
        """Return the configuration as a ``str112-config/1`` document."""
        out = {
            "schema": SCHEMA,
            "arm": {
                "name": self.arm.name,
                "effective_length_mm": round(self.arm.effective_length_mm, 4),
                "offset_deg": round(self.arm.offset_deg, 4),
                "overhang_mm": round(self.arm.overhang_mm, 4),
            },
            "cartridge": dict(self.cartridge),
            "mount": {
                "screw_spacing_mm": self.mount.screw_spacing_mm,
                "fixed_screw": self.mount.fixed_screw,
                "stylus_forward_mm": self.mount.stylus_forward_mm,
            },
            "capture": {
                "eq": self.eq,
                "rpm": self.rpm,
                "swap_channels": self.swap_channels,
                "hta_sign": self.hta_sign,
            },
            "record": {"theta_r_vertical_deg": self.theta_r_vertical_deg},
            "analysis": {"min_band_seconds": self.min_band_seconds},
            "output": {
                "format": list(self.formats),
                "tag": self.tag,
                "actions_only": self.actions_only,
            },
        }
        if self.out_dir:
            out["output"]["out_dir"] = self.out_dir
        return out


def _num(section: str, key: str, value: object, positive: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{section}.{key} must be a number, got {value!r}")
    if positive and value <= 0:
        raise ConfigError(f"{section}.{key} must be positive, got {value}")
    return float(value)


def parse_formats(value: object) -> tuple:
    """Accept ``"md,json"`` or ``["md", "json"]``; return a tuple of formats.

    Raises
    ------
    ConfigError
        If a format is unknown.
    """
    items = value.split(",") if isinstance(value, str) else value
    if not isinstance(items, (list, tuple)):
        raise ConfigError(f"output.format must be a list or string, got {value!r}")
    out = tuple(str(f).strip() for f in items if str(f).strip())
    bad = [f for f in out if f not in FORMATS]
    if bad or not out:
        raise ConfigError(f"unknown format(s) {bad or out}; choose from {FORMATS}")
    return out


def _arm_from_dict(a: dict) -> ArmGeometry:
    d = ArmGeometry()
    L = _num(
        "arm",
        "effective_length_mm",
        a.get("effective_length_mm", d.effective_length_mm),
    )
    ways = [k for k in ("alignment", "null_radii_mm") if k in a]
    explicit = [k for k in ("offset_deg", "overhang_mm") if k in a]
    if len(ways) > 1 or (ways and explicit):
        raise ConfigError(
            "arm: give offset_deg/overhang_mm, or alignment, or null_radii_mm (one way)"
        )
    if "alignment" in a:
        if a["alignment"] not in ALIGNMENT_NULLS_MM:
            raise ConfigError(
                f"arm.alignment must be one of {sorted(ALIGNMENT_NULLS_MM)}, "
                f"got {a['alignment']!r}"
            )
        arm = geometry_from_alignment(L, a["alignment"])
    elif "null_radii_mm" in a:
        nr = a["null_radii_mm"]
        if not (isinstance(nr, list) and len(nr) == 2):
            raise ConfigError("arm.null_radii_mm must be [inner, outer] in mm")
        r1, r2 = sorted(_num("arm", "null_radii_mm", v) for v in nr)
        if r1 * r2 >= L * L:
            raise ConfigError("arm.null_radii_mm are impossible for this arm length")
        arm = geometry_from_nulls(L, r1, r2)
    else:
        offset = _num("arm", "offset_deg", a.get("offset_deg", d.offset_deg))
        overhang = _num("arm", "overhang_mm", a.get("overhang_mm", d.overhang_mm))
        default_like = (L, offset, overhang) == (
            d.effective_length_mm,
            d.offset_deg,
            d.overhang_mm,
        )
        name = (
            d.name
            if default_like
            else (f"{L:.0f} mm, offset {offset}°, overhang {overhang} mm")
        )
        arm = ArmGeometry(L, offset, overhang, name)
    if "name" in a:
        arm = replace(arm, name=str(a["name"]))
    return arm


def config_from_dict(data: dict, source: str | None = None) -> Config:
    """Validate a parsed configuration document and build a Config.

    Raises
    ------
    ConfigError
        On an unknown section or key, a wrong type, or an impossible arm.
    """
    if not isinstance(data, dict):
        raise ConfigError("the configuration must be a JSON object")
    schema = data.get("schema", SCHEMA)
    if schema != SCHEMA:
        raise ConfigError(f"unsupported schema {schema!r}; expected {SCHEMA!r}")
    for sec, value in data.items():
        if sec not in _SECTIONS:
            raise ConfigError(f"unknown section {sec!r}; allowed: {sorted(_SECTIONS)}")
        keys = _SECTIONS[sec]
        if keys is None:
            continue
        if not isinstance(value, dict):
            raise ConfigError(f"section {sec!r} must be an object")
        unknown = set(value) - keys
        if unknown:
            raise ConfigError(
                f"unknown key(s) {sorted(unknown)} in {sec!r}; allowed: {sorted(keys)}"
            )
    cart = data.get("cartridge", {})
    if not isinstance(cart, dict):
        raise ConfigError("section 'cartridge' must be an object")

    cfg = Config(arm=_arm_from_dict(data.get("arm", {})), cartridge=cart, source=source)
    cap = data.get("capture", {})
    if "eq" in cap:
        if cap["eq"] not in ("flat", "riaa"):
            raise ConfigError(f"capture.eq must be 'flat' or 'riaa', got {cap['eq']!r}")
        cfg = replace(cfg, eq=cap["eq"])
    if "rpm" in cap:
        cfg = replace(cfg, rpm=_num("capture", "rpm", cap["rpm"]))
    if "swap_channels" in cap:
        if not isinstance(cap["swap_channels"], bool):
            raise ConfigError("capture.swap_channels must be true or false")
        cfg = replace(cfg, swap_channels=cap["swap_channels"])
    if "hta_sign" in cap:
        if cap["hta_sign"] not in (1, -1):
            raise ConfigError("capture.hta_sign must be 1 or -1")
        cfg = replace(cfg, hta_sign=float(cap["hta_sign"]))
    rec = data.get("record", {})
    if "theta_r_vertical_deg" in rec:
        cfg = replace(
            cfg,
            theta_r_vertical_deg=_num(
                "record", "theta_r_vertical_deg", rec["theta_r_vertical_deg"]
            ),
        )
    ana = data.get("analysis", {})
    if "min_band_seconds" in ana:
        cfg = replace(
            cfg,
            min_band_seconds=_num(
                "analysis", "min_band_seconds", ana["min_band_seconds"]
            ),
        )
    mnt = data.get("mount", {})
    if mnt:
        if "fixed_screw" in mnt and mnt["fixed_screw"] not in ("inner", "outer"):
            raise ConfigError("mount.fixed_screw must be 'inner' or 'outer'")
        d = CartridgeMount()
        cfg = replace(
            cfg,
            mount=CartridgeMount(
                _num(
                    "mount",
                    "screw_spacing_mm",
                    mnt.get("screw_spacing_mm", d.screw_spacing_mm),
                ),
                mnt.get("fixed_screw", d.fixed_screw),
                _num(
                    "mount",
                    "stylus_forward_mm",
                    mnt.get("stylus_forward_mm", d.stylus_forward_mm),
                ),
            ),
        )
    out = data.get("output", {})
    if "format" in out:
        cfg = replace(cfg, formats=parse_formats(out["format"]))
    if "out_dir" in out:
        cfg = replace(cfg, out_dir=str(out["out_dir"]))
    if "actions_only" in out:
        if not isinstance(out["actions_only"], bool):
            raise ConfigError("output.actions_only must be true or false")
        cfg = replace(cfg, actions_only=out["actions_only"])
    if "tag" in out:
        cfg = replace(cfg, tag=str(out["tag"]))
    return cfg


def load_config(path: str) -> Config:
    """Read and validate a configuration file.

    Parameters
    ----------
    path : str
        JSON file (``~`` is expanded).

    Returns
    -------
    Config

    Raises
    ------
    ConfigError
        If the file can't be read or is invalid; the message names the file.
    """
    full = os.path.expanduser(path)
    try:
        with open(full, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    try:
        return config_from_dict(data, source=full)
    except ConfigError as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def dump_config(cfg: Config) -> str:
    """Return the configuration as formatted JSON (for ``--write-config``)."""
    return json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False) + "\n"


def options_dict(cfg: Config) -> dict:
    """Return the analysis options of a Config as keyword arguments for Options."""
    return {
        "eq": cfg.eq,
        "rpm": cfg.rpm,
        "swap_channels": cfg.swap_channels,
        "hta_sign": cfg.hta_sign,
        "theta_r_vertical_deg": cfg.theta_r_vertical_deg,
        "min_band_seconds": cfg.min_band_seconds,
    }


__all__ = [
    "SCHEMA",
    "Config",
    "ConfigError",
    "config_from_dict",
    "dump_config",
    "load_config",
    "options_dict",
    "parse_formats",
]
