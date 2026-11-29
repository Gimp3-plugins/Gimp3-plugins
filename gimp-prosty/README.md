# GIMP Prosty

[English](README.en.md) · **Polski**

Uproszczony, odwracalny układ interfejsu i panel codziennych czynności dla **GIMP 3** na Windows. Dla osób, które chcą
po prostu poprawić zdjęcie: zmniejszyć, przyciąć, obrócić, rozjaśnić i zapisać – bez szukania funkcji w menu.
Sprawdzone z GIMP 3.2.8.

![GIMP Prosty – panel obok uproszczonego okna GIMP-a](docs/screenshot.png)

## Pobieranie i instalacja

1. Zainstaluj GIMP 3 (dla bieżącego użytkownika albo dla wszystkich – oba warianty są wykrywane).
2. Uruchom GIMP-a raz i zamknij go (wtedy kopia zapasowa obejmie Twój dotychczasowy układ).
3. Pobierz **gimp-prosty-1.0.1-windows.zip** z [wydania](../../../releases/tag/gimp-prosty-v1.0.1), rozpakuj w stałym
   miejscu i uruchom **Zainstaluj prosty interfejs.cmd**.
4. Uruchom GIMP-a – panel otworzy się sam.

Instalator działa tylko przy zamkniętym GIMP-ie i zmienia wyłącznie profil bieżącego użytkownika
(`%APPDATA%\GIMP\3.x`), nie pliki programu. Nietypową lokalizację GIMP-a wskażesz zmienną `GIMP_PROSTY_BIN`
(katalog `bin`), a inny profil zmienną `GIMP3_DIRECTORY`.

## Co się zmienia w GIMP-ie

- Osiem widocznych narzędzi: przesuwanie, zaznaczenie prostokątne, kadrowanie, pędzel, gumka, tekst, powiększanie
  i pipeta. Pozostałe są w menu **Narzędzia**, panele w menu **Okna**.
- Większe ikony i tekst. Po lewej opcje narzędzia i historia cofania, po prawej warstwy. Tab ukrywa/pokazuje boczne
  panele.

## Panel „Narzędzia → GIMP Prosty…”

Osobne, niemodalne okno (publiczne API GIMP-a nie pozwala wtyczce zastąpić głównego okna). Otwiera się samo przy każdym
starcie GIMP-a, niezależnie od sposobu uruchomienia, gdy pojawi się główne okno. Wyłączysz to polem „Otwieraj ten panel
przy starcie GIMP-a” w sekcji Interfejs; wtedy panel otworzysz z menu **Narzędzia → GIMP Prosty…** (ostatnia pozycja).
Drugie kliknięcie w menu nie otwiera kolejnego panelu, tylko wysuwa istniejący.

- **Obrazy** – otwieranie plików; lista obrazów odświeża się sama. `*` oznacza niezapisane zmiany.
- **Obraz** – skalowanie z zachowaniem proporcji: dłuższy bok, szerokość, wysokość albo procent, szybkie rozmiary
  1920/1280/1080 px i 50 %, podgląd wyniku; obrót o 90°, odbicie.
- **Kadrowanie · Proporcje** – jednym kliknięciem 1:1, 4:5, 3:2, 16:9 (wyśrodkowane); „Pionowo” zamienia na 5:4, 2:3,
  9:16.
- **Kolory** – automatyczny kontrast, jasność i kontrast, czarno-białe, wyostrzanie (na zaznaczonej warstwie).
- **Zapis** – XCF oraz eksport PNG/JPG/WebP z suwakiem jakości. Domyślny folder i nazwa pochodzą z pliku źródłowego;
  eksport korzysta z kopii obrazu, więc projekt nie jest spłaszczany.
- **Wiele zdjęć naraz** – „Przetwórz folder…”: zmniejsza dłuższy bok (nigdy nie powiększa) i eksportuje wszystkie
  obrazy z folderu. Oryginały się nie zmieniają, istniejące pliki nie są nadpisywane, można przerwać w trakcie.
- **Interfejs** – przełączanie między prostym a pełnym układem GIMP-a. GIMP zmienia układ tylko wtedy, gdy jest zamknięty, więc panel pyta: **„Zamknij i uruchom ponownie”** (GIMP zamknie się – zapyta o niezapisane obrazy – i uruchomi się od razu z nowym układem) albo **„Po zamknięciu GIMP-a”** (zmiana nastąpi przy najbliższym zamknięciu). Zaplanowaną zmianę można anulować; anulowanie wymaga potwierdzenia.

Każdą zmianę obrazu cofniesz przez Ctrl+Z w oknie GIMP-a. Błędy (np. brak zaznaczonej warstwy) są opisane w dolnej
linii panelu.

## Języki

Panel śledzi język GIMP-a; lista na górze zmienia język samego panelu bez restartu (86 wariantów z katalogów
`gimp30.mo` zainstalowanego GIMP-a). Większość napisów to oficjalne tłumaczenia GIMP-a. Kilka tekstów, których GIMP nie
ma, jest po polsku i angielsku; inne języki pokazują je po angielsku. Języki pisane od prawej do lewej przełączają
kierunek układu.

## Powrót do poprzedniego układu

Zamknij GIMP i uruchom **Przywróć poprzedni interfejs.cmd** (albo użyj przełącznika w panelu).

- `sessionrc` i `toolrc` wracają z kopii w katalogu `backups`; pliki, których przed instalacją nie było, są usuwane.
- W `gimprc` cofane są tylko wpisy zmienione przez instalator; inne preferencje ustawione w międzyczasie zostają.
- Jeśli kopii brakuje, skrypt niczego nie zmienia i wyjaśnia dlaczego. Obrazy nigdy nie są zmieniane.

`python profile.py status` pokazuje aktualny tryb, zaplanowaną zmianę oraz wykryte ścieżki.

## Dla programistów

| Plik | Rola |
|---|---|
| `gimp-prosty/gimp-prosty.py` | wtyczka (GTK 3, libgimp 3): panel + procedura uruchamiana przy starcie GIMP-a |
| `profile.py` | instalacja, przywracanie, zaplanowane przełączanie, wykrywanie GIMP-a |
| `launch.py`, `*.vbs`, `*.cmd` | uruchamianie dla użytkownika |
| `tests/test_profile.py` | testy jednostkowe instalatora (bez GIMP-a) |
| `smoke_test.py` + `run_batch.py` | testy integracyjne wewnątrz GIMP-a w osobnym profilu `test-profile` |
| `build_zip.py` | buduje paczkę ZIP z aktualnych źródeł |

```
python -m unittest discover -s tests
python run_batch.py smoke_test.py      # wynik: test-results.json
python build_zip.py
```

Wersja 1.0.1 przeszła 24 testy jednostkowe i 18 testów integracyjnych w GIMP 3.2.8 na Windows, a także ręczną
weryfikację startu GIMP-a z panelem. Linux, macOS i GIMP 3.0 nie były testowane.

Licencja: **GNU GPL v3 lub nowsza** ([LICENSE](../LICENSE)). Tłumaczenia GIMP-a są odczytywane z lokalnej instalacji
i nie są dołączane do pakietu.
