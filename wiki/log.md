# Dziennik wiki

Wpisy operacji `/wiki` od najstarszych. Blok `ingest-state` na końcu czyta skill.

## [2026-11-07] ingest | prs #1–#13
- Nowe: raw/github/prs/PR-0001…PR-0013, changelog (13 wpisów), architecture/ci-cd.md, architecture/database.md
- Uwagi: `gh pr list --limit 200` przekracza limit GraphQL przy polach files/commits/reviews, używamy `--limit 30`. Daty spotkań nieznane, więc kamień milowy = `?`.

## [2026-11-07] ingest | prs (powtórka)
- bez zmian

## [2026-11-07] ingest | miro
- Nowe: raw/miro/2026-11-07-board.md, overview.md, team.md, milestones.md, entities/users.md, entities/meals.md, entities/meal_items.md, architecture/backend.md, architecture/frontend.md, decisions/0001-neon-postgres.md
- Zmienione: architecture/database.md, architecture/ci-cd.md (sekcje Plan (Miro)), CLAUDE.md (ID ramki)
- Miro: utworzona ramka „Pytania do analityka” (3458764689732114821)
- Ostrzeżenia: overview tablicy liczy 1 element typu document, którego `canvas_read_as_svg` nie zwrócił; obraz 3458764688290762075 bez opisu tekstowego.

## [2026-11-07] ingest | miro (powtórka)
- bez zmian w treści projektu; ramka pytań już istnieje (1 trafienie), zrzut uzupełniony o sekcję Ramka pytań

## [2026-11-07] ingest | code
- Wszystkie strony z `code_sha` zgodne z kodem (diff 933b1a7..7217418 w `sources` pusty), bez zmian w treści.
- Reguła nieaktualności zmieniona z „`code_sha` ≠ HEAD” na „diff w `sources` niepusty” (commity samej wiki nie liczą się).
- milestones.md: usunięty `code_sha`, bo `sources` nie zawierają plików kodu.

## [2026-11-07] lint
- Pytania: +Q-001…Q-008 (8 karteczek w ramce Miro, kolumna Otwarte)
- Sieroty: brak (wszystkie strony w index.md).
- Do zespołu (nie do analityka): `deploy-backend.yml` na Pythonie 3.12 przy 3.13 w CI i w Miro; zdublowane kroki checkout/setup-node; brak review w 13 PR-ach; SSR i hydracja przy statycznym hostingu; brak `withHashLocation()`; brak `AI.md`.
- Uwaga: kotwice linków `#q-nnn--tag--status` zawierają status, więc po zmianie statusu trzeba je zaktualizować.

## [2026-11-07] lint (powtórka)
- bez nowych pytań: każda rozbieżność ma już pytanie Q-001…Q-008; w Miro nadal 8 karteczek

## [2026-11-07] poprawki po review
- Skill: idempotentny ingest code, rekoncyliacja pytań i karteczek, ingest all przy niedostępnym Miro, dopasowanie ID po usunięciu HTML, porównanie zrzutów po (ID, treść), kotwice pytań bez statusu.
- Strony: changelog #10/#13 (NullPool), ci-cd, database, milestones, decyzja 0001 (uzasadnienie oznaczone jako wniosek), zrzut Miro (sekcja ramki z 8 karteczkami).

## [2026-11-07] ingest | miro (test pętli odpowiedzi)
- Rekoncyliacja: 8 karteczek z ID = 8 pytań.
- Pytania: Q-004 otwarte → odpowiedziane → zamknięte (odpowiedź testowa z karteczki: „wlabedz/CaloByte jest główne”), wpisane do overview.md (Zasoby); karteczka przeniesiona do kolumny Zamknięte w wiki, kolor gray.
- Ostrzeżenia: karteczka bez ID: 3458764689733277794 „test bez id” (karteczka testowa, usunięta po teście).
- Do zrobienia na tablicy: karteczka GitHub nadal linkuje pwjtd/CaloByte.

## [2026-11-07] ingest | prs #17–#18
- Nowe: raw/github/prs/PR-0017.md, PR-0018.md; changelog +2 (razem 15)
- Zmienione: architecture/frontend.md (przepisana pod #17), entities/meals.md, entities/meal_items.md, entities/users.md, team.md, milestones.md, architecture/ci-cd.md, index.md
- Pytania: +Q-009 (użytkownik bez logowania; karteczka 3458764689734052356); kontekst Q-001, Q-007, Q-008 uzupełniony o #17
- Uwagi: #14–#16 nie są zmergowanymi PR-ami. Ingest zrobiony na branchu chore/claude-rules (bez commita, zgodnie z zasadą „commit tylko na prośbę”). Q-003 nadal otwarte: widoki powstały bez makiet.

## [2026-11-07] ingest | prs #19
- Nowe: raw/github/prs/PR-0019.md; changelog +1 (razem 16)
- Zmienione: brak stron — #19 nie zmienia `backend/`, `frontend/` ani `.github/`
- Uwagi: dane PR pobrane z publicznego REST API GitHuba (`gh` niezainstalowany u wykonującego; te same pola co `gh pr list`). Ingest dołączony do PR #20 (widok Profil); sam #20 trafi do changelogu przy następnym ingeście, po merge'u.

## [2026-11-07] ingest code (PR) | feat-profile-view
- Zmienione: architecture/frontend.md (widok Profil, `UserRepository`/`HttpUserRepository`, `ActiveUserService`, tryby adresu API; `sources` na katalogi `frontend/src/…`, żeby obejmowały każdy zmieniony plik frontu), entities/users.md (front korzysta z `GET/POST /users`), entities/meals.md i entities/meal_items.md (tylko `code_sha`: w `core/models.ts` doszły typy użytkownika, `Meal`/`MealItem` bez zmian)
- Uwagi: ustalenie z review #20 (weryfikacja wybranego profilu przez 404 dla nieznanego `user_id`) wpisane z dopiskiem źródła. `last_code_sha` i `last_pr` bez zmian, bo kod nie jest jeszcze w `main`.

## [2026-11-07] ingest code (PR) | fix-theme-toasts-on-main
- Zmienione: architecture/frontend.md (motyw jasny/ciemny z #23, powiadomienia i „Cofnij” z #24, 36 testów), entities/users.md (tylko `code_sha`: w Profilu doszło powiadomienie po zapisie)
- Uwagi: #23 i #24 zostały zmergowane do gałęzi pośrednich (`feat-profile-view`, `feat-theme-toggle`), a nie do `main`; ten PR przenosi ich kod do `main`. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-07] ingest code (PR) | feat/recipe-chat
- Zmienione: architecture/backend.md (czat `POST /chat`: Gemini + Spoonacular, schematy, 11 testów; `sources` + `chat.py`, `spoonacular.py`, `test_chat.py`), architecture/frontend.md (widok Czat, `ChatService`, 43 testy), architecture/ci-cd.md (job `wiki` i `scripts/wiki_check.py`, `pytest --cov=.`, Python 3.13 i porządki w `deploy-backend.yml`; dwie rozbieżności rozwiązane; `sources` + skrypt i hook), entities/users.md (tylko `code_sha`: w `schemas.py` doszły schematy czatu)
- Pytania: Q-002 bez zmiany statusu, kontekst uzupełniony o czat (autor PR: Gemini tylko w czacie, wybór dla AddMeal otwarty)
- Uwagi: autor PR: czat to dodatek ponad plan z Miro, nie realizacja Plannera. Wykonane ręcznie według SKILL.md (skill `/wiki` niedostępny w tej sesji), bez dostępu do Miro, więc karteczka Q-002 nie została zaktualizowana. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-07] ingest | code (feat/recipes-products)
- Nowe: entities/recipes.md, entities/products.md, entities/recipe_items.md
- Zmienione: architecture/backend.md (routery, `catalog_service`, `nutrition`, seed, testy na prawdziwym Postgresie), architecture/frontend.md (Przepisy, repozytoria HTTP, `polish-plural`), architecture/database.md (3 tabele, migracja `e677c7db66b7`, seed), architecture/ci-cd.md (usługa Postgres, `--cov=.`, krok seed), overview.md (dataset użyty, USDA), index.md; `code_sha` ustawiony na 81d47cf także na stronach users, meals, meal_items i decisions/0001 (zmieniły się `models.py`, `core/models.ts` i `db.py`)
- Uwagi: tryb PR, więc `last_code_sha` i `last_pr` bez zmian, bez nowych pytań. Spec feature'a nie jest w repo i nie jest cytowany w `sources`. `user_id` przepisów i produktów zawsze `NULL` zgłasza [Q-009](questions.md#q-009).

## [2026-11-07] ingest | code (feat/recipes-products, po merge'u z czatem)
- Zmienione: architecture/backend.md, frontend.md i ci-cd.md (połączone opisy czatu z #35 i przepisów: routery, seed, testy na Postgresie, trasy i menu Pulpit/Historia/Przepisy/Czat/Profil), entities/users.md, entities/recipes.md (`code_sha` 3f3aa87).
- Przepisy: usuwanie z „Cofnij” w powiadomieniu, jak na Pulpicie (#24).
- Uwagi: tryb PR, `last_code_sha` i `last_pr` bez zmian, bez nowych pytań.

## [2026-11-08] ingest code (PR) | feat/chat-db-recipes
- Zmienione: architecture/backend.md (czat szuka w tabeli `recipes` przez `recipe_search.py` zamiast Spoonaculara; reguły wyszukiwania, `RecipeOut` z UUID, 16 testów czatu, `httpx` tylko w dev; `sources`: `spoonacular.py` → `recipe_search.py`), architecture/frontend.md (karty bez zdjęć, linki do `/#/recipes/:id`, 8 testów czatu), entities/recipes.md (tabela jest źródłem przepisów czatu; `sources` + `recipe_search.py`), entities/users.md (tylko `code_sha`: w `schemas.py` zmienił się `RecipeOut`), architecture/ci-cd.md (`wiki_check.py` nie wymaga strony dla plików usuniętych na branchu)
- Pytania: Q-002 bez zmiany statusu, kontekst zaktualizowany
- Uwagi: autor PR (2026-11-08): przepisy tylko z bazy, bez Spoonaculara. Wykonane ręcznie według SKILL.md (skill `/wiki` niedostępny w tej sesji), bez dostępu do Miro. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-11] ingest code (PR) | feat/email-login
- Zmienione: architecture/backend.md (logowanie bez hasła: `auth.py`, `POST /auth/login`, `GET /auth/me`, nagłówek `X-User-Id`, fikstury `make_user`/`auth`; `sources` + `auth.py`, `test_auth.py`), architecture/frontend.md (`userIdInterceptor`, `authGuard`, Profil jako logowanie i opis konta zamiast listy profili, „Moje” = `mine=true`, akcje przepisu tylko dla autora), entities/users.md (logowanie e-mailem; `sources` + `app.py`, `auth.py`, `active-user.service.ts`), entities/recipes.md (właściciel przepisu, 401/403, `mine`, `user_id` w odpowiedziach), entities/products.md (`user_id` przy tworzeniu produktu); tylko `code_sha` na recipe_items, meals i meal_items (zmienił się `core/models.ts`, bez wpływu na ich treść). `code_sha` c7e0981.
- Pytania: Q-009 bez zmiany statusu, kontekst uzupełniony o logowanie samym e-mailem (czy potrzebne jest prawdziwe uwierzytelnianie, rozstrzyga analityk)
- Uwagi: autor PR (2026-11-11): logowanie bez hasła jako tymczasowa decyzja zespołu. Bez dostępu do Miro, więc karteczka Q-009 nie została zaktualizowana. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-11] ingest code (PR) | feat/chat-prompt
- Zmienione: architecture/backend.md (prompt czatu: ogólne pytania o dietę bez szukania przepisów, najwyżej dwa wyszukiwania na pytanie, tematy spoza diety zbywane jednym zdaniem; ostatnia runda pętli bez narzędzi; 17 testów czatu; `code_sha` b07d318)
- Pytania: bez zmian
- Uwagi: autor PR (2026-11-11): powodem było pytanie „Ile kcal powinien mieć obiad?”, które kończyło się samym szukaniem przepisów. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-11] ingest code (PR) | feat/chat-prompt (okienko czatu)
- Zmienione: architecture/frontend.md (`ChatStore` jako wspólny stan rozmowy, `chat-thread` używany przez `/#/chat` i pływające okienko `shared/chat-widget/` widoczne po zalogowaniu poza `/#/chat`; nowe podpowiedzi; `code_sha` c7e0981 → 88b2cc6), architecture/backend.md (small talk bez wyszukiwania, `MAX_TOOL_ROUNDS` 6 → 3; `code_sha` b07d318 → 88b2cc6). Opis stron autor zacommitował razem z kodem; ta operacja potwierdziła go z kodem i podbiła `code_sha`.
- Pytania: bez zmian
- Ostrzeżenia: architecture/ci-cd.md ma nieaktualny `code_sha` (3f3aa87, zmiana w 752fccb sprzed tego brancha); poza zakresem trybu PR, do zwykłego `ingest code`.
- Uwagi: `last_code_sha` i `last_pr` bez zmian.

## [2026-11-28] ingest code (PR) | feat/password-meals
- Zmienione: entities/meals.md i entities/meal_items.md (tabele, migracja `f73a65ade9cb`, API `/meals`, `parse-ai`, AddMeal; `sources` + `schemas.py`, `routers/meals.py`, `meal_parser.py`, widoki), entities/users.md (`password_hash`, sesje, `AuthResponse`, usunięty `GET /users`, cele dzienne z `daily_targets`), architecture/backend.md (hasła scrypt, `auth_sessions`, Bearer zamiast `X-User-Id`, router `meals`, `meal_parser.py`, testy; `sources` + `meal_parser.py`, `test_meals_api.py`), architecture/frontend.md (`authInterceptor`, `HttpMealRepository`, AddMeal, Pulpit i Historia z API, Profil z hasłem), architecture/database.md (migracja 4, nowe tabele i klucze), entities/products.md i entities/recipes.md (nagłówek Bearer), entities/recipe_items.md (tylko `code_sha`). `code_sha` 2926dc8.
- Pytania: Q-001, Q-002, Q-007, Q-008, Q-009 bez zmiany statusu, kontekst uzupełniony o rozwiązania tymczasowe z kodu
- Uwagi: autor PR (2026-11-28): hasło, bo logowanie samym e-mailem „bez sensu”; widok dodawania posiłków i Pulpit z prawdziwych danych. Bez dostępu do Miro, więc karteczki pytań nie zostały zaktualizowane. `last_code_sha` i `last_pr` bez zmian.

## [2026-11-28] ingest code (PR) | feat/password-meals (porcje przepisów)
- Zmienione: architecture/frontend.md (AddMeal: wyszukiwarka przepisów i `recipePortion`, „Dodaj do dziennika” na stronie przepisu), entities/meals.md (posiłek z porcji przepisu, brak `recipe_id`), entities/meal_items.md (źródła składników), entities/recipes.md (przycisk „Dodaj do dziennika”). `code_sha` 88becd4.
- Pytania: bez zmian
- Uwagi: autor PR (2026-11-28): wybieranie posiłku z dodanych przepisów. Bez dostępu do Miro. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-12] ingest code (PR) | feat-stats-chart
- Zmienione: architecture/frontend.md (widok Statystyki `/#/stats`: zakres 7/30/90 dni, kafelki, wykres słupkowy kalorii w SVG, rozkład energii z makro, wykres kołowy pór posiłków, tabela dni, `core/stats.ts`, tokeny `--chart-*`; responsywny nagłówek; trasa i kolejność menu; rozbieżność z planem twistu). `code_sha` 88becd4 → 0c744d0.
- Pytania: bez zmian
- Uwagi: autor PR (2026-12-12): statystyki na razie liczone na froncie, `GET /meals/stats` zostaje dla backendu. Twist według podziału ról należy do Adama. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-12] ingest code (PR) | feat-form-fields
- Zmienione: architecture/frontend.md (wspólny styl pól formularzy w `styles.css`, token `--border-control`); entities/meals.md, meal_items.md, products.md, recipes.md, recipe_items.md (tylko `code_sha`: zmiana dotyczy wyłącznie CSS pól w AddMeal i przepisach, opisy encji bez zmian).
- Pytania: bez zmian
- Uwagi: `last_code_sha` i `last_pr` bez zmian.

## [2026-12-12] ingest code (PR) | feat-burger-menu
- Zmienione: architecture/frontend.md (menu rozwijane przyciskiem ☰ poniżej 760 px zamiast zawijania linków). `code_sha` 0c744d0 → 41ac2f9.
- Pytania: bez zmian
- Uwagi: `last_code_sha` i `last_pr` bez zmian.

## [2026-12-12] ingest code (PR) | refactor/backend-feature-packages
- Nowe: decisions/0002-backend-feature-packages.md (podział backendu według funkcji, zasady z `backend/AGENTS.md` pilnowane testami; status „proponowana”)
- Zmienione: architecture/backend.md (pakiet `backend/calobyte/`, serwisy, `create_interaction`, `release_connection`, 422 przy `DataError`, logowanie w czacie i przy zapisie produktów, narzędzia i przypięte wersje), architecture/ci-cd.md (krok mypy), architecture/database.md, decisions/0001-neon-postgres.md, entities/* (nowe ścieżki; products: zapis tylko dla właściciela; users, recipes i meals: zakresy walidacji), CLAUDE.md (ścieżki w przykładach), index.md. `code_sha` → 0228c3f, a po dołączeniu `main` z #46 → 34b5ecd na stronach, które obejmują też frontend.
- Pytania: Q-005 bez zmiany statusu, kontekst uzupełniony o nowy układ katalogów
- Uwagi: autor PR (2026-12-12): płaski katalog był nieczytelny, a zasady mają obowiązywać ludzi i AI pracujących nad backendem. Bez synchronizacji z Miro. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-12] ingest code (PR) | feat-meal-planning
- Zmienione: architecture/frontend.md (plan na 7 dni w Historii, `core/planning.ts`, AddMeal z `?date=`; rozbieżność z Miro zawężona do braku osobnego statusu planu), entities/meals.md (plan jako posiłek z przyszłą datą; `features/history/` w `sources`), entities/meal_items.md (tylko `code_sha`, zmiana w AddMeal nie dotyczy składników). Usunięta zdublowana linia `code_sha`; `code_sha` → 96294ad.
- Pytania: bez zmian
- Uwagi: zaplanowany posiłek to posiłek z przyszłą datą, bez zmian w bazie (wybór przy implementacji). `last_code_sha` i `last_pr` bez zmian.

## [2026-12-13] ingest code (PR) | feat-physical-activity
- Nowe: entities/activities.md (tabela, API, szacunek z MET, reguła „bez treningów”)
- Zmienione: architecture/backend.md (pakiet `activities/`), architecture/database.md (migracja `13f64d1897aa`, `sources` + `activities/models.py`), architecture/frontend.md (aktywność i wykres kaskadowy na Pulpicie, limity w formularzu konta; scalone zdublowane wpisy „Trasy” i „Struktura”, z których jeden opisywał stare menu), entities/users.md (poziom aktywności bez treningów, węższe limity wagi i wzrostu na froncie; `sources` na cały `features/profile/`), entities/meals.md, decisions/0002 (pierwszy nowy pakiet w `ALLOWED_IMPORTS`), index.md (nowa strona, nieaktualne opisy meals i meal_items); entities/meal_items.md, products.md, recipes.md, recipe_items.md (tylko `code_sha`). `code_sha` → 8af1511.
- Pytania: Q-001 bez zmiany statusu, kontekst uzupełniony o treningi doliczane do celu
- Uwagi: autor PR (2026-12-13): aktywność z wykresem kaskadowym jako dodatek ponad plan. Bez synchronizacji z Miro, więc karteczka Q-001 nie została zaktualizowana. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-20] ingest code (PR) | feat/polish-recipes-data
- Zmienione: entities/recipes.md (migracja `328fcb9f6a2c` z kolumnami `name_en`, `image_url`, `ingredients`, `meal_types`, `unit_weights`, `macros_estimated`; polskie kategorie i jednostki w `catalog/constants.py`; filtry `meal_type`, `max_kcal`, `max_total_min`, `min_protein`, `q` także w składnikach, domyślnie ukryte desery i napoje, sortowanie po ocenie, kategorie w stałej kolejności; seed z `recipes_en.csv` i `recipe_translations.jsonl`, 959 przepisów, usuwanie 131 przepisów spoza pliku; ograniczenie 96 przepisów z jedną grupą składników), entities/products.md (`unit_weights`), entities/recipe_items.md (`ingredients` i `unit_weights` wyliczane ze składników), architecture/backend.md (`catalog/constants.py`, `chat/diets.py`, polskie wyszukiwanie w czacie, parametr `diets`, normalizacja interpunkcji, bez `original_title`; `seed/translate.py` z `run`/`check`/`build`, `seed/categories.py`, transakcyjny seed; nowe testy), architecture/database.md (migracja 6, seed), architecture/frontend.md (karta czatu bez oryginalnego tytułu; nowe pola API nieużywane przez front), overview.md i index.md (959 zamiast 1090 przepisów); entities/activities.md, meal_items.md, meals.md, users.md (tylko `code_sha`: zmiana w `backend/migrations/versions/` dotyczy przepisów i produktów). `code_sha` → 6acca49 (strony z `backend/migrations/versions/`) i 8662bee (backend.md, frontend.md).
- Pytania: bez zmian
- Uwagi: autor PR (2026-12-20, przez koordynatora): tłumaczenia zrobili jednorazowo agenci Claude w formacie JSONL, bo lokalnie nie było klucza Gemini; 96 przepisów z niepełną listą składników zostaje świadomie; czat nie był jeszcze sprawdzony na żywo z Gemini (po wdrożeniu). Odpowiedzi z zaakceptowanego projektu (autor PR (projekt z 2026-12-12), 2026-12-20): `macros_estimated` na etap 2 (TheMealDB), `unit_weights` dla PR 3, nowe pola na froncie w PR 2 (`feat/recipes-look`), kategorie i „Inne” zgodnie z projektem; poprawiona nieaktualna rozbieżność o dodawaniu przepisów do posiłków w recipes.md i frontend.md. Bez synchronizacji z Miro. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-20] ingest code (PR) | feat/polish-recipes-data (poprawka CI)
- Zmienione: architecture/backend.md, architecture/database.md, entities/products.md, entities/recipes.md (tylko `code_sha` → 8768a2a: `seed/prepare.py` i `seed/translate.py` zapisują CSV z końcami linii `\n`, bez zmian w działaniu opisanym na stronach)
- Pytania: bez zmian
- Uwagi: `last_code_sha` i `last_pr` bez zmian.

## [2026-12-20] update | decyzja 0002
- Zmienione: decisions/0002-backend-feature-packages.md (status „proponowana” → „przyjęta”, PR #48 zmergowany 2026-12-12), index.md (opis decyzji)
- Pytania: Q-005 bez zmiany statusu, kontekst uzupełniony o zmergowany PR #48 i przyjętą decyzję
- Uwagi: sprawdzone 2026-12-20 na `origin/main`: ruff, mypy i 406 testów, w tym `test_architecture.py`, przechodzą. Bez synchronizacji z Miro. `last_code_sha` i `last_pr` bez zmian.

## [2026-12-21] ingest code (PR) | feat/meal-edit
- Zmienione: entities/meals.md (`PUT /meals/{id}` zastępuje posiłek i składniki, `getMeal`/`updateMeal` w `MealRepository`, edycja w AddMeal pod `/#/meals/:id/edit`, 17 testów; rozbieżność o braku edycji zamieniona na brak `PATCH`, dopisane, że statystyki liczy front), architecture/backend.md (endpoint, liczba testów), architecture/frontend.md (trasa, repozytorium, „Edytuj” na Pulpicie, linki do edycji w Historii, tryb edycji AddMeal; usunięta rozbieżność „Pulpit nie ma edycji”); entities/activities.md, meal_items.md, products.md, recipes.md (tylko `code_sha`: zmiany w `core/data/`, `features/dashboard/` i `features/add-meal/` dotyczą edycji posiłku). `code_sha` → 1297146.
- Pytania: bez zmian
- Uwagi: pełny CRUD dla `meals` z planu Miro. Edycja jako pełna zamiana (`PUT`), nie częściowa (`PATCH`), żeby sumy zawsze wynikały ze składników. `milestones.md` (Spotkanie 2: „brak CRUD meals”) nie ma kodu w `sources`, więc zostaje do `/wiki lint`. `last_code_sha` i `last_pr` bez zmian.

<!-- ingest-state
last_pr: 19
last_miro_snapshot: 2026-11-07
last_code_sha: aa41ac7
next_question_id: 10
-->
