# CaloByte: zasady dla Claude

Planer posiłków z AI. Użytkownik opisuje posiłek językiem naturalnym, a backend z pomocą LLM wylicza składniki i makro do dziennego bilansu. Projekt zespołowy, 4 osoby, 5 spotkań kontrolnych i obrona z live codingiem.

## Najpierw wiki

Przy pytaniach o projekt (wymagania, model danych, role, historia zmian, decyzje) zacznij od [wiki/index.md](wiki/index.md). Zasady wiki są w [wiki/CLAUDE.md](wiki/CLAUDE.md). Wiki aktualizuje się skillem `/wiki` (`ingest prs|miro|code|all`, `lint`). Niewiadome, których nie rozstrzygają ani kod, ani wiki, zgłaszaj jako pytania do analityka (`/wiki lint`), a nie zgaduj.

Źródła prawdy:
- wymagania i plan: tablica Miro https://miro.com/app/board/uXjVEWYP5RY=/ (zrzuty w `raw/miro/`),
- stan faktyczny: kod w repo,
- pytania do analityka: `wiki/questions.md`.

## Struktura

- `backend/`: FastAPI (Python 3.13), SQLAlchemy + psycopg 3, Alembic. Deploy jako funkcja serverless na Vercel. `app.py` składa aplikację, kod jest podzielony według funkcji w `calobyte/` (`users/`, `catalog/`, `meals/`, `chat/`, wspólne `core/` i `nutrition.py`), testy są w `tests/`. Routery obsługują HTTP, a logika jest w `service.py`.
- `frontend/`: Angular (standalone), Vitest, eslint. Deploy na GitHub Pages.
- `.github/workflows/`: `ci.yml` (lint + testy na PR), `deploy-backend.yml`, `deploy-frontend.yml`.
- `wiki/`, `raw/`: wiki projektu utrzymywana przez LLM.

## Komendy

Backend (w `backend/`):

```bash
pip install -r requirements-dev.txt
ruff check .
mypy
pytest --cov=.
alembic upgrade head        # wymaga DATABASE_URL_UNPOOLED w backend/.env.local
uvicorn app:app --reload
python -m seed              # ładuje backend/seed/recipes.csv i products.csv do bazy
python -m seed.prepare --kaggle <plik> --usda-dir <katalog> --out seed   # regeneruje recipes_en.csv i products.csv
python -m seed.translate run     # tłumaczy brakujące dania z recipes_en.csv przez Gemini (wymaga GEMINI_API_KEY)
python -m seed.translate check   # sprawdza recipe_translations.jsonl
python -m seed.translate build   # buduje recipes.csv z recipes_en.csv i recipe_translations.jsonl
```

Tłumaczenia w `backend/seed/recipe_translations.jsonl` są danymi w repo. `recipes.csv` się z nich buduje i nie edytuje się go ręcznie (test to sprawdza).

Testy backendu wymagają lokalnego Postgresa, np. `docker run -d --name calobyte-pg -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=calobyte_test postgres:17`. Domyślny adres to `postgresql://postgres:postgres@localhost:5432/calobyte_test`; nadpisują go `DATABASE_URL` i `DATABASE_URL_UNPOOLED`. `tests/conftest.py` odmawia uruchomienia testów na bazie spoza hosta lokalnego.

Uwaga: `python -m seed` bez `CALOBYTE_TESTING=1` pisze do bazy z `backend/.env.local`, czyli potencjalnie produkcyjnej.

Frontend (w `frontend/`):

```bash
npm ci
npm run lint
npx ng test --watch=false
npm start                   # ng serve, http://localhost:4200
```

## Zasady pracy

- Przed zmianą w `backend/` przeczytaj [backend/AGENTS.md](backend/AGENTS.md). Większość tych zasad sprawdza CI (`backend/tests/test_architecture.py`).
- `main` jest chroniony. Każda zmiana idzie przez branch i PR z review.
- Przed zgłoszeniem pracy jako gotowej uruchom lint i testy części, którą zmieniasz, tak jak robi to CI.
- Sekrety (`DATABASE_URL*`, klucze LLM, tokeny Vercela) nigdy nie trafiają do repo ani na frontend. Lokalnie trzymamy je w `backend/.env.local`, który jest w `.gitignore`.
- Migracje: zmiana modelu w `backend/calobyte/*/models.py` wymaga migracji Alembic w tym samym PR, a nowy pakiet z `models.py` także importu w `backend/calobyte/models.py`. Skrypty poza aplikacją importują modele z `calobyte.models`. Migracje uruchamiają się w CD przed deployem nowego kodu, więc muszą być kompatybilne wstecz.
- Wywołania LLM tylko z backendu, z odpowiedzią wymuszoną jako JSON.
- Wiki aktualizujemy raz na PR, w tym samym PR co kod: przed `gh pr create` uruchom `/wiki ingest code` w trybie PR (sekcja „Tryb PR” w skillu `/wiki`). Niejasności wyjaśniaj z autorem zmian, a nierozstrzygnięte dodawaj jako pytania `Q-NNN`. Hook `.claude/hooks/wiki-before-pr.py` blokuje `gh pr create`, dopóki wiki nie jest aktualna. Nie obchodź go.
- `docs/superpowers/` (specy i plany ze skilli) jest lokalne i nie trafia do repo.
