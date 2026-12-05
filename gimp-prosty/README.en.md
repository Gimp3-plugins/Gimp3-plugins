# GIMP Prosty (Simple GIMP)

**English** · [Polski](README.md)

A simplified, reversible interface layout and an everyday-tasks panel for **GIMP 3** on Windows. For people who just
want to fix a photo – shrink, crop, rotate, brighten and save it – without hunting through menus. Tested with
GIMP 3.2.8.

![GIMP Prosty – the panel next to the simplified GIMP window](docs/screenshot.png)

## Download and install

1. Install GIMP 3 (per-user or for all users – both are detected).
2. Start GIMP once and close it (so the backup contains your current layout).
3. Download **gimp-prosty-1.1.0-windows.zip** from the [release](https://github.com/Gimp3-plugins/Gimp3-plugins/releases/tag/gimp-prosty-v1.1.0), extract it and run **Zainstaluj prosty interfejs.cmd** ("install the
   simple interface").
4. Start GIMP – the panel opens by itself.

The installer only runs while GIMP is closed and only changes the current user's profile (`%APPDATA%\GIMP\3.x`), never
the program files. Point to an unusual GIMP location with `GIMP_PROSTY_BIN` (its `bin` folder) and to another profile
with `GIMP3_DIRECTORY`.

## What changes in GIMP

- Seventeen basic tools: move; rectangle, ellipse, free and fuzzy select; crop; unified transform; bucket fill;
  gradient; paintbrush; pencil; eraser; clone; heal; text; color picker; zoom. All others stay in the **Tools** menu,
  all dialogs in **Windows**.
- Change the set in the panel with **Choose toolbox tools…**. Your layout changes are kept across mode switches and
  reinstalls.
- Larger icons and text. Tool options and undo history on the left, layers on the right. Tab hides/shows the docks.

## The panel ("Tools → GIMP Prosty…")

A separate, non-modal window (GIMP's public API does not let a plug-in replace the main window). It opens by itself
every time GIMP starts, however GIMP is launched, once the main window is up. Turn this off with "Open this panel when
GIMP starts" in the Interface section; then open it from **Tools → GIMP Prosty…** (the last item). Choosing the menu
item again brings the open panel to the front instead of opening a second one.

- **Images** – open files; phone photos are turned upright. The list updates itself, the selected image is shown in
  bold, `*` marks unsaved changes.
- **Image** – scale keeping proportions, rotate by 90°, flip both ways, straighten by any angle (trimming empty corners).
- **Crop** – 1:1, 4:5, 3:2, 16:9 in one click, "Portrait" swaps sides; crop to selection.
- **Colors** – auto contrast, brightness-contrast, black and white, sharpen, saturation and temperature, blur.
- **Extras** – transparent background from a selection; text or logo watermark.
- **Save** – XCF; PNG/JPG/WebP export; **Export for…** (Instagram, story, Facebook, e-mail, web). Location and camera
  data can be removed.
- **Many photos at once** – resize, convert, rename by pattern (`{name}`, `{n}`), watermark, remove location data.
  Originals are never changed and files never overwritten.
- **Interface** – switch simple/full layout, choose tools, restore GIMP's default layout. Applied after GIMP closes
  (now with a restart, or later); a planned change can be cancelled.

Every image change can be undone with Ctrl+Z in the GIMP window. Problems (for example no selected layer) are explained
in the panel's bottom line.

## Languages

The panel follows GIMP's language; the list at the top changes the panel's language without a restart (86 variants from
the installed GIMP's `gimp30.mo` catalogs). Most labels are GIMP's official translations. A few texts GIMP does not have
are in Polish and English; other languages show them in English. Right-to-left languages switch the layout direction.

## Back to the previous layout

Close GIMP and run **Przywróć poprzedni interfejs.cmd**, or use the switch in the panel.

- State and backups live in the GIMP profile (`%APPDATA%\GIMP\3.x\gimp-prosty-data`), one set per GIMP version, so the
  downloaded folder may be moved or deleted.
- `sessionrc` and `toolrc` come back from the backup; only the `gimprc` entries the installer changed are reverted.
- If the backup is lost, use **Restore the default GIMP layout…** in the panel or `python profile.py repair`.

`python profile.py status` shows the mode, a planned switch, the visible tools and the detected paths.

## For developers

| File | Purpose |
|---|---|
| `gimp-prosty/gimp-prosty.py` | plug-in entry point |
| `gimp-prosty/gp_panel.py`, `gp_dialogs.py` | panel and dialogs (GTK 3) |
| `gimp-prosty/gp_ops.py`, `gp_features.py` | image operations, export, batch |
| `gimp-prosty/gp_text.py`, `gp_win.py` | texts and translations; Windows specifics |
| `gimp-prosty/gp_layout.py` (`profile.py`) | install, restore, repair, planned switching |
| `tests/test_layout.py` | installer unit tests (no GIMP needed) |
| `smoke_test.py` + `run_batch.py` | integration tests inside GIMP with a separate `test-profile` |
| `build_zip.py` | builds the ZIP package |

```
python -m unittest discover -s tests
python run_batch.py smoke_test.py      # result: test-results.json
python build_zip.py
```

Version 1.1.0 passed 33 unit tests and 28 integration tests in GIMP 3.2.8 on Windows. Linux, macOS and GIMP 3.0 have
not been tested.

License: [GNU GPL v3 or later](https://www.gnu.org/licenses/gpl-3.0.html). GIMP's translations are read from the local
installation and are not bundled.
