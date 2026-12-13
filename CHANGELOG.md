# Changelog

## 1.3.0 — 2026-12-13

### Added
- `str112 --info` prints the version, credits, references and licence. The credits thank Balle Clorin ("ersol") for his inspirational "Script for intermodulation distortion testing of vinyl playback, setting VTA, Zenith etc by test record", with a link to the Audio Science Review thread. The analysis reports still don't name him; only `--info` does.

## 1.2.1 — 2026-12-13

### Documentation
- The README and LICENSE now record that the original author, Balle Clorin ("ersol"), gave permission on 13 December 2026 to reuse his code with attribution, and that he intended the original to be MIT-licensed. ASR's free-use policy is kept as a secondary note.

## 1.2.0 — 2026-12-13

### Added
- `--actions-only` (and `output.actions_only` in a config file): the ASCII and Markdown reports show only the findings and the corrective procedure. JSON stays complete.

### Changed
- `--demo` reports now say plainly that the input is a **synthetic signal generated in software, not a recording**, and list the planted errors. This covers the ASCII/Markdown header, the stderr notice, the `synthetic` key in the JSON, and the capture name `SYNTHETIC_demo_side_b.wav`. The demo's 18.00° VTA is θR 16.5° plus the planted 1.50°, not a cartridge measurement.
- The README labels the demo excerpt as synthetic.

## 1.1.0 — 2026-12-13

### Added
- JSON configuration files (`--config FILE`, schema `str112-config/1`) holding the arm geometry (explicit, by alignment, or by null radii), free-form cartridge attributes, capture, record, analysis and output settings. Precedence: defaults, then config, then command-line options. Unknown keys are rejected; errors name the file and line.
- `--write-config FILE|-` writes the effective settings as a config file.
- `--no-swap-channels`, so a config's `swap_channels: true` can be overridden.
- Cartridge attributes and the config path appear in the ASCII/Markdown header and the JSON (`cartridge`, `config_file`).
- Library: `load_config`, `Config`, `ConfigError`; `analyse_captures(..., cartridge=, config_file=)`.
- docs/LLM.md and a README section on LLM-assisted calibration: AGENTS.md/CLAUDE.md snippet, Claude Code skill, tool definition, goal/task examples.
- Example configs in `examples/`; tests for config loading, validation and CLI precedence.

## 1.0.1 — 2026-12-12

### Changed
- CI tests on Python 3.10 and 3.13. GitHub's Ubuntu 26.04 runners have no Python 3.9 build.
- The minimum Python version is now 3.10 (`requires-python`, ruff `target-version`, README badge).
- The CI actions moved to Node 24 releases: `actions/checkout@v5` and `actions/setup-python@v6`.
- Code changes asked for by ruff under 3.10: `zip(..., strict=True)` and `itertools.pairwise`. Results are unchanged.

### Documentation
- The README and LICENSE now credit **Balle Clorin ("ersol")** as the original author of the VTA analyzer script this package is derived from, with a link to the [Audio Science Review thread](https://www.audiosciencereview.com/forum/index.php?threads/script-for-intermodulation-distortion-testing-of-vinyl-playback-setting-vta-zenith-etc-by-test-record.66496).
- A notice says the original code is used under ASR's stated free-use policy for code posted on the forum.

## 1.0.0 — 2026-12-12

First release. Reworked from VTA Analyzer REV-23 into a library and command-line tool.

### Added
- Zenith error from the lateral bands: measured horizontal angle minus the arm's geometric tracking error, fitted over radius, with an overhang check and a polarity check.
- Arm geometry model (`ArmGeometry`) with Baerwald, Löfgren B and Stevenson presets; the default is the Kuzma Stogi REF 313 set-up.
- REW-style IMD (d2L…d4H, RSS IMD %), split into FM-IM (angle) and AM-IM (tracing) by FM and AM demodulation.
- Mistracking detection across band levels, with wall/anti-skate hints.
- L−R horizontal-angle difference as a stylus/cantilever asymmetry check.
- Content-based band finder for whole-side captures.
- Inverse RIAA (magnitude and phase) via `--eq riaa`.
- Findings with status and confidence, and an ordered corrective procedure.
- ASCII, Markdown and JSON reports; file names that match the calibration-run layout.
- Synthetic capture generator, `--self-test`, `--demo` and a pytest suite.

### Kept from REV-23
- Patent signal chain (FM discriminator, square-wave reference, chopper and LPF), tone-frequency detection, coherent lock-in, the angle formula and the White & Gust band table.

### Removed
- All plotting and matplotlib. Output is text only.
- Calibration mode (PEAK_VEL back-calculation) and Spyder USER SETTINGS; everything is a command-line option or a function argument.
