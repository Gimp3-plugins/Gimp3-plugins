# Zetmar Maski 1.1.0 — wtyczka do GIMP 3

Tworzenie i ponowna edycja masek jasności i koloru z podglądem, bez zmieniania pikseli zdjęcia.
Interfejs po polsku lub po angielsku (według języka GIMP-a). Działa offline, bez kont, kluczy API,
NumPy i dodatkowych pakietów.

[English](README.en.md) · [Pobierz wersję 1.1.0](https://github.com/Gimp3-plugins/Gimp3-plugins/releases/tag/zetmar-maski-v1.1.0) ·
[Zmiany](CHANGELOG.md)

![Zetmar Maski 1.1 — czerwona nakładka maski głębokich cieni, histogram i suwaki zakresu](docs/screenshot.png)

Gotową paczkę **zetmar-maski-1.1.0-windows.zip** pobierz z powyższego wydania, rozpakuj i uruchom instalator
opisany poniżej. Przed uruchomieniem porównaj sumę paczki z `SHA256SUMS.txt` z wydania
(`Get-FileHash .\zetmar-maski-1.1.0-windows.zip`). Paczkę ze źródeł tworzy `.\build.ps1` (katalog `dist`).

## Instalacja na Windows

1. Uruchom raz GIMP 3, aby utworzył profil, i zamknij go.
2. Otwórz PowerShell w tym katalogu i uruchom:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

3. Uruchom GIMP. Otwórz zdjęcie RGB i zaznacz jedną warstwę zdjęcia.
4. Wybierz **Filtry → Zetmar → Maski jasności i koloru…**.

Instalator wykrywa najnowszy profil `3.N` w `%APPDATA%\GIMP`.
Sprawdzenie bez zmian: `install.ps1 -CheckOnly`; wybór profilu: `-ProfileDirectory C:\sciezka\profilu`.
Poprzednia instalacja trafia do `zetmar-maski-backups` w profilu; zostają 3 ostatnie kopie (`-KeepBackups N`).
Nie wymaga administratora.

Ręcznie: skopiuj `plug-ins\zetmar-maski` (pięć plików `.py`) do katalogu wtyczek użytkownika, tak aby powstał
`%APPDATA%\GIMP\3.2\plug-ins\zetmar-maski\zetmar-maski.py`.
Rzeczywistą ścieżkę znajdziesz w Preferencjach GIMP-a → Foldery → Wtyczki.
Odinstalowanie: przy zamkniętym GIMP-ie usuń wyłącznie folder `zetmar-maski` z `plug-ins`.

## Jak pracować

1. **Zakres jasności.** Wybierz preset **Światła**, **Cienie** albo **Półtony** (są też węższe zakresy)
   albo kliknij **Pobierz zakres ze zdjęcia** i wskaż w podglądzie obszar, którego jasność ma objąć maska.
   Początek i koniec zakresu oraz łagodność przejścia podane są w procentach. Ręczna zmiana suwaka
   przełącza listę presetów na „Własne ustawienia”.
   Histogram pod listą pokazuje rozkład jasności podglądu, a czerwona linia — siłę maski.
2. **Krzywa jasności.** Oprócz zakresu dostępne są maski klasyczne znane z Photoshopa:
   **Klasyczne światła** (jasność^N), **Klasyczne cienie** ((1 − jasność)^N) i **Klasyczne półtony**
   ((4·jasność·(1 − jasność))^N). Stopień 1–5 zawęża maskę.
3. **Maska koloru (opcjonalnie).** Włącz ją, kliknij **Pobierz ze zdjęcia** i wskaż kolor.
   *Odległość RGB* porównuje kolor razem z jasnością; *Odcień (HSV)* porównuje sam odcień, niezależnie
   od jasności, i pomija szarości — dobry dla nieba, roślinności i skóry. Tolerancja poszerza zakres,
   łagodność wygładza przejście. Jasność i kolor łączone są jako część wspólna (iloczyn masek).
4. **Dopracowanie maski.** *Kontrast* utwardza przejścia, *Rozmycie* (0–100 px, gaussowskie) je zmiękcza.
5. **Źródło i wynik.** *Aktywna warstwa* liczy maskę z pikseli tej warstwy, *Widoczny obraz* — z połączonego
   widoku wszystkich warstw. Wybierz wynik i kliknij **Utwórz maskę**. Długie obliczenia pokazują okno
   postępu z przyciskiem **Anuluj**; anulowanie nie zmienia obrazu.

Podgląd dopasowuje się do wysokości ekranu (240–640 px). Na niższym ekranie użyj paska przewijania panelu.

### Ponowna edycja

Zaznacz warstwę z maską utworzoną przez wtyczkę (albo sam jej kanał) i wybierz
**Filtry → Zetmar → Edytuj maskę Zetmar…**. Panel otworzy się z zapisanymi ustawieniami, a **Zastosuj zmiany**
przeliczy maskę w miejscu, jako jeden krok cofania. Warstwa źródłowa jest odnajdywana po jej identyfikatorze
(tattoo), także po zapisie i ponownym otwarciu XCF. Wynik typu *Zaznaczenie* nie przechowuje ustawień,
więc nie da się go edytować.

### Rodzaje wyniku

| Wynik | Zachowanie |
|---|---|
| Nowa warstwa z maską | Kopiuje aktywną warstwę i dodaje maskę. Na kopii możesz użyć Ekspozycji, Krzywych lub innych korekt. Jeśli źródło ma maskę, maska kopii jest mnożona przez nową. |
| Maska aktywnej warstwy | Dodaje maskę do aktywnej warstwy. Odmawia zastąpienia istniejącej maski. |
| Kanał | Dodaje ukryty kanał wielkości obrazu, z uwzględnieniem położenia warstwy. Warstwa całkowicie poza obrazem jest odrzucana z komunikatem. |
| Zaznaczenie | Zastępuje bieżące zaznaczenie obliczoną maską. Nie pozostawia pomocniczego kanału. |

Wynik zapisuje się normalnie w XCF. Wszystkie zmiany w obrazie są objęte jedną grupą cofania.
Kolejność operacji: krzywa jasności × kolor → odwrócenie → kontrast → rozmycie → ograniczenie do zaznaczenia.
Brak zaznaczenia oznacza całą warstwę. Całkowicie przezroczyste piksele zawsze dostają maskę 0 (także po rozmyciu);
częściowa przezroczystość pozostaje w warstwie i nie jest mnożona drugi raz w masce.

**Zapisz preset / Wczytaj preset** przenosi ustawienia maski przez plik JSON. Preset nie zawiera zdjęcia,
zaznaczenia, nazwy ani wyboru miejsca zapisu. Presety z wersji 1.0 wczytują się bez zmian;
nieznane pola są odrzucane z czytelnym komunikatem.

## Kolor i precyzja

- Obsługiwane obrazy RGB 8/16/32-bitowe; obraz nie jest konwertowany do niższej precyzji.
- Piksele do obliczeń są pobierane z GEGL jako R'G'B'A 16-bit (65 536 poziomów na kanał).
  Jasność to luma z wagami 0,2126 / 0,7152 / 0,0722 na wartościach percepcyjnych.
- Maska koloru *Odległość RGB* używa odległości w R'G'B'; *Odcień (HSV)* używa siatki 64 poziomów na kanał.
  To nie jest rozpoznawanie obiektów.
- Podgląd jest pomniejszony; nie zastępuje oceny pełnej maski, szczególnie na drobnych krawędziach.
  Rozmycie w podglądzie jest przeskalowane proporcjonalnie.
- Maska źródłowa i efekty warstwy nie są wypalane w danych źródła *Aktywna warstwa*. Nakładka podglądu
  nie symuluje całej kompozycji.
- Wartości HDR powyżej 1 oraz ujemne są ograniczane tylko na potrzeby obliczenia maski; zdjęcie pozostaje bez zmian.
- Wydajność (czysty Python, pętle w C przez `map()`): około 5 s dla 24 MP przy samej jasności
  i około 15 s z maską koloru; pomiar syntetyczny, na zdjęciach może być szybciej.
- Maska jest statyczna: po zmianie zdjęcia źródłowego użyj **Edytuj maskę Zetmar…**.
- Sprawdzono Windows i GIMP **3.2.8**. API docelowe: GIMP 3.0+. Linux/macOS nie były testowane;
  przy instalacji ręcznej na tych systemach plik startowy musi być wykonywalny.
- Język: polski, gdy GIMP działa po polsku, w przeciwnym razie angielski. Wymuszenie: zmienna środowiskowa
  `ZETMAR_MASKI_LANG=pl` lub `en`.

## Wywołanie ze skryptu

```python
proc = Gimp.get_pdb().lookup_procedure('python-fu-zetmar-maski')
cfg = proc.create_config()
cfg.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
cfg.set_property('image', image)
cfg.set_core_object_array('drawables', [layer])
cfg.set_property('tone', 'lights')
cfg.set_property('degree', 2)
cfg.set_property('output', 'channel')
result = proc.run(cfg)
```

| Argument | Wartości |
|---|---|
| `low`, `high`, `feather` | 0–1, `low <= high` (dla `tone = range`) |
| `tone` | `range`, `lights`, `shadows`, `midtones`; `degree` 1–5 |
| `color-enabled`, `red`, `green`, `blue`, `tolerance`, `color-softness` | logiczne / 0–1 |
| `color-space` | `rgb`, `hue` |
| `invert`, `selection` | logiczne |
| `contrast` | 0–1; `blur` 0–100 px |
| `source` | `layer`, `visible` |
| `output` | `new-layer`, `layer-mask`, `channel`, `selection` |
| `name` | nazwa warstwy lub kanału |

`python-fu-zetmar-maski-edit` przyjmuje te same argumenty ustawień (bez `output` i `name`) dla zaznaczonej
warstwy z maską Zetmar albo kanału. Bez okna używa przekazanych argumentów, a nie zapisanych ustawień.

## Weryfikacja i budowanie

```powershell
.\test.ps1
.\build.ps1
```

`test.ps1` używa Pythona i `gimp-console-3*.exe` z `%LOCALAPPDATA%\Programs\GIMP 3\bin` (zmiana: `-GimpBin`).
Uruchamia testy jednostkowe, integracyjne w GIMP-ie i automatyczny test panelu GTK (`-SkipUi`, aby go pominąć).
Testy GIMP działają w osobnym profilu `work\test-profile-headless` i na sztucznych obrazach.
Raporty: `work\integration.json`, `work\ui-auto.json`. Ręczny test interfejsu: `tests\run-ui.ps1`.
Przebieg i wyniki opisano w `VALIDATION.md`. Paczka dystrybucyjna powstaje w `dist`.

## Pliki

- `zm_core.py`: obliczenia, presety, walidacja i numer wersji, bez zależności od GIMP-a.
- `zm_gimp.py`: bufory GEGL, maski, kanały, zaznaczenia, rozmycie, edycja i grupa cofania.
- `zm_ui.py`: okno GTK 3, podgląd, histogram i okno postępu.
- `zm_i18n.py`: tłumaczenie angielskie.
- `zetmar-maski.py`: rejestracja procedur i argumentów GIMP 3.

Licencja MIT — zobacz `LICENSE`. Autor: Marek Zettel.

Dokumentacja API wykorzystana przy implementacji:
[Python plug-ins](https://developer.gimp.org/resource/writing-a-plug-in/tutorial-python/),
[Drawable.get_buffer](https://developer.gimp.org/api/3.0/libgimp/method.Drawable.get_buffer.html),
[Channel](https://developer.gimp.org/api/3.0/libgimp/class.Channel.html).
