# Changelog

## 1.6.0 — 2026-12-14

### Added
- **Zenith corrections as screw moves.** Every zenith finding and the corrective procedure now give the angle and the distance to move each headshell screw along its slot (forward = away from the arm pivot). This shows in ASCII, Markdown, `--actions-only` and JSON (`diagnosis.zenith_screws`).
  - **Overhang-neutral moves:** rotate about the point `a·tan β` from the screws' midpoint. For +1.34° on the Kuzma 313, the inner screw goes 0.08 mm back and the outer screw 0.23 mm forward (0.006 and 0.017 mm per 0.1°).
  - **One screw fixed** (the `--sweep` model): for +1.34°, the outer screw goes 0.31 mm forward and overhang grows 0.08 mm.
  - **Equal moves** (±0.15 mm for +1.34°, overhang −0.07 mm) are in the JSON and the zenith section.
- `CartridgeMount` moved to `str112.geometry`, with `screw_moves()` and `screw_text()`. It is still importable from `str112.sweep`. `analyse_captures(..., mount=)` and `diagnose(..., mount=)` take it; the CLI passes the config `mount`.
- Sweep recommendations add the overhang-neutral moves (`recommendation.screws`).
- `examples/20261214T222944Z-KUZMA-*`: a real whole Side B (Kuzma 313 / MC Anna, RIAA capture), zenith +1.34° ± 0.15°.
- `tests/test_screws.py`; README "Screw moves for a zenith correction"; METHOD §12; OUTPUT.

## 1.5.0 — 2026-12-13

### Added
- **Zenith sweep** (`--sweep`, `str112.sweep`): captures at known toe steps, made by pivoting the cartridge on one mounting screw and moving the other by a measured distance (inputs `base:f1.wav in0.1:f2.wav base2:f3.wav out0.1:f4.wav base3:f5.wav`).
  - Mount geometry: each step becomes a rotation, an offset change and an overhang change. The overhang change is applied to the arm for that step.
  - FM fit of zenith against the applied angle gives the zenith at the mark, a scale and sign check (slope, expected −1) and the best toe in mm at the moving screw.
  - IMD fit: one parabola in IMD² per lateral band. Each band's minimum minus the arm's error at that radius gives a zenith estimate that is independent of the FM angle. The plain IMD minimum is shown for comparison.
  - The base captures measure repeatability and remove drift. Findings cover the sign, the scale, a step that is too small for the repeatability, an optimum outside the swept range, and FM–IMD agreement.
  - Reports in ASCII, Markdown and JSON (schema `str112-sweep/1`). They lead with the toe to set and end with the suggested positioning sequence.
- `--sweep-plan` (with `--sweep-step`) prints the suggested positioning sequence. `--screw-spacing`, `--fixed-screw` and `--stylus-forward` options, plus a `mount` section in config files.
- `--sweep-demo`: a **synthetic** 5-step sweep. Example reports are in `examples/20261213T-SWEEP-*`.
- Docs: README "Zenith sweep", METHOD §12 (geometry, fits, why IMD alone misleads), CAPTURE, OUTPUT (sweep schema), API and LLM (a sweep task).
- `tests/test_sweep.py`: mount geometry, step parsing, recovery of the toe with inner and outer pivots, drift, mislabelled steps, the CLI and the config.

## 1.4.0 — 2026-12-13

### Added
- `folio/`: the CBS STR-112 information folio (rev1 JSON, schema version 1.1.0), its JSON Schema and a validator that cross-checks the folio against `str112`'s band table.
- `tests/test_folio.py`: runs the validator and checks that every band in the table maps to one used Side B track. `jsonschema` added to the `dev` extra.
- README "Which tracks to play": an illustrated Side B track map (B1–B17), the tracks for each job (zenith B2–B5 + B10–B13, quick zenith B2 + B10, VTA B7–B9 + B15–B17, whole side B1–B17), labelling examples, and the known differences between the folio and `str112`.
- README library and LLM sections, `docs/LLM.md` and `docs/CAPTURE.md` now cite track numbers and point to the folio.

### Fixed
- Group names: the lateral bands are record groups 2B and 4B and the vertical bands 3B and 5B (printed "3B"), not "Group 1B/2B" (folio M1). Band values unchanged.
- Citation: White and Gust (1979) now cites the two JAES papers instead of "Gust, D. A." (folio M4).

### Known, not changed
- B6 and B14 (+18 dB lateral) are still not in the band table (folio M2).
- Whole-side captures that start after a group's +6 dB band shift that group's labels (folio M3). Documented in the README and `docs/CAPTURE.md`.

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
