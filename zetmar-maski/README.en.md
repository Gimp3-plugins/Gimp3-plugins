# Zetmar Maski 1.1.0 — luminosity and color masks for GIMP 3

Create and re-edit masks for highlights, shadows, midtones and sampled colors, with a live preview.
The interface follows GIMP's language: Polish or English. Runs offline with GIMP's Python and GTK 3;
no NumPy, API keys or extra packages required.

[Polski](README.md) · [Download 1.1.0](https://github.com/Gimp3-plugins/Gimp3-plugins/releases/tag/zetmar-maski-v1.1.0) ·
[Changes](CHANGELOG.md)

![Zetmar Maski 1.1: red overlay of a deep-shadows mask, histogram and range sliders](docs/screenshot-en.png)

## Install on Windows

Download **zetmar-maski-1.1.0-windows.zip** from the release above and extract it. Before running the installer,
compare its hash with `SHA256SUMS.txt` from the release. `.\build.ps1` builds the same package from source.
Run GIMP 3 once to create its user profile, close it, then run PowerShell in the extracted directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Restart GIMP. Open an RGB image, select exactly one image layer, then choose
**Filters → Zetmar → Luminosity and color masks…**.

The installer finds the newest `3.N` profile under `%APPDATA%\GIMP`.
Use `-CheckOnly` to check without installing, or `-ProfileDirectory` to select a profile.
An existing installation is backed up under `zetmar-maski-backups`; the 3 newest backups are kept (`-KeepBackups N`).

For manual installation, copy `plug-ins/zetmar-maski` (five `.py` files) into your GIMP user plug-ins directory.
To uninstall, close GIMP and remove that plug-in folder.

## Use

- **Luminosity range:** pick a preset (Highlights, Shadows, Midtones and narrower ranges) or click
  **Pick range from image** and click the preview. A histogram shows the preview's luminosity and,
  in red, the mask strength. Moving a slider switches the preset list back to *Custom settings*.
- **Classic masks:** *Classic lights* (L^N), *Classic shadows* ((1 − L)^N) and *Classic midtones*
  ((4·L·(1 − L))^N), degree 1–5.
- **Color mask:** sample a color with **Pick from image**. *RGB distance* compares color and brightness;
  *Hue (HSV)* compares hue only and ignores greys, which suits sky, foliage and skin.
- **Refine:** mask contrast and Gaussian blur (0–100 px).
- **Source:** the active layer, or the *visible image* (merged view of all layers).
- Long computations show a progress window with **Cancel**; cancelling leaves the image unchanged.
- **Re-edit:** select a layer with a Zetmar mask (or its channel) and choose
  **Filters → Zetmar → Edit Zetmar mask…**. The panel opens with the stored settings and recomputes the
  mask in place as one undo step. The source layer is found by its tattoo, also after reopening the XCF.
- Save/load mask settings as JSON presets; 1.0 presets still load, unknown fields are rejected.

| Output | Behavior |
|---|---|
| New layer with mask | A copy of the layer with the generated mask. An existing copied mask is multiplied with the new mask. |
| Active layer mask | Adds a mask to the active layer; refuses to overwrite an existing mask. |
| Channel | An initially hidden channel at image size, accounting for layer offsets. A layer entirely off-canvas is refused. |
| Selection | Replaces the selection without leaving a temporary channel (cannot be re-edited). |

Order of operations: luminosity curve × color → invert → contrast → blur → selection limit.
Completely transparent pixels always get 0, also after blurring.

## Compatibility and limits

Tested on **Windows with GIMP 3.2.8**, using 8-bit, 16-bit and 32-bit float RGB images.
Targets GIMP 3.0+ APIs; GIMP 3.0, Linux and macOS have not been tested.

Pixels are read from GEGL as 16-bit R'G'B'A; luminosity is Rec. 709 luma on perceptual values.
Hue matching uses a 64-level-per-channel grid. HDR and negative values are clamped only for mask calculations.
Throughput in pure Python (loops run in C via `map()`): about 5 s per 24 MP for luminosity only and
about 15 s with a color mask, measured on synthetic data.
Set `ZETMAR_MASKI_LANG=pl` or `en` to force the interface language.

## Development

```powershell
.\test.ps1
.\build.ps1
```

`test.ps1` runs the unit tests, GIMP integration tests and an automated GTK panel test in an isolated
profile (`-SkipUi` skips the panel test; `-GimpBin` selects the GIMP installation).
See [VALIDATION.md](VALIDATION.md) and the PDB argument table in [README.md](README.md#wywołanie-ze-skryptu).

MIT license, copyright 2026 Marek Zettel. See [LICENSE](LICENSE).
