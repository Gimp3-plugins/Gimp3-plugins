# GIMP Prosty

[English](README.en.md) · **Polski**

Uproszczony, odwracalny układ interfejsu i panel codziennych czynności dla **GIMP 3** na Windows. Dla osób, które chcą
po prostu poprawić zdjęcie: zmniejszyć, przyciąć, obrócić, rozjaśnić i zapisać – bez szukania funkcji w menu.
Sprawdzone z GIMP 3.2.8.

![GIMP Prosty – panel obok uproszczonego okna GIMP-a](docs/screenshot.png)

## Pobieranie i instalacja

1. Zainstaluj GIMP 3 (dla bieżącego użytkownika albo dla wszystkich – oba warianty są wykrywane).
2. Uruchom GIMP-a raz i zamknij go (wtedy kopia zapasowa obejmie Twój dotychczasowy układ).
3. Pobierz **gimp-prosty-1.1.0-windows.zip** z [wydania](https://github.com/Gimp3-plugins/Gimp3-plugins/releases/tag/gimp-prosty-v1.1.0), rozpakuj
   i uruchom **Zainstaluj prosty interfejs.cmd**.
4. Uruchom GIMP-a – panel otworzy się sam.

Instalator działa tylko przy zamkniętym GIMP-ie i zmienia wyłącznie profil bieżącego użytkownika
(`%APPDATA%\GIMP\3.x`), nie pliki programu. Nietypową lokalizację GIMP-a wskażesz zmienną `GIMP_PROSTY_BIN`
(katalog `bin`), a inny profil zmienną `GIMP3_DIRECTORY`.

## Co się zmienia w GIMP-ie

- Siedemnaście podstawowych narzędzi: przesuwanie, zaznaczanie prostokątne, eliptyczne, odręczne i rozmyte (różdżka),
  kadrowanie, przekształcanie ujednolicone (obrót, skala), wypełnianie kubełkiem, gradient, pędzel, ołówek, gumka,
  klonowanie, łatka, tekst, pipeta i powiększanie. Pozostałe są w menu **Narzędzia**, panele w menu **Okna**.
- Zestaw narzędzi zmienisz w panelu: **Wybierz narzędzia przybornika…**. Twoje zmiany układu są zapamiętywane przy
  przełączaniu trybów i ponownej instalacji.
- Większe ikony i tekst. Po lewej opcje narzędzia i historia cofania, po prawej warstwy. Tab ukrywa/pokazuje boczne
  panele.

## Panel „Narzędzia → GIMP Prosty…”

Osobne, niemodalne okno (publiczne API GIMP-a nie pozwala wtyczce zastąpić głównego okna). Otwiera się samo przy każdym
starcie GIMP-a, niezależnie od sposobu uruchomienia, gdy pojawi się główne okno. Wyłączysz to polem „Otwieraj ten panel
przy starcie GIMP-a” w sekcji Interfejs; wtedy panel otworzysz z menu **Narzędzia → GIMP Prosty…** (ostatnia pozycja).
Drugie kliknięcie w menu nie otwiera kolejnego panelu, tylko wysuwa istniejący.

- **Obrazy** – otwieranie plików; zdjęcia z telefonu są obracane zgodnie z zapisaną orientacją. Lista obrazów
  odświeża się sama, wybrany obraz jest wypisany pogrubieniem, `*` oznacza niezapisane zmiany.
- **Obraz** – skalowanie z zachowaniem proporcji (dłuższy bok, szerokość, wysokość, procent, szybkie rozmiary), obrót
  o 90°, odbicie w poziomie i pionie, prostowanie o dowolny kąt (z przycięciem pustych rogów).
- **Kadrowanie** – jednym kliknięciem 1:1, 4:5, 3:2, 16:9 (wyśrodkowane), „Pionowo” zamienia boki; kadrowanie do
  zaznaczenia.
- **Kolory** – automatyczny kontrast, jasność i kontrast, czarno-białe, wyostrzanie, nasycenie i temperatura, rozmycie
  (na zaznaczonej warstwie).
- **Dodatki** – przezroczyste tło na podstawie zaznaczenia; znak wodny lub podpis (tekst albo logo; położenie, kolor,
  wielkość, krycie).
- **Zapis** – XCF; eksport PNG/JPG/WebP z suwakiem jakości; **Eksportuj do…** (Instagram, relacja, Facebook, e-mail,
  strona WWW). Można usunąć dane o lokalizacji i aparacie. Eksport korzysta z kopii obrazu.
- **Wiele zdjęć naraz** – „Przetwórz folder…”: zmniejszanie (nigdy powiększanie), format i jakość, nazwy według wzorca
  (`{name}`, `{n}`), znak wodny, usuwanie danych o lokalizacji. Oryginały się nie zmieniają, istniejące pliki nie są
  nadpisywane, można przerwać między plikami.
- **Interfejs** – przełączanie między prostym a pełnym układem, wybór narzędzi i przywracanie domyślnego układu
  GIMP-a. GIMP zmienia układ tylko wtedy, gdy jest zamknięty, więc panel pyta: **„Zamknij i uruchom ponownie”** albo
  **„Po zamknięciu GIMP-a”**. Zaplanowaną zmianę można anulować.

Każdą zmianę obrazu cofniesz przez Ctrl+Z w oknie GIMP-a. Błędy (np. brak zaznaczonej warstwy) są opisane w dolnej
linii panelu.

## Języki

Panel śledzi język GIMP-a; lista na górze zmienia język samego panelu bez restartu (86 wariantów z katalogów
`gimp30.mo` zainstalowanego GIMP-a). Większość napisów to oficjalne tłumaczenia GIMP-a. Kilka tekstów, których GIMP nie
ma, jest po polsku i angielsku; inne języki pokazują je po angielsku. Języki pisane od prawej do lewej przełączają
kierunek układu.

## Powrót do poprzedniego układu

Zamknij GIMP i uruchom **Przywróć poprzedni interfejs.cmd** (albo użyj przełącznika w panelu).

- Stan i kopie zapasowe leżą w profilu GIMP-a (`%APPDATA%\GIMP\3.x\gimp-prosty-data`), osobno dla każdej wersji.
  Pobrany folder można potem przenieść lub usunąć.
- `sessionrc` i `toolrc` wracają z kopii; pliki, których przed instalacją nie było, są usuwane.
- W `gimprc` cofane są tylko wpisy zmienione przez instalator.
- Gdy kopia zaginęła, użyj w panelu **Przywróć domyślny układ GIMP-a…** albo polecenia `python profile.py repair`.
  Obecne pliki trafiają najpierw do kopii.

`python profile.py status` pokazuje tryb, zaplanowaną zmianę, widoczne narzędzia i wykryte ścieżki.

## Dla programistów

| Plik | Rola |
|---|---|
| `gimp-prosty/gimp-prosty.py` | punkt wejścia wtyczki |
| `gimp-prosty/gp_panel.py`, `gp_dialogs.py` | panel i okna dialogowe (GTK 3) |
| `gimp-prosty/gp_ops.py`, `gp_features.py` | operacje na obrazach, eksport, przetwarzanie folderu |
| `gimp-prosty/gp_text.py`, `gp_win.py` | teksty i tłumaczenia; obsługa Windows |
| `gimp-prosty/gp_layout.py` (`profile.py`) | instalacja, przywracanie, naprawa, zaplanowane przełączanie |
| `launch.py`, `*.vbs`, `*.cmd` | uruchamianie dla użytkownika |
| `tests/test_layout.py` | testy jednostkowe instalatora (bez GIMP-a) |
| `smoke_test.py` + `run_batch.py` | testy integracyjne wewnątrz GIMP-a w profilu `test-profile` |
| `build_zip.py` | buduje paczkę ZIP z aktualnych źródeł |

```
python -m unittest discover -s tests
python run_batch.py smoke_test.py      # wynik: test-results.json
python build_zip.py
```

Wersja 1.1.0 przeszła 33 testy jednostkowe i 28 testów integracyjnych w GIMP 3.2.8 na Windows. Linux, macOS i GIMP 3.0
nie były testowane.

Licencja: [GNU GPL v3 lub nowsza](https://www.gnu.org/licenses/gpl-3.0.html). Tłumaczenia GIMP-a są odczytywane
z lokalnej instalacji i nie są dołączane do pakietu.
