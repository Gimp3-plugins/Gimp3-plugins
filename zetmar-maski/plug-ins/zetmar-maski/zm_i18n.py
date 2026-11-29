"""Polish source strings with an English translation. SPDX-License-Identifier: MIT.

Polish is used when GIMP's language (LANGUAGE, LC_ALL, LC_MESSAGES, LANG or the system
locale) is Polish; otherwise English. ZETMAR_MASKI_LANG=pl|en overrides the detection.
"""
import locale
import os

EN = {
    'Edytuj maskę Zetmar…': 'Edit Zetmar mask…',
    'Maski jasności i koloru…': 'Luminosity and color masks…',
    'Zmień ustawienia maski utworzonej przez Zetmar Maski.': 'Change the settings of a mask created by Zetmar Maski.',
    'Przelicza maskę lub kanał w miejscu, na podstawie zapisanych ustawień.':
        'Recomputes the mask or channel in place from its stored settings.',
    'Twórz maski jasności i koloru z podglądem.': 'Create luminosity and color masks with a preview.',
    'Maska warstwy, kanał lub zaznaczenie. Obliczenia bez zmiany pikseli źródła.':
        'Layer mask, channel or selection. Source pixels are never changed.',
    'Wynik': 'Output',
    'Sposób zapisania maski': 'How the mask is stored',
    'Nazwa': 'Name',
    'Nazwa warstwy lub kanału': 'Layer or channel name',
    'Preset jest zbyt duży.': 'The preset is too large.',
    'Nieobsługiwany preset Zetmar Maski.': 'Unsupported Zetmar Maski preset.',
    'Nieprawidłowe rozmycie (wymagane 0–100 px).': 'Invalid blur (0–100 px required).',
    'Początek zakresu nie może być większy od końca.': 'The range start cannot be greater than its end.',
    'Stopień maski klasycznej musi być liczbą całkowitą 1–5.': 'The classic mask degree must be an integer 1–5.',
    'Niepełne dane RGBA.': 'Incomplete RGBA data.',
    'Rozmiar maski nie pasuje do obrazu.': 'The mask size does not match the image.',
    'Plik nie jest poprawnym presetem JSON.': 'The file is not a valid JSON preset.',
    'Rozmiar zaznaczenia nie pasuje do obrazu.': 'The selection size does not match the image.',
    'Nieznane pole presetu: {name}.': 'Unknown preset field: {name}.',
    'Nieprawidłowa wartość: {name} (wymagane 0–1).': 'Invalid value: {name} (0–1 required).',
    'Nieprawidłowa wartość logiczna: {name}.': 'Invalid boolean value: {name}.',
    'Nieprawidłowa wartość: {name}.': 'Invalid value: {name}.',
    'Zetmar Maski — obliczanie maski…': 'Zetmar Maski — computing mask…',
    'Zmień tryb obrazu na RGB: Obraz → Tryb → RGB.': 'Convert the image to RGB: Image → Mode → RGB.',
    'Zaznacz dokładnie jedną warstwę ze zdjęciem (nie grupę, maskę ani kanał).':
        'Select exactly one image layer (not a group, mask or channel).',
    'Nieznany rodzaj wyniku.': 'Unknown output type.',
    'Warstwa ma już maskę. Wybierz nową warstwę lub kanał; istniejąca maska nie zostanie zastąpiona.':
        'The layer already has a mask. Choose a new layer or a channel; the existing mask will not be replaced.',
    'Zaznacz jedną warstwę z maską Zetmar Maski albo jej kanał.':
        'Select one layer with a Zetmar Maski mask, or its channel.',
    'Wybrana warstwa, maska lub kanał nie zawiera maski Zetmar Maski.':
        'The selected layer, mask or channel does not contain a Zetmar Maski mask.',
    'Nie znaleziono warstwy źródłowej tej maski.': 'The source layer of this mask was not found.',
    'Warstwa leży poza obszarem obrazu.': 'The layer lies outside the image canvas.',
    'Zetmar Maski — edycja maski': 'Zetmar Maski — edit mask',
    'Zetmar Maski — jasność i kolor': 'Zetmar Maski — luminosity and color',
    'Anuluj': 'Cancel',
    'Podgląd maski': 'Mask preview',
    'Czarno-biała maska': 'Black and white mask',
    'Czerwona nakładka — obszar wybrany': 'Red overlay — selected area',
    'Oryginalne zdjęcie': 'Original image',
    'Białe obszary maski przepuszczają korektę, czarne ją ukrywają.':
        'White mask areas let the adjustment through, black areas hide it.',
    '1. Zakres jasności': '1. Luminosity range',
    'Własne ustawienia': 'Custom settings',
    'Histogram jasności podglądu; czerwona linia pokazuje siłę maski.':
        'Preview luminosity histogram; the red line shows mask strength.',
    'Pobierz zakres ze zdjęcia': 'Pick range from image',
    'Stopień maski klasycznej': 'Classic mask degree',
    '2. Maska koloru (opcjonalnie)': '2. Color mask (optional)',
    'Włącz maskę koloru (część wspólna)': 'Enable color mask (intersection)',
    'Odcień porównuje sam kolor niezależnie od jasności i pomija szarości; dobry dla nieba i skóry.':
        'Hue compares the color itself regardless of brightness and skips greys; good for sky and skin.',
    'Kolor maski': 'Mask color',
    'Pobierz ze zdjęcia': 'Pick from image',
    'Tolerancja koloru': 'Color tolerance',
    'Łagodność koloru': 'Color softness',
    '3. Dopracowanie maski': '3. Refine mask',
    'Kontrast maski': 'Mask contrast',
    'Rozmycie maski (px)': 'Mask blur (px)',
    'Odwróć maskę': 'Invert mask',
    '4. Źródło i wynik': '4. Source and output',
    'Widoczny obraz liczy maskę z połączonego widoku wszystkich warstw zamiast z jednej warstwy.':
        'Visible image computes the mask from the merged view of all layers instead of one layer.',
    'Ogranicz do bieżącego zaznaczenia': 'Limit to current selection',
    'Brak zaznaczenia oznacza całą warstwę. Odwrócenie maski odbywa się przed ograniczeniem do zaznaczenia.':
        'No selection means the whole layer. Inversion happens before the selection limit.',
    'Nowa warstwa to kopia zdjęcia z maską. Istniejąca maska kopii jest mnożona przez nową. '
    'Maska aktywnej warstwy wymaga warstwy bez maski.':
        'New layer is a masked copy of the image. An existing mask on the copy is multiplied by the new one. '
        'Active layer mask requires a layer without a mask.',
    'Nazwa wyniku': 'Output name',
    'Maska jest przeliczana w miejscu; poprzedni stan przywrócisz przez Cofnij.':
        'The mask is recomputed in place; use Undo to restore the previous state.',
    'Na nowej warstwie użyj np. Ekspozycji lub Krzywych.': 'Use e.g. Exposure or Curves on the new layer.',
    'Wczytaj preset…': 'Load preset…',
    'Zapisz preset…': 'Save preset…',
    'Widoczny obraz': 'Visible image',
    'Źródło: {name}\nPodgląd {w} × {h} px · wynik w pełnej rozdzielczości':
        'Source: {name}\nPreview {w} × {h} px · result at full resolution',
    'Średnie pokrycie maski: {value}%': 'Average mask coverage: {value}%',
    'Kliknij kolor na zdjęciu w podglądzie.': 'Click a color on the image in the preview.',
    'Kliknij na zdjęciu obszar, którego jasność ma objąć maska.':
        'Click the image area whose brightness the mask should cover.',
    'Zastosuj zmiany': 'Apply changes',
    'Utwórz maskę': 'Create mask',
    'Zapisz preset': 'Save preset',
    'Wczytaj preset': 'Load preset',
    'Zapisz': 'Save',
    'Wczytaj': 'Load',
    'Presety masek (*.json)': 'Mask presets (*.json)',
    'Obliczanie maski w pełnej rozdzielczości…': 'Computing the full-resolution mask…',
    'Zakres (suwaki)': 'Range (sliders)',
    'Klasyczne światła': 'Classic lights',
    'Klasyczne cienie': 'Classic shadows',
    'Klasyczne półtony': 'Classic midtones',
    'Odległość RGB': 'RGB distance',
    'Odcień (HSV)': 'Hue (HSV)',
    'Aktywna warstwa': 'Active layer',
    'Nowa warstwa z maską': 'New layer with mask',
    'Maska aktywnej warstwy': 'Active layer mask',
    'Kanał': 'Channel',
    'Zaznaczenie': 'Selection',
    'Początek zakresu': 'Range start',
    'Koniec zakresu': 'Range end',
    'Łagodność przejścia': 'Transition softness',
    'Czerwony': 'Red',
    'Zielony': 'Green',
    'Niebieski': 'Blue',
    'Ogranicz do koloru': 'Limit to color',
    'Ogranicz do zaznaczenia': 'Limit to selection',
    'Krzywa jasności': 'Luminosity curve',
    'Sposób porównania koloru': 'Color comparison',
    'Źródło pikseli': 'Pixel source',
    'Światła': 'Highlights',
    'Jasne światła': 'Bright highlights',
    'Najjaśniejsze światła': 'Brightest highlights',
    'Cienie': 'Shadows',
    'Głębokie cienie': 'Deep shadows',
    'Najgłębsze cienie': 'Deepest shadows',
    'Półtony': 'Midtones',
    'Wszystkie tony / tylko kolor': 'All tones / color only',
}


def language():
    forced = os.environ.get('ZETMAR_MASKI_LANG', '').lower()
    if forced in ('pl', 'en'):
        return forced
    for var in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        value = os.environ.get(var, '')
        if value:
            first = value.split(':')[0].lower()
            return 'pl' if first.startswith('pl') else 'en'
    try:
        system = (locale.getlocale()[0] or '').lower()
    except ValueError:
        system = ''
    return 'pl' if system.startswith(('pl', 'polish')) else 'en'


def _(text):
    return text if language() == 'pl' else EN.get(text, text)
