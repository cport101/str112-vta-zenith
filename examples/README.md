# Example reports

| Files | Input | What it shows |
|---|---|---|
| `config_kuzma313_anna.json` | `--config` | Rig configuration for the Kuzma 313 / MC Anna set-up: explicit arm geometry, free-form cartridge attributes, capture and output settings. |
| `config_alignment_example.json` | `--config` | Arm given by length plus a named alignment (Löfgren B), with a RIAA capture. |
| `20261212T-DEMO-str112-demo-side-b.{txt,md,json}` | `str112 --demo` (**synthetic, not a recording**) | A Side B generated in software (all 14 bands) with zenith +0.80° and VTA error +1.50° injected on the Kuzma 313 Baerwald geometry. Both are read back exactly, with the full corrective procedure. |
| `20261213T-SWEEP-str112-demo-sweep.{txt,md,json}` | `str112 --sweep-demo --demo-zenith 0.6` (**synthetic, not a recording**) | A 5-step zenith sweep (base, in0.1, base2, out0.1, base3) on B2 and B10, inner screw fixed, with zenith +0.60° planted at the mark. The recommended toe (+0.14 mm) is recovered, FM and IMD agree, and the uncorrected IMD minimum (+0.43°) shows why IMD alone would mislead. |
| `20261214T222944Z-KUZMA-str112-side-b.{txt,md,json}` | `str112_side_b_complete_kuzma.wav` (whole Side B, Kuzma 313 / MC Anna, through the Koru RIAA stage, `--eq riaa`) | A real capture with all 14 bands. Zenith +1.34° ± 0.15° toe-in, with screw moves: inner screw 0.08 mm back and outer 0.23 mm forward (overhang-neutral). VTA reads far beyond the tower range and is kept as a baseline. Mistracking onset at +15 dB on both lateral groups. |
| `20261212T-JICO-str112-jico-vert400+6.{txt,md,json}` | `STR-112_JICO.wav` (vertical +6 dB band, 96 kHz/24-bit) | A real capture of one vertical band. The VTA agrees with VTA Analyzer REV-23 (24.15°/23.62° vs 24.22°/23.69°). The error is too large for a tower, so the report treats it as a baseline. There are no lateral bands, so zenith is not estimated. |

To regenerate them:

```bash
str112 --demo --run-id 20261212T-DEMO --tag demo-side-b --format ascii,md,json --out-dir examples --quiet
str112 --sweep-demo --demo-zenith 0.6 --run-id 20261213T-SWEEP --tag demo-sweep --format ascii,md,json --out-dir examples --quiet
str112 str112_side_b_complete_kuzma.wav --config examples/config_kuzma313_anna.json --eq riaa --run-id 20261214T222944Z-KUZMA --tag side-b --format ascii,md,json --out-dir examples --quiet
str112 STR-112_JICO.wav --run-id 20261212T-JICO --tag jico-vert400+6 --format ascii,md,json --out-dir examples --quiet
```

The `created_utc` field will differ.
