# GIMP Prosty (Simple GIMP)

**English** · [Polski](README.md)

A simplified, reversible interface layout and an everyday-tasks panel for **GIMP 3** on Windows. For people who just
want to fix a photo – shrink, crop, rotate, brighten and save it – without hunting through menus. Tested with
GIMP 3.2.8.

![GIMP Prosty – the panel next to the simplified GIMP window](docs/screenshot.png)

## Download and install

1. Install GIMP 3 (per-user or for all users – both are detected).
2. Start GIMP once and close it (so the backup contains your current layout).
3. Download **gimp-prosty-1.0.1-windows.zip** from the [release](../../../releases/tag/gimp-prosty-v1.0.1), extract it
   to a permanent folder and run **Zainstaluj prosty interfejs.cmd** ("install the simple interface").
4. Start GIMP – the panel opens by itself.

The installer only runs while GIMP is closed and only changes the current user's profile (`%APPDATA%\GIMP\3.x`), never
the program files. Point to an unusual GIMP location with `GIMP_PROSTY_BIN` (its `bin` folder) and to another profile
with `GIMP3_DIRECTORY`.

## What changes in GIMP

- Eight visible tools: move, rectangle select, crop, paintbrush, eraser, text, zoom and color picker. All others stay
  in the **Tools** menu, all dialogs in **Windows**.
- Larger icons and text. Tool options and undo history on the left, layers on the right. Tab hides/shows the docks.

## The panel ("Tools → GIMP Prosty…")

A separate, non-modal window (GIMP's public API does not let a plug-in replace the main window). It opens by itself
every time GIMP starts, however GIMP is launched, once the main window is up. Turn this off with "Open this panel when
GIMP starts" in the Interface section; then open it from **Tools → GIMP Prosty…** (the last item). Choosing the menu
item again brings the open panel to the front instead of opening a second one.

- **Images** – open files; the image list updates itself. `*` marks unsaved changes.
- **Image** – scale keeping proportions by longer side, width, height or percent, quick sizes 1920/1280/1080 px and
  50 %, with a result preview; rotate by 90°, flip.
- **Crop · Aspect ratio** – one click for 1:1, 4:5, 3:2, 16:9 (centred); "Portrait" switches to 5:4, 2:3, 9:16.
- **Colors** – automatic contrast, brightness-contrast, black and white, sharpen (on the selected layer).
- **Save** – XCF and PNG/JPG/WebP export with a quality slider. Folder and name default to the source file; export
  works on a copy, so the project is never flattened.
- **Many photos at once** – "Process a folder…": shrinks the longer side (never enlarges) and exports every image in a
  folder. Originals are not changed, existing files are never overwritten, and it can be stopped.
- **Interface** – switch between the simple and the full GIMP layout. GIMP can only change its layout while it is closed, so the panel asks: **"Close and restart GIMP"** (GIMP closes – asking about unsaved images – and starts again right away with the new layout) or **"When I close GIMP"** (applied the next time you close GIMP). A planned change can be cancelled; cancelling asks for confirmation.

Every image change can be undone with Ctrl+Z in the GIMP window. Problems (for example no selected layer) are explained
in the panel's bottom line.

## Languages

The panel follows GIMP's language; the list at the top changes the panel's language without a restart (86 variants from
the installed GIMP's `gimp30.mo` catalogs). Most labels are GIMP's official translations. A few texts GIMP does not have
are in Polish and English; other languages show them in English. Right-to-left languages switch the layout direction.

## Back to the previous layout

Close GIMP and run **Przywróć poprzedni interfejs.cmd** ("restore the previous interface"), or use the switch in the
panel.

- `sessionrc` and `toolrc` come back from the copy in `backups`; files that did not exist before installing are removed.
- In `gimprc` only the entries the installer changed are reverted; other preferences set in the meantime stay.
- If the backup is missing, nothing is changed and the reason is shown. Images are never changed.

`python profile.py status` shows the current mode, a planned switch and the detected paths.

## For developers

| File | Purpose |
|---|---|
| `gimp-prosty/gimp-prosty.py` | the plug-in (GTK 3, libgimp 3): panel + procedure started with GIMP |
| `profile.py` | install, restore, planned switching, GIMP detection |
| `launch.py`, `*.vbs`, `*.cmd` | user launchers |
| `tests/test_profile.py` | installer unit tests (no GIMP needed) |
| `smoke_test.py` + `run_batch.py` | integration tests inside GIMP with a separate `test-profile` |
| `build_zip.py` | builds the ZIP package from the current sources |

```
python -m unittest discover -s tests
python run_batch.py smoke_test.py      # result: test-results.json
python build_zip.py
```

Version 1.0.1 passed 24 unit tests and 18 integration tests in GIMP 3.2.8 on Windows, plus a manual check of GIMP
starting with the panel. Linux, macOS and GIMP 3.0 have not been tested.

License: **GNU GPL v3 or later** ([LICENSE](../LICENSE)). GIMP's translations are read from the local installation and
are not bundled.
