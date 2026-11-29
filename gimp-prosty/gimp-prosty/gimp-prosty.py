#!/usr/bin/env python3
"""GIMP Prosty: a small, native task panel for GIMP 3.2. GPL-3.0-or-later."""
import sys
import gettext
import hashlib
import importlib.util
import json
import locale
import os
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gimp, GimpUi, Gtk, GLib, Gio, GObject

PROCEDURE = 'python-fu-gimp-prosty'
EXTENSION = 'extension-gimp-prosty'  # started by GIMP at every launch
TITLE = 'GIMP Prosty'
LOCALES = Path(Gimp.locale_directory())
PREFS = Path(Gimp.directory()) / 'gimp-prosty-language.json'
LEGACY_PREFS = Path(GLib.get_user_config_dir()) / 'gimp-prosty-language.json'
CONFIG = Path(Gimp.directory()) / 'gimp-prosty-project.json'  # written by profile.py install
RTL_LANGUAGES = ('ar', 'he', 'fa', 'ur', 'ckb', 'yi')
POLL_SECONDS = 1
MAX_SIDE = 30000
TRANSLATOR = gettext.NullTranslations()
LANGUAGE = 'en'
NATIVE_NAMES = dict(item.split('=', 1) for item in (
    'en=English|am=አማርኛ|ar=العربية|ast=Asturianu|az=Azərbaycanca|be=Беларуская|bg=Български|bn=বাংলা|br=Brezhoneg|bs=Bosanski|ca=Català|ca@valencia=Valencià|ckb=کوردی|cs=Čeština|csb=Kaszëbsczi|da=Dansk|de=Deutsch|dz=རྫོང་ཁ|el=Ελληνικά|en_CA=English (Canada)|en_GB=English (UK)|eo=Esperanto|es=Español|et=Eesti|eu=Euskara|fa=فارسی|fi=Suomi|fr=Français|ga=Gaeilge|gd=Gàidhlig|gl=Galego|gu=ગુજરાતી|he=עברית|hi=हिन्दी|hr=Hrvatski|hu=Magyar|id=Bahasa Indonesia|is=Íslenska|it=Italiano|ja=日本語|ka=ქართული|kab=Taqbaylit|kk=Қазақша|km=ខ្មែរ|kn=ಕನ್ನಡ|ko=한국어|kw=Kernewek|ky=Кыргызча|lt=Lietuvių|lv=Latviešu|mk=Македонски|ml=മലയാളം|mr=मराठी|ms=Bahasa Melayu|my=မြန်မာ|nb=Norsk bokmål|nds=Plattdüütsch|ne=नेपाली|nl=Nederlands|nn=Norsk nynorsk|oc=Occitan|pa=ਪੰਜਾਬੀ|pl=Polski|pt=Português|pt_BR=Português (Brasil)|ro=Română|ru=Русский|rw=Kinyarwanda|si=සිංහල|sk=Slovenčina|sl=Slovenščina|sr=Српски|sr@latin=Srpski (latinica)|sv=Svenska|ta=தமிழ்|te=తెలుగు|th=ไทย|tr=Türkçe|tt=Татарча|uk=Українська|vi=Tiếng Việt|xh=isiXhosa|yi=ייִדיש|zh_CN=简体中文|zh_HK=繁體中文（香港）|zh_TW=繁體中文（台灣）'
).split('|'))
# Texts that have no suitable message in GIMP's own catalogs. Other languages fall back to English.
MESSAGES = {
    'panel_language': {'en': 'Panel language', 'pl': 'Język panelu'},
    'no_image': {'en': 'No image is open. Open an image or choose one from the list.',
                 'pl': 'Brak otwartego obrazu. Otwórz obraz albo wybierz go z listy.'},
    'image_closed': {'en': 'The selected image was closed in GIMP. The list has been refreshed.',
                     'pl': 'Wybrany obraz został zamknięty w GIMP-ie. Lista została odświeżona.'},
    'one_layer': {'en': 'Select exactly one layer (not a layer group) in the Layers panel.',
                  'pl': 'Zaznacz dokładnie jedną warstwę (nie grupę) w panelu Warstwy.'},
    'failed': {'en': 'The operation failed: {}', 'pl': 'Operacja się nie powiodła: {}'},
    'open_failed': {'en': 'Could not open the file: {}', 'pl': 'Nie udało się otworzyć pliku: {}'},
    'opened': {'en': 'Opened: {}', 'pl': 'Otwarto: {}'},
    'saved': {'en': 'Saved: {}', 'pl': 'Zapisano: {}'},
    'exported': {'en': 'Exported: {}', 'pl': 'Wyeksportowano: {}'},
    'done_undo': {'en': 'Done. Undo: Ctrl+Z in the GIMP window.',
                  'pl': 'Gotowe. Cofnięcie: Ctrl+Z w oknie GIMP-a.'},
    'unsupported': {'en': 'Unsupported file type. Choose: {}.', 'pl': 'Nieobsługiwany typ pliku. Wybierz: {}.'},
    'too_big': {'en': 'The result would be too large (max. {} px per side).',
                'pl': 'Wynik byłby za duży (maks. {} px na bok).'},
    'select_image': {'en': 'Open an image to start.', 'pl': 'Otwórz obraz, aby zacząć.'},
    'overwrite': {'en': 'The file “{}” already exists. Replace it?', 'pl': 'Plik „{}” już istnieje. Zastąpić go?'},
    'long_side': {'en': 'Longer side (px)', 'pl': 'Dłuższy bok (px)'},
    'percent': {'en': 'Percent (%)', 'pl': 'Procent (%)'},
    'presets': {'en': 'Quick sizes', 'pl': 'Szybkie rozmiary'},
    'result': {'en': 'Result: {} × {} px', 'pl': 'Wynik: {} × {} px'},
    'swap_ratio': {'en': 'Portrait (swap sides)', 'pl': 'Pionowo (zamień boki)'},
    'already_ratio': {'en': 'The image already has these proportions.', 'pl': 'Obraz ma już te proporcje.'},
    'black_white': {'en': 'Black and white', 'pl': 'Czarno-białe'},
    'sharpen': {'en': 'Sharpen', 'pl': 'Wyostrz'},
    'already_gray': {'en': 'This layer is already black and white.', 'pl': 'Ta warstwa jest już czarno-biała.'},
    'needs_rgb': {'en': 'This needs an RGB or grayscale image (Image → Mode → RGB).',
                  'pl': 'To wymaga obrazu RGB lub w skali szarości (Obraz → Tryb → RGB).'},
    'quality_hint': {'en': 'Lower quality = smaller file.', 'pl': 'Niższa jakość = mniejszy plik.'},
    'autostart': {'en': 'Open this panel when GIMP starts', 'pl': 'Otwieraj ten panel przy starcie GIMP-a'},
    'autostart_on': {'en': 'The panel will open together with GIMP.', 'pl': 'Panel będzie się otwierał razem z GIMP-em.'},
    'autostart_off': {'en': 'The panel will not open by itself. Open it from Tools → GIMP Prosty….',
                      'pl': 'Panel nie będzie się otwierał sam. Otworzysz go z menu Narzędzia → GIMP Prosty….'},
    'batch_heading': {'en': 'Many photos at once', 'pl': 'Wiele zdjęć naraz'},
    'batch_button': {'en': 'Process a folder…', 'pl': 'Przetwórz folder…'},
    'batch_title': {'en': 'Process a folder', 'pl': 'Przetwarzanie folderu'},
    'batch_source': {'en': 'Folder with photos', 'pl': 'Folder ze zdjęciami'},
    'batch_target': {'en': 'Output folder (empty = subfolder “{}”)', 'pl': 'Folder docelowy (puste = podfolder „{}”)'},
    'batch_long_side': {'en': 'Shrink the longer side to (px, 0 = keep size)',
                        'pl': 'Zmniejsz dłuższy bok do (px, 0 = bez zmiany)'},
    'batch_note': {'en': 'Originals are not changed and existing files are never overwritten.',
                   'pl': 'Oryginały nie są zmieniane, a istniejące pliki nie są nadpisywane.'},
    'batch_choose_folder': {'en': 'Choose the folder with photos.', 'pl': 'Wybierz folder ze zdjęciami.'},
    'batch_empty': {'en': 'There are no supported images in this folder.',
                    'pl': 'W tym folderze nie ma obsługiwanych obrazów.'},
    'batch_done': {'en': 'Done: {} files, errors: {}. Results: {}', 'pl': 'Gotowe: {} plików, błędy: {}. Wyniki: {}'},
    'start': {'en': 'Start', 'pl': 'Start'},
    'mode_simple': {'en': 'Now: simple GIMP layout.', 'pl': 'Teraz: prosty układ GIMP-a.'},
    'mode_full': {'en': 'Now: full GIMP layout.', 'pl': 'Teraz: pełny układ GIMP-a.'},
    'switch_to_full': {'en': 'Switch to the full layout…', 'pl': 'Przełącz na pełny układ…'},
    'switch_to_simple': {'en': 'Switch to the simple layout…', 'pl': 'Przełącz na prosty układ…'},
    'pending_full': {'en': 'The full layout will be restored after you close GIMP.',
                     'pl': 'Pełny układ zostanie przywrócony po zamknięciu GIMP-a.'},
    'pending_simple': {'en': 'The simple layout will be turned on after you close GIMP.',
                       'pl': 'Prosty układ zostanie włączony po zamknięciu GIMP-a.'},
    'cancel_pending': {'en': 'Cancel the planned change', 'pl': 'Anuluj zaplanowaną zmianę'},
    'pending_cancelled': {'en': 'The planned change was cancelled.', 'pl': 'Anulowano zaplanowaną zmianę.'},
    'confirm_switch': {'en': 'GIMP can only change its layout while it is closed.\n\n'
                             'Close GIMP now and start it again with the new layout? '
                             'If you have unsaved images, GIMP will ask about them first.',
                       'pl': 'GIMP zmienia układ tylko wtedy, gdy jest zamknięty.\n\n'
                             'Zamknąć GIMP-a teraz i uruchomić go ponownie z nowym układem? '
                             'Jeśli masz niezapisane obrazy, GIMP najpierw o nie zapyta.'},
    'switch_now': {'en': 'Close and restart GIMP', 'pl': 'Zamknij i uruchom ponownie'},
    'switch_later': {'en': 'When I close GIMP', 'pl': 'Po zamknięciu GIMP-a'},
    'confirm_cancel': {'en': 'Cancel the planned layout change?', 'pl': 'Anulować zaplanowaną zmianę układu?'},
    'mode_unavailable': {'en': 'Layout switching is available after installing with “Zainstaluj prosty interfejs.cmd”.',
                         'pl': 'Przełączanie układu działa po instalacji przez „Zainstaluj prosty interfejs.cmd”.'},
    'help': {'en': 'Crop tool: Shift+C, confirm with Enter\nText: T\nUndo: Ctrl+Z, redo: Ctrl+Y\n'
                   'Show/hide side panels: Tab\nAll tools: GIMP menu Tools',
             'pl': 'Narzędzie kadrowania: Shift+C, zatwierdź Enterem\nTekst: T\nCofnij: Ctrl+Z, ponów: Ctrl+Y\n'
                   'Pokaż/ukryj panele boczne: Tab\nWszystkie narzędzia: menu Narzędzia w GIMP-ie'},
}


class UserMessage(Exception):
    """An expected problem; its text is shown in the panel status line as it is."""


# --- pure helpers (tested in smoke_test.py) ----------------------------------------------------

EXPORT_FORMATS = {  # key: (label, PDB procedure, accepted suffixes)
    'png': ('PNG', 'file-png-export', ('png',)),
    'jpg': ('JPG', 'file-jpeg-export', ('jpg', 'jpeg')),
    'webp': ('WebP', 'file-webp-export', ('webp',)),
}
OUT_SUBDIR = 'GIMP Prosty'
RATIOS = ((1, 1), (4, 5), (3, 2), (16, 9))
SCALE_PRESETS = (('long', 1920), ('long', 1280), ('long', 1080), ('percent', 50))
IMAGE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.heic', '.heif', '.avif',
                  '.xcf', '.psd', '.ico', '.svg')
INVALID_NAME_CHARS = '<>:"/\\|?*[]'


def scaled_size(mode, value, width, height):
    """New (width, height) keeping proportions; mode is long, width, height or percent."""
    if mode == 'width':
        return max(1, int(value)), max(1, round(height * value / width))
    if mode == 'height':
        return max(1, round(width * value / height)), max(1, int(value))
    factor = value / max(width, height) if mode == 'long' else value / 100
    return max(1, round(width * factor)), max(1, round(height * factor))


def aspect_crop(width, height, a, b):
    """Largest centred (width, height, x, y) crop with proportions a:b."""
    if width * b > height * a:
        new_width, new_height = max(1, round(height * a / b)), height
    else:
        new_width, new_height = width, max(1, round(width * b / a))
    return new_width, new_height, (width - new_width) // 2, (height - new_height) // 2


def format_for(filename):
    suffix = Path(filename).suffix.lower().lstrip('.')
    return next((key for key, (_label, _proc, suffixes) in EXPORT_FORMATS.items() if suffix in suffixes), None)


def with_extension(name, extension):
    known = {s for (_label, _proc, suffixes) in EXPORT_FORMATS.values() for s in suffixes} | {'xcf'}
    stem, dot, suffix = name.rpartition('.')
    base = stem if dot and suffix.lower() in known else name
    return f'{base}.{extension}'


def unique_path(path):
    """`path`, or `name (2).ext` etc. when it exists, so nothing is ever overwritten."""
    path = Path(path)
    counter = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f'{path.stem} ({counter}){path.suffix}')
        counter += 1
    return candidate


def source_file(image):
    """The file the image came from or was last written to (None for a new image)."""
    for getter in ('get_exported_file', 'get_xcf_file', 'get_imported_file', 'get_file'):
        gfile = getattr(image, getter)()
        if gfile is not None and gfile.get_path():
            return Path(gfile.get_path())
    return None


def default_stem(image):
    source = source_file(image)
    name = source.stem if source else Path(image.get_name()).stem
    name = ''.join('_' if c in INVALID_NAME_CHARS else c for c in name).strip(' ._')
    return name or 'image'


def export_image(image, path, fmt, quality=90, duplicate=True):
    """Export through GIMP's own exporter. A duplicate is used so the project is never flattened."""
    target = image.duplicate() if duplicate else image
    try:
        proc = Gimp.get_pdb().lookup_procedure(EXPORT_FORMATS[fmt][1])
        config = proc.create_config()
        config.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
        config.set_property('image', target)
        config.set_property('file', Gio.File.new_for_path(str(path)))
        if fmt == 'jpg':
            config.set_property('quality', quality / 100)
        elif fmt == 'webp':
            config.set_property('quality', float(quality))
        result = proc.run(config)
        if result.index(0) != Gimp.PDBStatusType.SUCCESS:
            raise UserMessage(t('failed', _('Export Image') + ' ' + str(path)))
    finally:
        if duplicate:
            target.delete()


def languages():
    try:
        found = sorted(p.name for p in LOCALES.iterdir() if (p / 'LC_MESSAGES' / 'gimp30.mo').is_file())
    except OSError:
        found = []
    return ['en'] + found


def set_language(code='auto'):
    global TRANSLATOR, LANGUAGE
    names = list(GLib.get_language_names()) if code == 'auto' else [code]
    normalized = []
    for name in names:
        if name.startswith('LANGID-'):
            try:
                name = locale.windows_locale.get(int(name[7:]), 'en')
            except ValueError:
                name = 'en'
        normalized.append(name)
    TRANSLATOR = gettext.translation('gimp30', str(LOCALES), languages=normalized, fallback=True)
    first = normalized[0].split('.')[0].split('@')[0] if normalized else 'en'
    LANGUAGE = first.split('_')[0] if first not in ('C', 'POSIX') else 'en'
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if LANGUAGE in RTL_LANGUAGES else Gtk.TextDirection.LTR)


def _(message, context=None):
    # Reuse the exact translations shipped with this GIMP installation.
    result = TRANSLATOR.pgettext(context, message) if context else TRANSLATOR.gettext(message)
    return result.replace('_', '').rstrip('.…').strip()


def t(key, *args):
    texts = MESSAGES[key]
    return texts.get(LANGUAGE, texts['en']).format(*args)


def read_prefs(path=None):
    try:
        data = json.loads((path or PREFS).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_prefs(**changes):
    """Update some preferences and keep the others."""
    data = read_prefs()
    data.update(changes)
    try:
        PREFS.write_text(json.dumps(data), encoding='utf-8')
    except OSError:
        pass


def load_language_preference():
    for path in (PREFS, LEGACY_PREFS):  # LEGACY_PREFS: location used by the first version
        code = read_prefs(path).get('language')
        if isinstance(code, str):
            return code if code == 'auto' or code in languages() else 'auto'
    return 'auto'


def autostart_enabled():
    return read_prefs().get('autostart', True) is not False


def load_profile_module():
    """profile.py from the project this panel was installed from, or None (mode switching off)."""
    try:
        project = Path(json.loads(CONFIG.read_text(encoding='utf-8'))['project'])
        path = project / 'profile.py'
        if not path.is_file():
            return None
        spec = importlib.util.spec_from_file_location('gimp_prosty_profile', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def batch_files(folder):
    return sorted((p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
                  key=lambda p: p.name.lower())


def process_file(path, out_dir, fmt, quality, long_side):
    """Load, optionally shrink and export one file. The original file is never modified."""
    image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(str(path)))
    try:
        width, height = image.get_width(), image.get_height()
        if long_side and max(width, height) > long_side:
            image.scale(*scaled_size('long', long_side, width, height))
        target = unique_path(Path(out_dir) / f'{Path(path).stem}.{fmt}')
        export_image(image, target, fmt, quality, duplicate=False)
        return target
    finally:
        image.delete()


def batch_process(files, out_dir, fmt, quality, long_side, on_progress=None, cancelled=lambda: False):
    """Process `files`; returns (number done, list of 'name: problem')."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    done, errors = 0, []
    for index, path in enumerate(files):
        if cancelled():
            break
        if on_progress:
            on_progress(index, len(files), path)
        try:
            process_file(path, out_dir, fmt, quality, long_side)
            done += 1
        except GLib.Error as exc:
            errors.append(f'{Path(path).name}: {exc.message}')
        except Exception as exc:
            errors.append(f'{Path(path).name}: {exc}')
    return done, errors


# --- single instance (Windows) -------------------------------------------------------------------

_MUTEX = []


def mutex_name():
    """One panel per GIMP profile (a test profile does not block the user's panel)."""
    return 'Local\\GimpProstyPanel-' + hashlib.sha1(str(Gimp.directory()).lower().encode('utf-8')).hexdigest()[:12]


def acquire_single_instance(name=None):
    """True when this process may show the panel; False when another panel is already open."""
    if os.name != 'nt':
        return True
    name = name or mutex_name()
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return True
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _MUTEX.append(handle)
    return True


def release_single_instance():
    if os.name == 'nt':
        import ctypes
        while _MUTEX:
            ctypes.windll.kernel32.CloseHandle(_MUTEX.pop())


def focus_existing_panel():
    if os.name != 'nt':
        return
    import ctypes
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, TITLE)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)


# --- start-up together with GIMP -------------------------------------------------------------------

def parent_process_name():
    """Executable path of the process that started this plug-in (GIMP itself)."""
    if os.name != 'nt':
        return ''
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, os.getppid())  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ''
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ''
    finally:
        kernel32.CloseHandle(handle)


def detach_console():
    """GIMP runs Python plug-ins with python.exe; without this a terminal window stays open next to
    the panel. The plug-in talks to GIMP through pipes, so the console is not needed."""
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.FreeConsole()


def started_by_gimp_gui():
    """False in gimp-console (batch jobs, tests): the panel must never open there."""
    if os.name != 'nt':
        return os.environ.get('DISPLAY') is not None or os.environ.get('WAYLAND_DISPLAY') is not None
    name = Path(parent_process_name()).name.lower()
    return name.startswith('gimp') and 'console' not in name


def _visible_windows(pid):
    """[(hwnd, title, area, owner, has_title_bar)] of the visible top-level windows of process `pid`."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetWindow.restype = wintypes.HWND
    caption = 0x00C00000  # WS_CAPTION; the start-up splash screen has no title bar
    found = []

    def collect(hwnd, _param):
        owner_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if owner_pid.value == pid and user32.IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, title, 512)
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            style = user32.GetWindowLongW(hwnd, -16)  # GWL_STYLE
            found.append((hwnd, title.value, area, user32.GetWindow(hwnd, 4),  # GW_OWNER
                          style & caption == caption))
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(collect), 0)
    return found


def gimp_main_window():
    """Handle of GIMP's main window, or None while GIMP is still starting (splash screen)."""
    if os.name != 'nt' or not started_by_gimp_gui():
        return None
    # The splash screen ("GIMP Startup", translated) is also a large GIMP window, but without a title bar.
    candidates = [(area, hwnd) for hwnd, title, area, owner, has_title_bar in _visible_windows(os.getppid())
                  if not owner and has_title_bar and title and area >= 640 * 480]
    return max(candidates)[1] if candidates else None



# --- the panel -------------------------------------------------------------------------------------

class SimplePanel:
    def __init__(self):
        self.language = load_language_preference()
        set_language(self.language)
        self.image = None
        self.images = []
        self.signature = None
        self.busy = False
        self.export_format = None  # remembered between exports in this session
        self.quality = 90
        self.profile_tool = load_profile_module()
        if self.profile_tool is not None:
            try:
                self.profile_tool.ensure_helper()
            except Exception:
                pass
        self.window = Gtk.Window(title=TITLE)
        self.window.set_default_size(400, 720)
        GimpUi.window_set_transient(self.window)
        self.window.connect('destroy', self.on_destroy)
        self.poll_id = GLib.timeout_add_seconds(POLL_SECONDS, self.poll)
        self.build()

    def on_destroy(self, *args):
        if self.poll_id:
            GLib.source_remove(self.poll_id)
            self.poll_id = None
        Gtk.main_quit()

    # building blocks
    def build(self):
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
        scroller.add(root)
        self.window.add(scroller)
        title = Gtk.Label(xalign=0)
        title.set_markup('<span size="x-large" weight="bold">GIMP Prosty</span>')
        root.pack_start(title, False, False, 0)
        lang = Gtk.ComboBoxText()
        lang.append('auto', _('System Language'))
        for code in languages():
            lang.append(code, NATIVE_NAMES.get(code, code))
        lang.set_active_id(self.language)
        lang.set_tooltip_text(t('panel_language'))
        lang.connect('changed', self.change_language)
        root.pack_start(lang, False, False, 0)

        self.heading(root, _('Images'))
        self.button(root, _('Open Image') + '…', self.open_image)
        self.combo = Gtk.ComboBoxText()
        self.combo.set_tooltip_text(_('Image'))
        self.combo.connect('changed', self.select_image)
        root.pack_start(self.combo, False, False, 0)
        self.info = self.label(root, '')

        self.actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.pack_start(self.actions, False, False, 0)
        self.heading(self.actions, _('Image'))
        self.button(self.actions, _('Scale Image') + '…', self.resize)
        row = Gtk.Box(spacing=8, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.button(row, _('Rotate 90° counter-clock_wise', 'image-action'),
                    lambda: self.edit(lambda image: image.rotate(Gimp.RotationType.DEGREES270)))
        self.button(row, _('Rotate 90° _clockwise', 'image-action'),
                    lambda: self.edit(lambda image: image.rotate(Gimp.RotationType.DEGREES90)))
        self.button(self.actions, _('Flip _Horizontally', 'image-action'),
                    lambda: self.edit(lambda image: image.flip(Gimp.OrientationType.HORIZONTAL)))

        self.heading(self.actions, _('Crop') + ' · ' + _('Aspect Ratio'))
        row = Gtk.Box(spacing=6, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.ratio_buttons = []
        for a, b in RATIOS:
            button = self.button(row, f'{a}:{b}', lambda a=a, b=b: self.crop_to(a, b))
            self.ratio_buttons.append((button, a, b))
        self.swap = Gtk.CheckButton(label=t('swap_ratio'))
        self.swap.connect('toggled', self.update_ratio_labels)
        self.actions.pack_start(self.swap, False, False, 0)

        self.heading(self.actions, _('_Colors', 'context-action'))
        self.button(self.actions, _('Automatic contrast enhancement', 'drawable-action'), self.auto_contrast)
        self.button(self.actions, _('Brightness-Contrast') + '…', self.brightness_contrast)
        row = Gtk.Box(spacing=8, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.button(row, t('black_white'), self.black_white)
        self.button(row, t('sharpen'), self.sharpen)

        self.heading(self.actions, _('Save Image'))
        self.button(self.actions, _('Save Image') + ' (XCF)…', lambda: self.save(False))
        self.button(self.actions, _('Export Image') + ' (PNG / JPG / WebP)…', lambda: self.save(True))

        self.heading(root, t('batch_heading'))
        self.button(root, t('batch_button'), self.batch)
        self.heading(root, _('Interface'))
        self.mode_label = self.label(root, '')
        self.mode_button = self.button(root, '', self.toggle_mode)
        self.autostart = Gtk.CheckButton(label=t('autostart'))
        self.autostart.set_active(autostart_enabled())
        self.autostart.connect('toggled', self.toggle_autostart)
        root.pack_start(self.autostart, False, False, 0)

        tips = Gtk.Expander(label=_('Help'))
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        self.label(content, t('help'))
        tips.add(content)
        root.pack_start(tips, False, False, 0)
        self.status = self.label(root, t('select_image'))
        self.status.set_selectable(True)
        self.refresh()
        self.window.show_all()
        self.update_mode()
        self.window.present()

    def heading(self, parent, text):
        widget = Gtk.Label(xalign=0, margin_top=6)
        widget.set_markup('<b>' + GLib.markup_escape_text(text) + '</b>')
        parent.pack_start(widget, False, False, 0)
        return widget

    def label(self, parent, text):
        widget = Gtk.Label(label=text, xalign=0)
        widget.set_line_wrap(True)
        parent.pack_start(widget, False, False, 0)
        return widget

    def button(self, parent, text, callback):
        button = Gtk.Button(label=text)
        button.set_size_request(-1, 40)
        button.connect('clicked', lambda *args: self.guard(callback))
        parent.pack_start(button, True, True, 0)
        return button

    def set_status(self, text, error=False):
        self.status.set_markup(('<span foreground="#c01c28">⚠ {}</span>' if error else '{}')
                               .format(GLib.markup_escape_text(text)))

    def guard(self, callback):
        """Run a button action; show problems in the status line instead of losing them."""
        self.busy = True
        try:
            callback()
        except UserMessage as exc:
            self.set_status(str(exc), error=True)
        except GLib.Error as exc:
            self.set_status(t('failed', exc.message), error=True)
        except Exception as exc:
            self.set_status(t('failed', exc), error=True)
        finally:
            self.busy = False

    def change_language(self, combo):
        self.language = combo.get_active_id() or 'auto'
        set_language(self.language)
        save_prefs(language=self.language)
        self.window.remove(self.window.get_child())
        self.build()

    # image list
    def current_signature(self):
        return [(image.get_id(), image.get_name(), image.get_width(), image.get_height(), image.is_dirty())
                for image in Gimp.get_images()]

    def poll(self):
        """Keep the image list in sync with GIMP (images opened, closed, renamed or resized there)."""
        if not self.busy:
            try:
                if self.current_signature() != self.signature:
                    self.refresh()
            except Exception:
                pass  # GIMP may be closing; the next tick will try again
        return GLib.SOURCE_CONTINUE

    def refresh(self):
        previous = self.image.get_id() if self.image and self.image.is_valid() else None
        self.images = Gimp.get_images()
        self.signature = self.current_signature()
        self.combo.remove_all()
        selected = 0
        for index, image in enumerate(self.images):
            self.combo.append_text(image.get_name() + (' *' if image.is_dirty() else ''))
            if image.get_id() == previous:
                selected = index
        self.combo.set_active(selected if self.images else -1)
        self.select_image()

    def select_image(self, *args):
        index = self.combo.get_active()
        image = self.images[index] if 0 <= index < len(self.images) else None
        self.image = image if image is not None and image.is_valid() else None
        self.actions.set_sensitive(self.image is not None)
        self.info.set_text(f'{self.image.get_width()} × {self.image.get_height()} px' if self.image
                           else _('Image') + ': —')

    def require_image(self):
        if self.image is None:
            raise UserMessage(t('no_image'))
        if not self.image.is_valid():
            self.refresh()
            raise UserMessage(t('image_closed'))
        return self.image

    def selected_layer(self, image):
        layers = image.get_selected_layers()
        if len(layers) != 1 or layers[0].is_group():
            raise UserMessage(t('one_layer'))
        return layers[0]

    # actions
    # dialogs
    def dialog(self, title, ok_label):
        dialog = Gtk.Dialog(title=title, transient_for=self.window, modal=True)
        dialog.add_button(_('_Cancel'), Gtk.ResponseType.CANCEL)
        ok = dialog.add_button(ok_label, Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_border_width(18)
        return dialog, box, ok

    def confirm(self, text):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.YES_NO, text=text)
        answer = dialog.run() == Gtk.ResponseType.YES
        dialog.destroy()
        return answer

    def file_chooser(self, title, action, accept):
        dialog = Gtk.FileChooserDialog(title=title, transient_for=self.window, action=action)
        dialog.add_buttons(_('_Cancel'), Gtk.ResponseType.CANCEL, accept, Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        return dialog

    def run_chooser(self, dialog):
        filename = dialog.get_filename() if dialog.run() == Gtk.ResponseType.OK else None
        dialog.destroy()
        return filename

    def choose_open(self):
        dialog = self.file_chooser(_('Open Image'), Gtk.FileChooserAction.OPEN, _('_Open'))
        images = Gtk.FileFilter()
        images.set_name(_('Images'))
        for suffix in IMAGE_SUFFIXES:
            images.add_pattern('*' + suffix)
            images.add_pattern('*' + suffix.upper())
        everything = Gtk.FileFilter()
        everything.set_name(_('All Files'))
        everything.add_pattern('*')
        dialog.add_filter(images)
        dialog.add_filter(everything)
        source = source_file(self.image) if self.image and self.image.is_valid() else None
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        return self.run_chooser(dialog)

    def choose_save(self, image):
        """XCF file name for `image`, or None when cancelled."""
        dialog = self.file_chooser(_('Save Image'), Gtk.FileChooserAction.SAVE, _('_Save'))
        dialog.set_do_overwrite_confirmation(True)
        xcf = image.get_xcf_file()
        xcf_path = Path(xcf.get_path()) if xcf is not None and xcf.get_path() else None
        source = xcf_path or source_file(image)
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        dialog.set_current_name((xcf_path.stem if xcf_path else default_stem(image)) + '.xcf')
        filename = self.run_chooser(dialog)
        if filename and not filename.lower().endswith('.xcf'):
            filename = with_extension(filename, 'xcf')
            if Path(filename).exists() and not self.confirm(t('overwrite', Path(filename).name)):
                return None
        return filename

    def choose_export(self, image):
        """(file name, format, quality) for exporting `image`, or None when cancelled."""
        source = source_file(image)
        fmt = self.export_format or (format_for(source.name) if source else None) or 'png'
        dialog = self.file_chooser(_('Export Image'), Gtk.FileChooserAction.SAVE, _('_Export'))
        dialog.set_do_overwrite_confirmation(True)
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        dialog.set_current_name(default_stem(image) + '.' + fmt)
        grid = Gtk.Grid(column_spacing=12, row_spacing=6, margin=6)
        kind = Gtk.ComboBoxText()
        for key, (label, _proc, _suffixes) in EXPORT_FORMATS.items():
            kind.append(key, label)
        kind.set_active_id(fmt)
        quality_label = Gtk.Label(label=_('Quality'), xalign=1)
        quality = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
        quality.set_digits(0)
        quality.set_value(self.quality)
        quality.set_hexpand(True)
        hint = Gtk.Label(label=t('quality_hint'), xalign=0)
        grid.attach(Gtk.Label(label=_('File Type:'), xalign=1), 0, 0, 1, 1)
        grid.attach(kind, 1, 0, 1, 1)
        grid.attach(quality_label, 0, 1, 1, 1)
        grid.attach(quality, 1, 1, 1, 1)
        grid.attach(hint, 1, 2, 1, 1)

        def changed(*args):
            key = kind.get_active_id()
            name = dialog.get_current_name()
            if name:
                dialog.set_current_name(with_extension(name, key))
            for widget in (quality_label, quality, hint):
                widget.set_visible(key != 'png')
        kind.connect('changed', changed)
        grid.show_all()
        dialog.set_extra_widget(grid)
        changed()
        accepted = dialog.run() == Gtk.ResponseType.OK
        filename, key, level = dialog.get_filename(), kind.get_active_id(), int(quality.get_value())
        dialog.destroy()
        if not accepted or not filename:
            return None
        typed = format_for(filename)
        if typed is None:
            filename = with_extension(filename, key)
            if Path(filename).exists() and not self.confirm(t('overwrite', Path(filename).name)):
                return None
        else:
            key = typed
        self.export_format, self.quality = key, level
        return filename, key, level

    # actions
    def open_image(self):
        filename = self.choose_open()
        if not filename:
            return
        try:
            image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(filename))
        except GLib.Error as exc:
            raise UserMessage(t('open_failed', exc.message))
        if not image:
            raise UserMessage(t('open_failed', filename))
        Gimp.Display.new(image)
        self.image = image
        self.refresh()
        self.set_status(t('opened', filename))

    def edit(self, callback):
        image = self.require_image()
        image.undo_group_start()
        try:
            if callback(image) is False:
                raise UserMessage(t('failed', ''))
        finally:
            image.undo_group_end()
            Gimp.displays_flush()
        self.refresh()
        self.set_status(t('done_undo'))

    def resize(self):
        image = self.require_image()
        width, height = image.get_width(), image.get_height()
        dialog, box, ok = self.dialog(_('Scale Image'), _('Scale Image'))
        mode = Gtk.ComboBoxText()
        for key, text in (('long', t('long_side')), ('width', _('Width') + ' (px)'),
                          ('height', _('Height') + ' (px)'), ('percent', t('percent'))):
            mode.append(key, text)
        spin = Gtk.SpinButton.new_with_range(1, MAX_SIDE, 1)
        spin.set_activates_default(True)
        result = Gtk.Label(xalign=0)
        start = {'long': max(width, height), 'width': width, 'height': height, 'percent': 100}

        def update(*args):
            new_width, new_height = scaled_size(mode.get_active_id(), spin.get_value_as_int(), width, height)
            fits = max(new_width, new_height) <= MAX_SIDE
            result.set_text(t('result', new_width, new_height) if fits else t('too_big', MAX_SIDE))
            ok.set_sensitive(fits and (new_width, new_height) != (width, height))

        def mode_changed(*args):
            key = mode.get_active_id()
            spin.set_range(1, 1000 if key == 'percent' else MAX_SIDE)
            spin.set_value(start[key])
            update()

        def preset(key, value):
            mode.set_active_id(key)
            spin.set_value(value)
            update()
        mode.connect('changed', mode_changed)
        spin.connect('value-changed', update)
        box.add(mode)
        box.add(spin)
        self.label(box, t('presets'))
        row = Gtk.Box(spacing=6, homogeneous=True)
        for key, value in SCALE_PRESETS:
            button = Gtk.Button(label=f'{value} %' if key == 'percent' else f'{value} px')
            button.connect('clicked', lambda *args, key=key, value=value: preset(key, value))
            row.pack_start(button, True, True, 0)
        box.add(row)
        box.add(result)
        self.label(box, _('Keep the original aspect ratio'))
        mode.set_active_id('long')
        dialog.show_all()
        accepted = dialog.run() == Gtk.ResponseType.OK
        new_size = scaled_size(mode.get_active_id(), spin.get_value_as_int(), width, height)
        dialog.destroy()
        if accepted:
            self.apply_scale(*new_size)

    def apply_scale(self, new_width, new_height):
        if max(new_width, new_height) > MAX_SIDE:
            raise UserMessage(t('too_big', MAX_SIDE))
        self.edit(lambda image: image.scale(new_width, new_height))

    def update_ratio_labels(self, *args):
        for button, a, b in self.ratio_buttons:
            button.set_label(f'{b}:{a}' if self.swap.get_active() else f'{a}:{b}')

    def crop_to(self, a, b):
        image = self.require_image()
        if self.swap.get_active():
            a, b = b, a
        width, height = image.get_width(), image.get_height()
        new_width, new_height, x, y = aspect_crop(width, height, a, b)
        if (new_width, new_height) == (width, height):
            self.set_status(t('already_ratio'))
            return
        self.edit(lambda image: image.crop(new_width, new_height, x, y))

    def auto_contrast(self):
        layer = self.selected_layer(self.require_image())
        self.edit(lambda image: layer.levels_stretch())

    def brightness_contrast(self):
        layer = self.selected_layer(self.require_image())
        dialog, box, ok = self.dialog(_('Brightness-Contrast'), _('_OK'))
        sliders = []
        for text in (_('Brightness'), _('Contrast')):
            self.label(box, text)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -100, 100, 1)
            scale.set_digits(0)
            scale.set_value(0)
            scale.add_mark(0, Gtk.PositionType.BOTTOM, None)
            scale.set_size_request(320, -1)
            box.add(scale)
            sliders.append(scale)
        dialog.show_all()
        accepted = dialog.run() == Gtk.ResponseType.OK
        brightness, contrast = (slider.get_value() for slider in sliders)
        dialog.destroy()
        if accepted and (brightness or contrast):
            self.apply_brightness_contrast(brightness, contrast, layer)

    def apply_brightness_contrast(self, brightness, contrast, layer=None):
        layer = layer or self.selected_layer(self.require_image())
        self.edit(lambda image: layer.brightness_contrast(brightness / 100, contrast / 100))

    def black_white(self):
        layer = self.selected_layer(self.require_image())
        if layer.is_gray():
            raise UserMessage(t('already_gray'))
        if layer.is_indexed():
            raise UserMessage(t('needs_rgb'))
        self.edit(lambda image: layer.desaturate(Gimp.DesaturateMode.LUMINANCE))

    def sharpen(self):
        layer = self.selected_layer(self.require_image())
        if layer.is_indexed():
            raise UserMessage(t('needs_rgb'))

        def apply(image):
            unsharp = Gimp.DrawableFilter.new(layer, 'gegl:unsharp-mask', t('sharpen'))
            config = unsharp.get_config()
            config.set_property('std-dev', 1.5)
            config.set_property('scale', 0.6)
            unsharp.update()
            layer.merge_filter(unsharp)
        self.edit(apply)

    def save(self, export):
        image = self.require_image()
        if export:
            choice = self.choose_export(image)
            if not choice:
                return
            filename, fmt, quality = choice
            export_image(image, filename, fmt, quality)
            self.set_status(t('exported', filename))
            return
        filename = self.choose_save(image)
        if not filename:
            return
        if not Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, Gio.File.new_for_path(filename)):
            raise UserMessage(t('failed', _('Save Image')))
        self.set_status(t('saved', filename))

    def toggle_autostart(self, check):
        save_prefs(autostart=check.get_active())
        self.set_status(t('autostart_on' if check.get_active() else 'autostart_off'))

    # interface mode (simple / full GIMP layout)
    def update_mode(self):
        tool = self.profile_tool
        if tool is None:
            self.mode_label.set_text(t('mode_unavailable'))
            self.mode_button.hide()
            return
        try:
            mode, pending = tool.current_mode(), tool.pending_mode()
        except Exception as exc:
            self.mode_label.set_text(t('failed', exc))
            self.mode_button.hide()
            return
        text = t('mode_simple' if mode == 'simple' else 'mode_full')
        if pending:
            text += '\n' + t('pending_' + pending)
        self.mode_label.set_text(text)
        self.mode_button.set_label(t('cancel_pending') if pending
                                   else t('switch_to_full' if mode == 'simple' else 'switch_to_simple'))
        self.mode_button.show()

    def toggle_mode(self):
        tool = self.profile_tool
        if tool is None:
            raise UserMessage(t('mode_unavailable'))
        if tool.pending_mode():
            # The same button cancels; ask first so a second "did it work?" click cannot undo the switch.
            if not self.confirm(t('confirm_cancel')):
                return
            tool.cancel_pending()
            self.update_mode()
            self.set_status(t('pending_cancelled'))
            return
        target = 'full' if tool.current_mode() == 'simple' else 'simple'
        choice = self.ask_switch()
        if choice is None:
            return
        tool.schedule(target, restart=choice == 'now')
        self.update_mode()
        self.set_status(t('pending_' + target))
        if choice == 'now':
            self.quit_gimp()

    def ask_switch(self):
        """'now' (close and restart GIMP), 'later' (when GIMP is closed) or None (cancelled)."""
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.NONE, text=t('confirm_switch'))
        dialog.add_buttons(_('_Cancel'), Gtk.ResponseType.CANCEL, t('switch_later'), 1, t('switch_now'), 2)
        dialog.set_default_response(2)
        response = dialog.run()
        dialog.destroy()
        return {2: 'now', 1: 'later'}.get(response)

    def quit_gimp(self):
        """Ask GIMP to quit normally; GIMP itself asks about unsaved images (and may be cancelled)."""
        proc = Gimp.get_pdb().lookup_procedure('gimp-quit')
        config = proc.create_config()
        config.set_property('force', False)
        proc.run(config)

    # many images at once
    def batch(self):
        dialog, box, start = self.dialog(t('batch_title'), t('start'))
        box.set_size_request(460, -1)
        self.label(box, t('batch_source'))
        source = Gtk.FileChooserButton(title=t('batch_source'), action=Gtk.FileChooserAction.SELECT_FOLDER)
        current = source_file(self.image) if self.image and self.image.is_valid() else None
        if current and current.parent.is_dir():
            source.set_current_folder(str(current.parent))
        box.add(source)
        self.label(box, t('batch_target', OUT_SUBDIR))
        target = Gtk.FileChooserButton(title=_('Folder'), action=Gtk.FileChooserAction.SELECT_FOLDER)
        box.add(target)
        self.label(box, t('batch_long_side'))
        long_side = Gtk.SpinButton.new_with_range(0, MAX_SIDE, 10)
        long_side.set_value(1920)
        box.add(long_side)
        grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        kind = Gtk.ComboBoxText()
        for key, (label, _proc, _suffixes) in EXPORT_FORMATS.items():
            kind.append(key, label)
        kind.set_active_id(self.export_format or 'jpg')
        quality = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
        quality.set_digits(0)
        quality.set_value(self.quality)
        quality.set_hexpand(True)
        grid.attach(Gtk.Label(label=_('File Type:'), xalign=1), 0, 0, 1, 1)
        grid.attach(kind, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_('Quality'), xalign=1), 0, 1, 1, 1)
        grid.attach(quality, 1, 1, 1, 1)
        box.add(grid)
        self.label(box, t('batch_note'))
        progress = Gtk.ProgressBar(show_text=True)
        box.add(progress)
        report = self.label(box, '')
        report.set_selectable(True)
        state = {'running': False, 'cancel': False, 'close': False}

        def on_response(_dialog, response):
            if state['running'] and response != Gtk.ResponseType.OK:
                state['cancel'] = True
                state['close'] = response in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT)
        dialog.connect('response', on_response)
        dialog.connect('delete-event', lambda *args: state['running'])  # never destroy while working
        dialog.show_all()

        def on_progress(index, total, path):
            progress.set_fraction(index / total)
            progress.set_text(f'{index + 1} / {total}: {Path(path).name}')
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)

        while not state['close'] and dialog.run() == Gtk.ResponseType.OK:
            folder = source.get_filename()
            if not folder:
                report.set_text(t('batch_choose_folder'))
                continue
            files = batch_files(folder)
            if not files:
                report.set_text(t('batch_empty'))
                continue
            out_dir = Path(target.get_filename() or Path(folder) / OUT_SUBDIR)
            fmt, level = kind.get_active_id(), int(quality.get_value())
            self.export_format, self.quality = fmt, level
            state.update(running=True, cancel=False)
            start.set_sensitive(False)
            try:
                done, errors = batch_process(files, out_dir, fmt, level, long_side.get_value_as_int(),
                                             on_progress, lambda: state['cancel'])
            finally:
                state['running'] = False
                start.set_sensitive(True)
            progress.set_fraction(1 if done + len(errors) == len(files) else (done + len(errors)) / len(files))
            progress.set_text(f'{done + len(errors)} / {len(files)}')
            summary = t('batch_done', done, len(errors), out_dir)
            if errors:
                summary += '\n' + '\n'.join(errors[:5]) + ('\n…' if len(errors) > 5 else '')
            report.set_text(summary)
            self.set_status(summary, error=bool(errors))
        dialog.destroy()


def run(procedure, config, data):
    if not acquire_single_instance():
        focus_existing_panel()
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())
    detach_console()
    GimpUi.init('gimp-prosty')
    SimplePanel()
    Gtk.main()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


def run_at_startup(procedure, config, data):
    """Runs automatically when GIMP starts: opens the panel once GIMP's main window is up."""
    # GIMP's start-up waits until a persistent procedure reports that it is ready; report it at once.
    # (persistent_enable() only lets GLib's main loop handle messages from GIMP; it is not that signal.)
    procedure.persistent_ready()
    procedure.get_plug_in().persistent_enable()
    if started_by_gimp_gui() and autostart_enabled() and acquire_single_instance():
        detach_console()
        GimpUi.init('gimp-prosty')
        waited = {'ticks': 0}

        def show_when_ready():
            waited['ticks'] += 1
            if os.name == 'nt' and gimp_main_window() is None and waited['ticks'] < 240:
                return GLib.SOURCE_CONTINUE  # still the splash screen; check again in 0.5 s (max. 2 min)
            SimplePanel()
            return GLib.SOURCE_REMOVE
        GLib.timeout_add(500, show_when_ready)
        Gtk.main()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


class GimpProsty(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False, None, None

    def do_query_procedures(self):
        return [PROCEDURE, EXTENSION]

    def do_create_procedure(self, name):
        if name == EXTENSION:
            # A persistent procedure without arguments is started by GIMP at every launch.
            procedure = Gimp.Procedure.new(self, name, Gimp.PDBProcType.PERSISTENT, run_at_startup, None)
            procedure.set_documentation('Otwiera panel GIMP Prosty przy starcie GIMP-a',
                                        'Można to wyłączyć w panelu (sekcja Interfejs).', name)
            procedure.set_attribution('GIMP Prosty', 'GPL-3.0-or-later', '2026')
            return procedure
        procedure = Gimp.Procedure.new(self, name, Gimp.PDBProcType.PLUGIN, run, None)
        procedure.add_enum_argument('run-mode', 'Run mode', 'Run mode', Gimp.RunMode, Gimp.RunMode.INTERACTIVE,
                                    GObject.ParamFlags.READWRITE)
        procedure.set_menu_label('GIMP Prosty…')
        procedure.add_menu_path('<Image>/Tools')
        procedure.set_documentation('Prosty panel codziennych czynności',
                                    'Otwieranie, rozmiar, kadrowanie, korekty, eksport i przetwarzanie folderu.', name)
        procedure.set_attribution('GIMP Prosty', 'GPL-3.0-or-later', '2026')
        return procedure


if __name__ == '__main__':
    Gimp.main(GimpProsty.__gtype__, sys.argv)
