# Zmiany

## 1.1.0 — 29.11.2026

### Nowe funkcje
- **Edytuj maskę Zetmar…** — ponowna edycja maski lub kanału z zapisanych ustawień (nowa procedura
  `python-fu-zetmar-maski-edit`); źródło odnajdywane po tattoo warstwy, także po ponownym otwarciu XCF.
- **Pobierz zakres ze zdjęcia** — pipeta ustawiająca zakres jasności wokół klikniętego miejsca.
- **Histogram** jasności podglądu z krzywą siły maski.
- **Maski klasyczne**: światła, cienie i półtony stopnia 1–5.
- **Maska koloru według odcienia (HSV)**, niezależna od jasności i pomijająca szarości.
- **Źródło: widoczny obraz** — maska z połączonego widoku wszystkich warstw.
- **Kontrast i rozmycie maski** (rozmycie gaussowskie GEGL, 0–100 px).
- **Anulowanie** obliczeń w oknie postępu, bez zmian w obrazie.
- **Interfejs angielski** według języka GIMP-a (`ZETMAR_MASKI_LANG` wymusza język).

### Poprawki
- Silnik około 3× szybszy dla samej jasności i około 1,7× z kolorem: dane 16-bit z GEGL, pętle w C przez `map()`.
- Podgląd: tło nakładki liczone raz, renderowanie bez pętli w Pythonie; rozmiar dopasowany do ekranu.
- Ręczna zmiana suwaka resetuje nazwę presetu na „Własne ustawienia”.
- Wczytany preset z maską koloru rozwija sekcję koloru.
- Nieznane pola i błędny JSON w presecie dają czytelny komunikat zamiast `TypeError`.
- Warstwa całkowicie poza obrazem jest odrzucana z komunikatem zamiast pustego kanału.
- Wynik *Zaznaczenie* nie zapisuje zbędnych metadanych.
- Brak sygnałów GTK po zamknięciu okna (wcześniejszy możliwy render na zniszczonych widżetach).
- Instalator: sprząta katalog tymczasowy po błędzie, zostawia 3 ostatnie kopie, czytelny komunikat
  przy braku profilu, lista wymaganych plików zamiast liczby.
- `test.ps1` i `tests\run-ui.ps1` wykrywają `gimp-console-3*.exe` zamiast wpisanego 3.2.
- Numer wersji w jednym miejscu (`VERSION` w `zm_core.py`), czytany przez instalator i build.

### Zgodność
- Presety 1.0 wczytują się bez zmian. Maski 1.0 nie mają tattoo źródła: edycja maski warstwy działa
  (źródłem jest jej warstwa), kanały z 1.0 wymagają utworzenia na nowo.
- Wartość dokładnie na granicy zakresu może wypaść o 1/65535 inaczej niż w 1.0 (kwantyzacja 16-bit).
