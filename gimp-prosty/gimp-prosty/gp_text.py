"""Panel texts and translations."""
import gettext
import locale
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, Gtk, GLib

TITLE = 'GIMP Prosty'
LOCALES = Path(Gimp.locale_directory())
RTL_LANGUAGES = ('ar', 'he', 'fa', 'ur', 'ckb', 'yi')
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
    'folder_unreadable': {'en': 'Cannot read the folder {}: {}',
        'pl': 'Nie można odczytać folderu {}: {}'},
    'folder_unwritable': {'en': 'Cannot create the output folder {}: {}',
        'pl': 'Nie można utworzyć folderu docelowego {}: {}'},
    'selected': {'en': 'Selected: {} — {} × {} px',
        'pl': 'Wybrany: {} — {} × {} px'},
    'flip_vertical': {'en': 'Flip vertically',
        'pl': 'Odbij pionowo'},
    'straighten': {'en': 'Straighten / rotate by angle…',
        'pl': 'Prostuj / obróć o kąt…'},
    'angle': {'en': 'Angle in degrees (positive = clockwise)',
        'pl': 'Kąt w stopniach (dodatni = w prawo)'},
    'trim_corners': {'en': 'Cut off the empty corners',
        'pl': 'Przytnij puste rogi'},
    'crop_selection': {'en': 'Crop to selection',
        'pl': 'Kadruj do zaznaczenia'},
    'no_selection': {'en': 'First select an area in the GIMP window (a selection tool in the toolbox).',
        'pl': 'Najpierw zaznacz obszar w oknie GIMP-a (narzędziem zaznaczania z przybornika).'},
    'colors_dialog': {'en': 'Saturation and temperature…',
        'pl': 'Nasycenie i temperatura…'},
    'saturation': {'en': 'Saturation',
        'pl': 'Nasycenie'},
    'warmth': {'en': 'Temperature (cooler ← → warmer)',
        'pl': 'Temperatura (chłodniej ← → cieplej)'},
    'needs_color': {'en': 'This needs a color (RGB) image.',
        'pl': 'To wymaga kolorowego obrazu (RGB).'},
    'blur': {'en': 'Blur',
        'pl': 'Rozmycie'},
    'blur_button': {'en': 'Blur…',
        'pl': 'Rozmyj…'},
    'radius': {'en': 'Strength (px)',
        'pl': 'Siła (px)'},
    'extras': {'en': 'Extras',
        'pl': 'Dodatki'},
    'background_button': {'en': 'Make background transparent…',
        'pl': 'Przezroczyste tło…'},
    'background_hint': {'en': 'Select the area first, for example with the fuzzy select tool (magic wand).',
        'pl': 'Najpierw zaznacz obszar, np. narzędziem zaznaczania rozmytego (różdżką).'},
    'remove_selected': {'en': 'Remove the selected area',
        'pl': 'Usuń zaznaczony obszar'},
    'keep_selected': {'en': 'Keep only the selected area',
        'pl': 'Zostaw tylko zaznaczony obszar'},
    'feather': {'en': 'Soften the edge (px)',
        'pl': 'Zmiękczenie krawędzi (px)'},
    'background_done': {'en': 'Done. Export as PNG or WebP to keep the transparency.',
        'pl': 'Gotowe. Wyeksportuj jako PNG lub WebP, aby zachować przezroczystość.'},
    'watermark_button': {'en': 'Watermark / signature…',
        'pl': 'Znak wodny / podpis…'},
    'watermark_text': {'en': 'Text',
        'pl': 'Tekst'},
    'watermark_logo': {'en': 'or a logo file (used instead of the text)',
        'pl': 'albo plik z logo (zamiast tekstu)'},
    'watermark_clear': {'en': 'Do not use a logo',
        'pl': 'Nie używaj logo'},
    'watermark_empty': {'en': 'Type a text or choose a logo file.',
        'pl': 'Wpisz tekst albo wybierz plik z logo.'},
    'position': {'en': 'Position',
        'pl': 'Położenie'},
    'size_percent': {'en': 'Width (% of the picture)',
        'pl': 'Szerokość (% obrazu)'},
    'opacity': {'en': 'Opacity (%)',
        'pl': 'Krycie (%)'},
    'text_color': {'en': 'Text color',
        'pl': 'Kolor tekstu'},
    'white': {'en': 'White',
        'pl': 'Biały'},
    'black': {'en': 'Black',
        'pl': 'Czarny'},
    'pos_tl': {'en': 'Top left',
        'pl': 'Lewy górny róg'},
    'pos_tc': {'en': 'Top',
        'pl': 'Góra'},
    'pos_tr': {'en': 'Top right',
        'pl': 'Prawy górny róg'},
    'pos_cl': {'en': 'Left',
        'pl': 'Lewa strona'},
    'pos_cc': {'en': 'Centre',
        'pl': 'Środek'},
    'pos_cr': {'en': 'Right',
        'pl': 'Prawa strona'},
    'pos_bl': {'en': 'Bottom left',
        'pl': 'Lewy dolny róg'},
    'pos_bc': {'en': 'Bottom',
        'pl': 'Dół'},
    'pos_br': {'en': 'Bottom right',
        'pl': 'Prawy dolny róg'},
    'preset_button': {'en': 'Export for…',
        'pl': 'Eksportuj do…'},
    'preset_instagram': {'en': 'Instagram post 4:5 (1350 px, JPG)',
        'pl': 'Post na Instagram 4:5 (1350 px, JPG)'},
    'preset_square': {'en': 'Square 1:1 (1080 px, JPG)',
        'pl': 'Kwadrat 1:1 (1080 px, JPG)'},
    'preset_story': {'en': 'Story / Reels 9:16 (1920 px, JPG)',
        'pl': 'Relacja / Reels 9:16 (1920 px, JPG)'},
    'preset_facebook': {'en': 'Facebook (2048 px, JPG)',
        'pl': 'Facebook (2048 px, JPG)'},
    'preset_email': {'en': 'E-mail (1280 px, small JPG)',
        'pl': 'E-mail (1280 px, mały JPG)'},
    'preset_web': {'en': 'Web page (1920 px, WebP)',
        'pl': 'Strona WWW (1920 px, WebP)'},
    'preset_note': {'en': 'A copy is cropped from the centre and shrunk; the open image does not change.',
        'pl': 'Kadrowana od środka i zmniejszana jest kopia; otwarty obraz się nie zmienia.'},
    'strip': {'en': 'Remove location and camera data',
        'pl': 'Usuń dane o lokalizacji i aparacie'},
    'name_pattern': {'en': 'File names ({{name}} = original name, {{n}} = number)',
        'pl': 'Nazwy plików ({{name}} = oryginalna nazwa, {{n}} = numer)'},
    'batch_watermark': {'en': 'Add the watermark (as last set)',
        'pl': 'Dodaj znak wodny (według ostatnich ustawień)'},
    'tools_button': {'en': 'Choose toolbox tools…',
        'pl': 'Wybierz narzędzia przybornika…'},
    'tools_title': {'en': 'Tools in the simple layout',
        'pl': 'Narzędzia w prostym układzie'},
    'tools_recommended': {'en': 'Recommended set',
        'pl': 'Zestaw zalecany'},
    'tools_none': {'en': 'Choose at least one tool.',
        'pl': 'Wybierz co najmniej jedno narzędzie.'},
    'repair_button': {'en': 'Restore the default GIMP layout…',
        'pl': 'Przywróć domyślny układ GIMP-a…'},
    'repair_confirm': {'en': 'Replace the toolbox and window layout with GIMP’s default? The current files are backed up first.',
        'pl': 'Zastąpić układ przybornika i okien domyślnym układem GIMP-a? Obecne pliki trafią najpierw do kopii.'},
    'pending_default': {'en': 'The default GIMP layout will be restored after you close GIMP.',
        'pl': 'Domyślny układ GIMP-a zostanie przywrócony po zamknięciu GIMP-a.'},
    'help': {'en': 'Crop tool: Shift+C, confirm with Enter\nText: T\nUndo: Ctrl+Z, redo: Ctrl+Y\n'
                   'Show/hide side panels: Tab\nAll tools: GIMP menu Tools',
             'pl': 'Narzędzie kadrowania: Shift+C, zatwierdź Enterem\nTekst: T\nCofnij: Ctrl+Z, ponów: Ctrl+Y\n'
                   'Pokaż/ukryj panele boczne: Tab\nWszystkie narzędzia: menu Narzędzia w GIMP-ie'},
}


TOOL_NAMES = {
    'move': {'en': 'Move', 'pl': 'Przesuwanie'},
    'rect-select': {'en': 'Rectangle select', 'pl': 'Zaznaczanie prostokątne'},
    'ellipse-select': {'en': 'Ellipse select', 'pl': 'Zaznaczanie eliptyczne'},
    'free-select': {'en': 'Free select (lasso)', 'pl': 'Zaznaczanie odręczne (lasso)'},
    'fuzzy-select': {'en': 'Fuzzy select (magic wand)', 'pl': 'Zaznaczanie rozmyte (różdżka)'},
    'by-color-select': {'en': 'Select by color', 'pl': 'Zaznaczanie według koloru'},
    'iscissors': {'en': 'Intelligent scissors', 'pl': 'Inteligentne nożyce'},
    'foreground-select': {'en': 'Foreground select', 'pl': 'Zaznaczanie pierwszego planu'},
    'crop': {'en': 'Cropping', 'pl': 'Kadrowanie'},
    'unified-transform': {'en': 'Unified transform', 'pl': 'Przekształcanie ujednolicone'},
    'rotate': {'en': 'Rotating', 'pl': 'Obracanie'},
    'scale': {'en': 'Scaling', 'pl': 'Skalowanie'},
    'shear': {'en': 'Shear', 'pl': 'Pochylanie'},
    'perspective': {'en': 'Perspective', 'pl': 'Perspektywa'},
    'flip': {'en': 'Flipping', 'pl': 'Odbijanie'},
    'align': {'en': 'Alignment', 'pl': 'Wyrównywanie'},
    'transform-3d': {'en': '3D transform', 'pl': 'Przekształcanie 3D'},
    'handle-transform': {'en': 'Handle transform', 'pl': 'Przekształcanie uchwytami'},
    'warp': {'en': 'Warp transform', 'pl': 'Wypaczanie'},
    'cage': {'en': 'Cage transform', 'pl': 'Przekształcanie klatką'},
    'bucket-fill': {'en': 'Bucket fill', 'pl': 'Wypełnianie kubełkiem'},
    'gradient': {'en': 'Color gradient', 'pl': 'Gradient barw'},
    'paintbrush': {'en': 'Brush', 'pl': 'Pędzel'},
    'pencil': {'en': 'Pencil', 'pl': 'Ołówek'},
    'airbrush': {'en': 'Airbrush', 'pl': 'Aerograf'},
    'ink': {'en': 'Calligraphy ink', 'pl': 'Stalówka'},
    'mypaint-brush': {'en': 'MyPaint brushes', 'pl': 'Pędzle MyPaint'},
    'eraser': {'en': 'Rubber (eraser)', 'pl': 'Gumka'},
    'clone': {'en': 'Clone', 'pl': 'Klonowanie'},
    'perspective-clone': {'en': 'Perspective clone', 'pl': 'Klonowanie w perspektywie'},
    'heal': {'en': 'Healing', 'pl': 'Łatka'},
    'smudge': {'en': 'Smudging', 'pl': 'Rozsmarowywanie'},
    'convolve': {'en': 'Blur / sharpen brush', 'pl': 'Rozmywanie / wyostrzanie'},
    'dodge-burn': {'en': 'Dodge / burn', 'pl': 'Rozjaśnianie / wypalanie'},
    'path': {'en': 'Paths', 'pl': 'Ścieżki'},
    'text': {'en': 'Text tool', 'pl': 'Wpisywanie tekstu'},
    'color-picker': {'en': 'Color picker', 'pl': 'Pipeta'},
    'measure': {'en': 'Ruler', 'pl': 'Miarka'},
    'zoom': {'en': 'Magnifier', 'pl': 'Powiększanie'},
    'brightness-contrast': {'en': 'Brightness and contrast', 'pl': 'Jasność i kontrast'},
    'threshold': {'en': 'Thresholding', 'pl': 'Progowanie'},
    'levels': {'en': 'Color levels', 'pl': 'Poziomy'},
    'curves': {'en': 'Color curves', 'pl': 'Krzywe'},
    'offset': {'en': 'Cyclic offset', 'pl': 'Przesunięcie cykliczne'},
    'gegl': {'en': 'GEGL operation', 'pl': 'Operacja GEGL'},
}


class UserMessage(Exception):
    """An expected problem; its text is shown in the panel status line as it is."""



def tool_label(name):
    texts = TOOL_NAMES.get(name)
    return texts.get(LANGUAGE, texts['en']) if texts else name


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
