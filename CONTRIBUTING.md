# Contributing to EditBro

Contributions—new style packs, caption presets, workflow improvements, bug fixes, and cross-platform scripts—are very welcome!

## Adding a New Style Pack

1. Create `styles/<style-id>/style.json` and `styles/<style-id>/STYLE.md` matching [contracts/style-profile.schema.json](contracts/style-profile.schema.json).
2. Add it to [styles/README.md](styles/README.md).
3. Run the automated verification suite to confirm schema & style integrity:
   ```bash
   python tests/test_editbro.py -v
   ```

## Guidelines

- **Zero copyrighted media:** Never commit third-party videos, proprietary LUTs, commercial fonts, or unlicensed audio.
- **Cross-platform only:** Scripts must run cleanly on Windows, macOS, and Linux (`pathlib.Path`, Python 3.10+, zero `.sh`-only lock-in).
- **Free-first core:** Keep defaults working without mandatory paid API keys.
- **Privacy & ethics:** Respect [SECURITY.md](SECURITY.md) and [DISCLAIMER.md](DISCLAIMER.md).

Questions or style requests? Reach out to **Arpit Ak** on Instagram (`https://instagram.com/i_am__arpittt`) or open a GitHub issue.
