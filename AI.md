# 🤖 AI w CaloByte

> **AI pisze szybko. My pilnujemy, żeby pisało dobrze.**

W CaloByte sztuczna inteligencja gra dwie role. Jest **pomocnikiem zespołu**, który pisze z nami kod, testy i dokumentację. Jest też **częścią produktu**: zamienia zdanie „2 kromki chleba z polędwicą” na składniki, kalorie i makro.

W obu rolach trzymamy się jednej zasady: **AI proponuje, człowiek zatwierdza.**

## ⚡ W skrócie

| Obszar | Narzędzie | Co zrobiło AI | Co należało do nas |
|---|---|---|---|
| 🎨 Frontend | Claude Code | widoki, serwisy, testy | wybór technologii, zakres widoków, poprawki po review |
| 🥗 Przepisy i produkty | Claude Code | tabele, API, import danych, formularze | wybór źródeł danych, reguły edycji, zgoda na każdy etap |
| 📚 Wiki projektu | Claude Code i własny skill `/wiki` | opisy kodu, changelog, lista niejasności | zasady wiki, odpowiedzi na pytania |
| 💬 AI w aplikacji | Gemini | szacuje składniki posiłku, dobiera przepisy | granice tego, co modelowi wolno |
| ⚙️ Baza i CI/CD | _do uzupełnienia (Wojtek)_ | | |

## 🔄 Jak pracujemy z AI

```mermaid
flowchart LR
    A["🎯 Cel<br/>człowiek"] --> B["📝 Plan<br/>człowiek + AI"]
    B --> C["⌨️ Kod i testy<br/>AI"]
    C --> D["🧪 Lint, testy,<br/>przeglądarka"]
    D -->|coś nie gra| C
    D --> E["👀 Review"]
    E -->|uwagi| C
    E --> F["✅ Merge<br/>człowiek"]
```

Najwięcej dają nam dwa miejsca, w których strzałka wraca. Pierwszy wynik AI zwykle działa, ale dopiero sprawdzenie go w przeglądarce i review pokazują, czego brakuje.

Przy przepisach poszliśmy krok dalej: jeden agent AI pisał kod, a drugi, niezależny, go sprawdzał. Ostatnie słowo i tak należało do autora.

## 🛡️ Pasy bezpieczeństwa

AI bywa bardzo pewne siebie, także wtedy, gdy się myli. Dlatego ważne zasady zapisaliśmy w repozytorium, a część z nich sprawdza automat.

- **Wspólne reguły.** [CLAUDE.md](CLAUDE.md) mówi AI, jak działa projekt, jakich komend używać i czego nie wolno. Każdy, kto pracuje z Claude Code, startuje z tym samym kontekstem.
- **Pamięć projektu.** [Wiki](wiki/index.md) opisuje model danych, architekturę i decyzje. AI czyta ją, zanim zacznie zgadywać.
- **Pytanie zamiast zgadywania.** Czego nie rozstrzyga ani kod, ani wiki, trafia na [listę pytań do analityka](wiki/questions.md).
- **Strażnik wiki.** Zmiana w kodzie bez aktualizacji wiki nie przechodzi [kontroli w CI](.github/workflows/ci.yml). Claude Code dodatkowo [nie utworzy wtedy PR-a](.claude/hooks/wiki-before-pr.py).
- **Testy.** Każdy PR do `main` uruchamia lint i testy: ponad 100 funkcji testowych w backendzie i ponad 150 we frontendzie. Testy backendu działają na prawdziwym Postgresie i [odmawiają startu](backend/tests/conftest.py) na bazie spoza lokalnego komputera.

## 🍽️ AI w aplikacji

Modelem jest **Gemini** (`gemini-3.5-flash-lite`). Wybraliśmy szybkość: inne sprawdzone modele Flash na darmowym planie potrafiły odpowiadać ponad minutę, a ten układa cały dzień posiłków w około 8 sekund. Klucz API zna tylko backend.

### Od zdania do talerza

```mermaid
flowchart LR
    U["🗣️ Opis posiłku"] --> B["Backend"]
    B --> G["✨ Gemini<br/>szacuje składniki"]
    G --> V{"Poprawny<br/>format?"}
    V -->|nie| X["⚠️ Czytelny błąd"]
    V -->|tak| F["✏️ Formularz<br/>do poprawienia"]
    F --> S["💾 Zapis"]
```

1. Użytkownik opisuje posiłek własnymi słowami.
2. Gemini zwraca nazwę posiłku i składniki z wagą, kaloriami, białkiem, tłuszczem, węglowodanami i błonnikiem.
3. Backend sprawdza odpowiedź. Na przykład ujemna waga kończy się błędem, a nie wpisem w bazie.
4. Wynik **tylko wypełnia formularz**. Nic się nie zapisze, dopóki użytkownik tego nie zatwierdzi.

Wartości są szacunkiem modelu, dlatego każdą można poprawić. Sumy posiłku liczy już backend, nie AI.

Kod: [parser.py](backend/calobyte/meals/parser.py)

### Czat, który zna naszą książkę kucharską

Asystent odpowiada na pytania o dietę, a gdy ktoś prosi o przepis, przeszukuje **naszą bazę**. Model wybiera tylko identyfikator przepisu. Kalorie i makro na karcie przepisu dokłada backend prosto z bazy, więc **model nie może ich wymyślić**. Przepis, którego w bazie nie ma, po prostu się nie pokaże. Na ogólne pytania, np. ile białka ma jajko, model odpowiada z własnej wiedzy.

Asystent ma też granice: nie proponuje diet poniżej 1200 kcal dziennie, nie udziela porad medycznych, a przy chorobach i ciąży odsyła do specjalisty.

Kod: [service.py](backend/calobyte/chat/service.py), [recipe_search.py](backend/calobyte/chat/recipe_search.py)

## 📓 Dziennik pokładowy

Projekt rośnie, a dziennik razem z nim. Nowy wpis dodajemy na górze po każdym większym kroku: co się wydarzyło, co wniósł człowiek, co AI i co trzeba było poprawić.

Kod w dużej części pisze AI. Nasza praca to decydować, **co** ma powstać, **jak** ma być zbudowane i **kiedy** jest wystarczająco dobre.

<!--
Wzór wpisu:

### LOG 015 · RRRR-MM-DD · Tytuł
Dwa, trzy zdania: co budowaliśmy i co nas zaskoczyło.
- 👤 **Imię:** decyzje, poprawki, własny kod
- 🤖 **AI:** co wygenerowało
- 🏗️ **Architektura:** ważna decyzja i dlaczego
- 🔧 **Poprawki:** co było źle i co zmieniliśmy, także po review
- 🔗 PR
-->

### LOG 016 · 2026-12-12 · Plan na kolejne dni

Historia pokazywała tylko to, co już zjedzone. Doszedł plan na najbliższy tydzień: każdy dzień z zaplanowanymi posiłkami, sumą kalorii względem celu i linkiem do zaplanowania kolejnego.

- 👤 **Konrad:** wybór zadania, przegląd zmian
- 🤖 **AI:** propozycja, żeby zaplanowany posiłek był zwykłym posiłkiem z przyszłą datą (bez zmian w bazie), pomoc przy implementacji, testach i sprawdzeniu widoku na zrzutach ekranu
- 🏗️ **Architektura:** logika planu w `core/planning.ts`; „Dodaj posiłek” przyjmuje datę w adresie (`?date=`) i po zapisie planu wraca do Historii
- 🔧 **Poprawki:** przyszłe dni nie trafiają już do listy minionych dni
- 🔗 [#50](https://github.com/wlabedz/CaloByte/pull/50)

### LOG 014 · 2026-12-12 · Porządki w backendzie

Backend był jednym katalogiem pełnym plików. Podzieliliśmy go według funkcji, poprawiliśmy kilka błędów i spisaliśmy zasady, których pilnuje CI.

- 👤 **Piotr:** zauważył bałagan w plikach i zdecydował o podziale, zlecił code review osobnemu agentowi, poprosił o dobre praktyki i o zasady, które obowiązują ludzi i AI
- 🤖 **AI:** propozycja układu, przeniesienie kodu, poprawki, testy i dokumentacja; dwa code review zrobili osobni agenci
- 🏗️ **Architektura:** osobne pakiety na użytkowników, katalog, posiłki i czat. Zasady są w [AGENTS.md](backend/AGENTS.md), a większości pilnują testy. Z CQRS zrezygnowaliśmy, bo przy tej skali to tylko więcej kodu
- 🔧 **Poprawki:** produkt zmienia tylko właściciel, czat wymaga logowania, błędne wartości dają czytelny błąd zamiast awarii. Review wykazało też, że zapis przepisu wysyłał osobne zapytanie dla każdego składnika, a test tego nie widział
- 🔗 [#48](https://github.com/wlabedz/CaloByte/pull/48)

### LOG 013 · 2026-12-12 · Menu na telefonie

Na wąskim ekranie linki nagłówka zawijały się do kilku wierszy. Zastąpiło je menu rozwijane przyciskiem ☰.

- 👤 **Konrad:** decyzja o menu rozwijanym zamiast zawijania, przegląd zmian
- 🤖 **AI:** pomoc przy implementacji i testach
- 🏗️ **Architektura:** menu działa tylko poniżej 760 px (CSS); zamyka się po wyborze pozycji, kliknięciu poza nagłówkiem i klawiszem Escape
- 🔧 **Poprawki:** —
- 🔗 [#47](https://github.com/wlabedz/CaloByte/pull/47)

### LOG 012 · 2026-12-12 · Wspólny wygląd pól formularzy

Pola formularzy wyglądały w każdym widoku inaczej: różne wysokości, systemowe strzałki list, słabo widoczne ramki. Ujednoliciliśmy je jednym stylem w `styles.css`.

- 👤 **Konrad:** zgłoszenie problemu, decyzja o jednym wspólnym stylu, przegląd zmian
- 🤖 **AI:** pomoc przy CSS i sprawdzenie widoków na zrzutach ekranu
- 🏗️ **Architektura:** styl ma zerową specyficzność (`:where()`), więc komponenty dalej ustalają swój układ. Z AddMeal i przepisów usunięte tylko zduplikowane style pól
- 🔧 **Poprawki:** wyraźniejsze ramki (kontrast ok. 3:1), brak przejść przy ograniczeniu animacji
- 🔗 [#46](https://github.com/wlabedz/CaloByte/pull/46)

### LOG 011 · 2026-12-12 · Twist: statystyki z wykresami

Część frontowa twistu: widok Statystyki z wykresem kalorii, rozkładem energii z makro i wykresem kołowym pór posiłków. Przy okazji poprawione górne menu na telefonie.

- 👤 **Konrad:** decyzja, żeby na razie liczyć statystyki na froncie, wybór wykresów, przegląd zmian
- 🤖 **AI:** pomoc przy implementacji widoku, wykresów i testów
- 🏗️ **Architektura:** statystyki liczy front z `GET /meals?from&to`; endpoint `GET /meals/stats` zostaje dla backendu (Adam). Wykresy w SVG, bez nowych zależności
- 🔧 **Poprawki:** wykres rozpychał stronę na telefonie; kolory pór posiłków zmienione, żeby nie myliły się z kolorami makro
- 🔗 [#45](https://github.com/wlabedz/CaloByte/pull/45)

### LOG 010 · 2026-11-28 · Powiedz, co jadłeś

Najważniejsza obietnica CaloByte wreszcie działa: wpisujesz posiłek zwykłym zdaniem, a aplikacja rozkłada go na składniki. Przykładowe dane znikają z Pulpitu i Historii, od teraz każdy widzi własne posiłki. Tego samego dnia dochodzi dodawanie posiłku z gotowego przepisu.

- 👤 **Wojtek:** logowanie hasłem, zapis posiłków, parsowanie opisu i formularz w jednym spójnym kroku. Hasła i tokeny sesji trafiają do bazy tylko jako skróty
- 🤖 **AI:** aktualizacja wiki; udział w kodzie _do uzupełnienia (Wojtek)_
- 🏗️ **Architektura:** każdy widok czyta posiłki przez wspólną warstwę z LOG 003, więc przejście na prawdziwe API nie wymagało budowania widoków od nowa. Wygasła sesja wylogowuje w jednym miejscu, tak jak ustaliliśmy w LOG 005
- 🔧 **Poprawki:** znika publiczna lista użytkowników, na którą zwróciliśmy uwagę w review profilu. Błędny e-mail i błędne hasło dają ten sam komunikat, żeby logowanie nie zdradzało, kto ma u nas konto
- 🔗 [#41](https://github.com/wlabedz/CaloByte/pull/41), [#42](https://github.com/wlabedz/CaloByte/pull/42)

### LOG 009 · 2026-11-11 · Czat uczy się kończyć zdanie

Asystent szukał przepisów tak gorliwie, że czasem nie zdążył odpowiedzieć. Dostał więc jasną zasadę: w ostatniej rundzie wyszukiwarka jest zamknięta i trzeba mówić. Przy okazji nauczył się rozmawiać o diecie, a nie tylko o przepisach, i zamieszkał w okienku na każdej podstronie.

- 👤 **Wojtek:** nowe zasady rozmowy, limit wyszukiwań, okno czatu, pierwsze logowanie i przepisy przypisane do właściciela
- 🤖 **AI:** aktualizacja wiki; udział w kodzie _do uzupełnienia (Wojtek)_
- 🏗️ **Architektura:** przepis może zmienić tylko jego właściciel, a pilnuje tego backend, nie sam interfejs
- 🔧 **Poprawki:** czat kręcił się w kółko, więc nie wystarczyło poprosić model o umiar. Limit wymusza teraz kod
- 🔗 [#38](https://github.com/wlabedz/CaloByte/pull/38), [#39](https://github.com/wlabedz/CaloByte/pull/39), [#40](https://github.com/wlabedz/CaloByte/pull/40)

### LOG 008 · 2026-11-08 · Jeden dzień z cudzym API

Pierwsza wersja czatu brała przepisy z zewnętrznego serwisu Spoonacular. Wytrzymała jeden dzień. Skoro mieliśmy już własny katalog przepisów, czat zaczął szukać właśnie w nim.

- 👤 **Wojtek:** czat z Gemini, wybór modelu po zmierzeniu czasu odpowiedzi, przejście na własną bazę, kontrola wiki w CI
- 🤖 **AI:** _do uzupełnienia (Wojtek)_
- 🏗️ **Architektura:** model zwraca tylko identyfikator przepisu, a liczby dokłada backend. Kontrola wiki to jeden skrypt, z którego korzystają i CI, i Claude Code
- 🔧 **Poprawki:** raport pokrycia testami obejmował tylko jeden plik backendu, teraz liczy cały. Kod zewnętrznego API usunęliśmy, zamiast trzymać go na zapas
- 🔗 [#35](https://github.com/wlabedz/CaloByte/pull/35), [#37](https://github.com/wlabedz/CaloByte/pull/37)

### LOG 007 · 2026-11-07 · Tysiąc przepisów i jeden przecinek

Do bazy wjeżdża 1090 przepisów z Kaggle i 108 produktów z amerykańskiej bazy USDA. Wszystko gra, dopóki „Mleko 3,25%” nie traci końcówki: przecinek w pliku CSV oznacza nową kolumnę. Diabeł tkwił w danych, nie w kodzie.

- 👤 **Piotr:** wybór źródeł danych, zasada „gotowe przepisy tylko do odczytu, własne składasz z produktów”, zgoda na każdy etap
- 🤖 **AI:** tabele, API, import, widoki, testy i polskie nazwy produktów; drugi agent wyłapał błędy w review
- 🏗️ **Architektura:** przeglądarka pokazuje podgląd makro, ale zapisany wynik własnego przepisu zawsze liczy backend. Import można uruchomić wiele razy bez duplikatów, a testy odmawiają pracy na bazie spoza lokalnego komputera
- 🔧 **Poprawki:** rozdzielone formularze produktu i przepisu, Enter, który nie zapisuje już przepisu przez przypadek, limity składników, błonnika i czasu
- 🔗 [#36](https://github.com/wlabedz/CaloByte/pull/36)

### LOG 006 · 2026-11-07 · Ciemna strona i przycisk „Cofnij”

Aplikacja dostaje jasny i ciemny motyw, a pytanie „Czy na pewno usunąć?” zastępuje przycisk „Cofnij”. Potem niespodzianka: oba PR-y są zmergowane, a na stronie ich nie ma. Trafiły do gałęzi pośrednich zamiast do `main` i potrzebowały osobnego PR-a ratunkowego.

- 👤 **Konrad:** pomysł na motywy, decyzje, commity i doprowadzenie zmian do `main`
- 🤖 **AI:** kod motywów i powiadomień, testy
- 🏗️ **Architektura:** każdy kolor ma wariant jasny i ciemny w jednym miejscu. Posiłek znika z bazy dopiero wtedy, gdy minie czas na „Cofnij”
- 🔧 **Poprawki:** motyw wczytuje się przed startem aplikacji, żeby tło nie migało przy odświeżaniu. Gdy usuwanie się nie uda, posiłek wraca na listę
- 🔗 [#23](https://github.com/wlabedz/CaloByte/pull/23), [#24](https://github.com/wlabedz/CaloByte/pull/24), [#34](https://github.com/wlabedz/CaloByte/pull/34)

### LOG 005 · 2026-11-07 · Gorąca dyskusja o profilu

Formularz profilu wyglądał na gotowy. Review pokazało, że przepuszcza adres `a@b`, który backend odrzuca, i że lokalne testy zapisują profile w prawdziwej bazie. Inna uwaga wywołała dyskusję o tym, która część aplikacji za co odpowiada. Trzy z czterech uwag poprawiliśmy od razu, jedną świadomie odłożyliśmy.

- 👤 **Konrad:** obrona architektury i decyzja, co poprawić od razu
- 👤 **Piotr:** review z czterema uwagami do kodu
- 🤖 **AI:** widok profilu, poprawki po review i testy
- 🏗️ **Architektura:** serwis z wybranym profilem tylko trzyma stan i nie odpytuje API. Błędy logowania mają być obsłużone w jednym miejscu
- 🔧 **Poprawki:** walidacja e-maila zgodna z backendem, odświeżenie listy po zapisie i lokalne API jako domyślne. Review wskazało też problem z prywatnością: każdy widział listę wszystkich profili
- 🔗 [#20](https://github.com/wlabedz/CaloByte/pull/20)

### LOG 004 · 2026-11-07 · Projekt dostaje pamięć

Wiedza o projekcie była rozrzucona między tablicą Miro, kodem i naszymi głowami. Powstała wiki, którą AI czyta przed pracą i aktualizuje po niej. Niedługo później dostała strażnika: bez aktualnej wiki nie ma PR-a.

- 👤 **Piotr:** pomysł i zasady wiki, reguła „raz na PR”, reguły pracy w `CLAUDE.md`
- 🤖 **AI:** skill `/wiki`, strony wiki, strażnik i lista pytań do analityka
- 🏗️ **Architektura:** kod, wymagania i decyzje mają osobne źródła prawdy, a wiki je łączy. Aktualizujemy ją w tym samym PR-ze co kod
- 🔧 **Poprawki:** strażnik działał tylko w Claude Code i dało się go ominąć, zakładając PR w przeglądarce. Zapisaliśmy to jako zadanie, a zamknęliśmy w LOG 008
- 🔗 [#18](https://github.com/wlabedz/CaloByte/pull/18), [#19](https://github.com/wlabedz/CaloByte/pull/19), [#22](https://github.com/wlabedz/CaloByte/pull/22)

### LOG 003 · 2026-11-07 · Frontend od nowa

Zamiast łatać pierwszy szkielet, usunęliśmy go i zbudowaliśmy porządny. Dopiero przeglądarka pokazała sklejone liczby i krzywe kafelki na telefonie.

- 👤 **Konrad:** decyzja o starcie od zera, wybór Angulara 22, zachowanie działającego CI/CD
- 🤖 **AI:** Pulpit, Historia, dane przykładowe i testy
- 🏗️ **Architektura:** widoki nie wiedzą, skąd biorą się dane, bo rozmawiają ze wspólną warstwą `MealRepository`. Usunęliśmy renderowanie po stronie serwera, bo GitHub Pages i tak podaje tylko pliki statyczne
- 🔧 **Poprawki:** spacje w kwotach i równe kafelki makro na telefonie
- 🔗 [#17](https://github.com/wlabedz/CaloByte/pull/17)

### LOG 002 · 2026-10-28 · Baza żyje

Pierwsza tabela i pierwsze migracje. Żeby sprawdzić, czy wdrożenie samo zaktualizuje bazę, dodaliśmy jedno nowe pole. Migracja wymagała jeszcze szybkiej poprawki, ale od tamtej pory baza zmienia się razem z kodem. Prosty formularz potwierdził, że strona, backend i baza potrafią ze sobą rozmawiać.

- 👤 **Wojtek:** Postgres, Alembic, migracje w CD, poprawka migracji, formularz testowy
- 🤖 **AI:** _do uzupełnienia (Wojtek)_
- 🏗️ **Architektura:** aplikacja i migracje łączą się z bazą osobnymi adresami, a migracje ruszają przed wdrożeniem nowego kodu
- 🔧 **Poprawki:** migracja wygenerowana przez Alembic nie tworzyła nowego typu w bazie, więc dopisaliśmy ten krok
- 🔗 [#10](https://github.com/wlabedz/CaloByte/pull/10), [#11](https://github.com/wlabedz/CaloByte/pull/11), [#12](https://github.com/wlabedz/CaloByte/pull/12), [#13](https://github.com/wlabedz/CaloByte/pull/13)

### LOG 001 · 2026-10-24/25 · Hello, World!

W dwa dni od pustego repozytorium do automatycznych wdrożeń. Jednego dnia weszło osiem PR-ów: Angular, FastAPI, testy w CI i deploy na dwie platformy. Nie wszystko ruszyło za pierwszym razem, więc część z nich to poprawki do poprawek.

- 👤 **Wojtek:** Angular, CI/CD, wdrożenia na GitHub Pages i Vercel, raport pokrycia testami
- 👤 **Piotr:** start repozytorium i FastAPI
- 🤖 **AI:** _do uzupełnienia (Wojtek, Piotr)_
- 🏗️ **Architektura:** po każdym wdrożeniu automat sprawdza, czy backend odpowiada. Front nie zbuduje się bez adresu API
- 🔧 **Poprawki:** zdublowana ścieżka do `backend/` i brakujące narzędzie `uv` we wdrożeniu
- 🔗 [#1](https://github.com/wlabedz/CaloByte/pull/1) – [#9](https://github.com/wlabedz/CaloByte/pull/9)

## 🐛 Galeria wpadek

Błędy AI, które wyłapaliśmy, i to, co z nimi zrobiliśmy:

| Co poszło nie tak | Jak to wykryliśmy | Co zrobiliśmy |
|---|---|---|
| „1 171/ 1 900kcal”: zniknęły spacje | przeglądarka | poprawka szablonu |
| Formularz produktu zapisywał przy okazji przepis | review | rozdzielenie formularzy |
| Enter w wyszukiwarce produktów zapisywał przepis | review | zmiana obsługi klawisza |
| Formularz przyjmował e-mail `a@b` | review | ta sama reguła co w backendzie i błąd przy polu |
| Lokalny formularz zapisywał do prawdziwej bazy | review | domyślnie lokalne API, wdrożone tylko z wyboru |
| Czat szukał przepisów w kółko i nie odpowiadał | działanie czatu | ostatnia runda bez wyszukiwarki, model musi odpowiedzieć |

## 💡 Czego się nauczyliśmy

1. **Kontekst wygrywa.** Dobrze opisany projekt daje lepszy kod niż sprytnie sformułowana prośba.
2. **„Działa” to dopiero połowa.** Drugą połowę widać w przeglądarce i w review.
3. **Liczby bierzemy z bazy, kiedy tylko się da.** Gdy musi je oszacować model, pokazujemy je do sprawdzenia.
4. **Zasada, której pilnuje automat, działa lepiej niż zasada, o której trzeba pamiętać.**
5. **Odpowiadamy za cały kod.** Także za ten, którego nie napisaliśmy własnoręcznie.
