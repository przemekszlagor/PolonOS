# PolonOS 1.4-KDE

**PolonOS** to polski, prosty w obsłudze i szybki system operacyjny dla każdego — oparty na stabilnych fundamentach Debiana (Testing/Trixie) oraz nowoczesnym pulpicie **KDE Plasma 6**. Został przygotowany tak, aby od pierwszego uruchomienia wszystko działało płynnie i bez potrzeby wpisywania komend w terminalu.

📄 **[Pobierz broszurę PDF: Co nowego w PolonOS 1.4-KDE?](https://github.com/przemekszlagor/PolonOS/raw/main/PolonOS-1.4-Informacje-o-zmianach.pdf)**

---

## Pobieranie nowego obrazu systemu (ISO — PolonOS 1.4-KDE)

Dla nowych instalacji (na komputerze, laptopie lub maszynie wirtualnej):

* **[SourceForge — pobierz PolonOS 1.4-KDE (.iso)](https://sourceforge.net/projects/polonos/files/latest/download)**
* **[GitHub Releases (v1.4) — paczka aktualizacyjna, broszura PDF i pliki .deb](https://github.com/przemekszlagor/PolonOS/releases/tag/v1.4)**

> **Wskazówka:** Plik ISO nagrasz najprościej na pendrive za pomocą **Ventoy** (wystarczy skopiować plik ISO na pendrive), **BalenaEtcher** lub **Rufus**.

### Weryfikacja integralności obrazu ISO (`polonos-1.4-amd64.iso`)

Przed nagraniem obrazu na pendrive możesz sprawdzić, czy plik pobrał się poprawnie:

* **Suma kontrolna SHA256:** `ca2ac4644ec1701ff46eeede81d75039050b9a0d9adea21f8a5d7b0d8c021489`
* **Suma kontrolna MD5:** `b5f1a313d2d4da23c40d82b604529cd4`

---

## Jak zaktualizować system z PolonOS 1.0, 1.1, 1.2 lub 1.3 do wersji 1.4?

Nie musisz instalować systemu od nowa! Twoje dokumenty, zdjęcia i ustawienia zostaną na miejscu:

1. **Zrób kopię zapasową (zalecane):** Otwórz program **Timeshift** z Menu Start i utwórz jedną migawkę systemu — w razie potrzeby wrócisz do niej w minutę.
2. **Zainstaluj lub zaktualizuj program PolonOS Aplikacje (v1.4.2):**
   - Pobierz plik **[polonos-aplikacje.deb](https://github.com/przemekszlagor/PolonOS/raw/main/polonos-aplikacje/polonos-aplikacje.deb)** i zainstaluj go dwuklikiem (lub w terminalu: `sudo apt install ./polonos-aplikacje.deb`).
   - Jeśli masz już zainstalowany **PolonOS Aplikacje**, uruchom go i zaktualizuj sam program, jeśli pojawi się taka informacja.
3. **Zaktualizuj cały system do PolonOS 1.4:**
   - Otwórz **PolonOS Aplikacje** → przejdź do zakładki **Aktualizacja PolonOS** (lub **Aktualizacje**).
   - Kliknij przycisk **„Aktualizuj do PolonOS 1.4-KDE”** i wpisz swoje hasło.
4. **Uruchom ponownie komputer** po zakończeniu aktualizacji — gotowe!

---

## Autorskie aplikacje PolonOS (pliki `.deb` do pobrania)

Wszystkie poniższe programy są już wbudowane w **PolonOS 1.4**, ale możesz je też pobrać osobno:

| Aplikacja | Do czego służy? | Pobieranie (`.deb`) |
| :--- | :--- | :--- |
| **PolonOS Aplikacje (`1.4.2`)** | Prosty polski sklep z programami (APT, Flatpak, AppImage), instalator plików `.deb` oraz centrum aktualizacji systemu | [polonos-aplikacje.deb](https://github.com/przemekszlagor/PolonOS/raw/main/polonos-aplikacje/polonos-aplikacje.deb) |
| **PolonOS Opiekun (`1.0`)** | Kontrola rodzicielska — limity czasu przy komputerze i bezpieczny internet dla dzieci (5× lżejsza w wersji 1.4) | [polonos-opiekun.deb](https://github.com/przemekszlagor/PolonOS/raw/main/polonos-opiekun/polonos-opiekun.deb) |
| **PolonOS Kalendarz (`1.4.0`)** | Przejrzysty kalendarz na pulpit z synchronizacją Kalendarza Google i przypomnieniami obok zegara | [polonos-kalendarz.deb](https://github.com/przemekszlagor/PolonOS/raw/main/polonos-kalendarz/polonos-kalendarz.deb) |
| **PolonOS Net Monitor (`1.4.0`)** | Prosty podgląd prędkości internetu (pobieranie/wysyłanie) oraz adresu IP w czasie rzeczywistym | [polonosnetmonitor.deb](https://github.com/przemekszlagor/PolonOS/raw/main/polonos-net-monitor/polonosnetmonitor.deb) |

---

## Najważniejsze nowości w PolonOS 1.4

* **PolonOS Aplikacje zamiast KDE Discover:** Koniec z wolnym sklepem Discover. Teraz instalacja programów, aktualizacja pakietów i przejście na nowe wersje PolonOS odbywają się w jednym, prostym oknie po polsku.
* **Znacznie szybsze uruchamianie (nawet o ponad 40% szybciej):** Odchudzony plik rozruchowy (`zstd`), 10× lżejsze tło menu startowego GRUB, usunięcie zbędnego czekania na sieć podczas startu oraz prostsze menu GRUB (maks. 3 czytelne pozycje + wykrywanie Windowsa).
* **PolonOS Opiekun w standardzie (5× mniejsze zużycie procesora):** Wbudowana kontrola rodzicielska została zoptymalizowana tak, aby nie spowalniać internetu, filmów w YouTube ani konta rodzica.
* **Pełna wydajność i płynna grafika:** Domyślny profil zasilania *Zrównoważony*, sprzętowe przyspieszanie filmów i grafiki na komputerach Intel/AMD, pamięć **zRAM** oraz bezpieczny asystent sterowników **NVIDIA** (w tym kart RTX).
* **Gotowe narzędzia od pierwszego uruchomienia:** Zrzuty ekranu (**Spectacle**), pełna obsługa archiwów (**ZIP, RAR, 7z**), obsługa aplikacji **Flatpak / Flathub** i **AppImage** (z programem **Przerzutka / Gear Lever** w katalogu), nowe menedżery plików (**Double Commander**, **Krusader**, **Midnight Commander**) oraz gwiazdki (`*`) przy wpisywaniu hasła w terminalu.
* **Poprawki pulpitu KDE i laptopów:** Własne motywy i ikony w KDE zostają już na stałe po ponownym logowaniu, usypianie po zamknięciu pokrywy laptopa działa poprawnie, a instalacja bez problemu przechodzi z **Ventoy**, na starszych komputerach **BIOS**, płytach **UEFI** oraz w **VirtualBox**.

Pełną listę zmian znajdziesz w pliku **[CHANGELOG.md](CHANGELOG.md)**.

---

## Wymagania systemowe

| Komponent | Minimum | Zalecane |
| :--- | :--- | :--- |
| **Procesor** | Dwurdzeniowy 2.0 GHz (64-bit) | Czterordzeniowy 2.5 GHz lub lepszy |
| **Pamięć RAM** | 4 GB RAM (wspierane przez zRAM) | 8 GB RAM lub więcej |
| **Miejsce na dysku** | 25 GB wolnego miejsca | 50 GB (dysk SSD) |
| **Karta graficzna** | Zintegrowana (Intel / AMD) | Dedykowana NVIDIA / AMD |

---

## Pomoc i zgłaszanie pomysłów

Masz pytanie, pomysł na nową funkcję albo zauważyłeś błąd? Napisz w zakładce **[Issues](https://github.com/przemekszlagor/PolonOS/issues)** lub odwiedź **[polonos.org](https://polonos.org)**.
