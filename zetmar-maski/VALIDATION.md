# Weryfikacja Zetmar Maski 1.1.0

Data: 29.11.2026. System: Windows, GIMP 3.2.8, Python 3.14 dołączony do GIMP-a. Polecenie: `.\test.ps1`.

## Testy automatyczne

- **24/24 testów jednostkowych**: zakresy i łagodne przejścia, maski klasyczne, inwersja i zaznaczenie,
  maska koloru RGB (miękka i twarda) oraz według odcienia, kontrast, etap po rozmyciu, przezroczystość, HDR,
  NaN, histogram, walidacja ustawień, presety (w tym z wersji 1.0, nieznane pola, błędny JSON), metadane,
  szybkość podglądu oraz kompletność tłumaczenia angielskiego i przełączanie języka.
- **24/24 testów integracyjnych w prawdziwym GIMP-ie**: rejestracja obu procedur PDB, cztery rodzaje wyniku
  w precyzji 8-bit, 16-bit i 32-bit float, niezmienność pikseli i precyzji źródła, metadane wyniku,
  przesunięcie warstwy i zaznaczenia, odrzucenie warstwy poza obrazem, ochrona istniejącej maski i iloczyn masek,
  wywołanie PDB bez okna z walidacją argumentów, zgodność podglądu z pełną maską (także z rozmyciem,
  krzywą klasyczną i odcieniem), rozmycie, źródło „widoczny obraz”, ponowna edycja maski i kanału
  (także przez PDB i po przesunięciu warstwy poza obraz), anulowanie bez zmian w obrazie,
  wycofanie zmian po błędzie dla trzech rodzajów wyniku, zapis/odczyt XCF z edycją po ponownym wczytaniu.
- **12/12 automatycznych testów panelu GTK** (prawdziwe okno, sztuczny obraz 600 × 400 z przezroczystością):
  trzy widoki podglądu, reset nazwy presetu, tryb klasyczny, pipeta zakresu, pipeta koloru i tryb odcienia,
  rozwinięcie sekcji koloru po wczytaniu ustawień, przełączanie źródła, komunikat o błędnym zakresie,
  rysowanie histogramu, zatwierdzenie zapisujące konfigurację, tryb edycji po angielsku, anulowanie w oknie postępu.
  Bez ostrzeżeń `Gtk-CRITICAL`.
- Instalator: brak pozostałości katalogu tymczasowego, limit kopii zapasowych, czytelny błąd przy braku profilu.
- Ruff (reguły F): bez uwag. Wcześniej wykrył i pomógł usunąć błąd przesłonięcia funkcji `_` w `reedit`.
- Osobne profile w `work`, bez zmian w profilu użytkownika.

## Pomiar wydajności

Dane syntetyczne, 524 288 losowych pikseli, przeliczone na 24 MP: około 5 s (sama jasność),
około 15 s (maska koloru RGB lub odcienia). Wersja 1.0 w analogicznym pomiarze: około 15 s i około 25 s.

## Granice weryfikacji

- Nie uruchomiono wtyczki z menu w pełnym oknie GIMP-a. Ścieżka interaktywna `run` → panel → okno postępu
  jest pokryta testami jej części składowych, nie w całości.
- Nie testowano GIMP 3.0, Linux ani macOS ani ekranów HiDPI.
- Nie mierzono wydajności na prawdziwych zdjęciach z aparatu.
- Grupa cofania jest stosowana w API; nie wykonano ręcznego testu Ctrl+Z w głównym oknie GIMP-a.
- Test interfejsu w odizolowanym profilu wypisuje ostrzeżenie o braku `theme.css`; nie wpływa ono na działanie panelu.
