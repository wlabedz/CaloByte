---
title: Baza danych
sources: [raw/miro/2026-11-07-board.md, backend/calobyte/core/db.py, backend/calobyte/models.py, backend/calobyte/users/models.py, backend/calobyte/catalog/models.py, backend/calobyte/meals/models.py, backend/calobyte/activities/models.py, backend/seed/, backend/migrations/env.py, backend/migrations/versions/, raw/github/prs/PR-0010.md, raw/github/prs/PR-0011.md, raw/github/prs/PR-0012.md]
code_sha: 6acca49
updated: 2026-12-20
---

# Baza danych

## Plan (Miro)

Neon Postgres w Vercel Storage (Free: 1 GB, auto-suspend 5 min), połączenie przez `DATABASE_URL` ze zmiennych Vercela. Tabele `users`, `meals`, `meal_items` z migracjami (odpowiada Wojtek Łabędź). Decyzja: [0001](../decisions/0001-neon-postgres.md).

## Stan w kodzie

- **Silnik:** PostgreSQL przez SQLAlchemy 2 + psycopg 3. `database_url()` w `backend/calobyte/core/db.py` czyta `DATABASE_URL` (albo `DATABASE_URL_UNPOOLED` przy `unpooled=True`) i zamienia schemat na `postgresql+psycopg://`. Lokalnie zmienne idą z `backend/.env.local` (`load_dotenv`).
- **Pula połączeń:** `create_engine(..., poolclass=NullPool)`. Aplikacja nie trzyma puli, bo działa jako funkcja serverless na Vercelu, a pulą zarządza pooler po stronie bazy (URL pooled). Silnik jest tworzony raz dzięki `@cache` na `make_session()`.
- **Sesje:** zależność FastAPI `get_db()` (`backend/calobyte/core/db.py`) otwiera sesję na czas requestu. Routery używają jej przez wspólny alias `DbSession` z tego samego pliku. Przy `IntegrityError` jest rollback i odpowiedź 409.
- **Migracje:** Alembic, `backend/migrations/env.py` bierze `Base.metadata` po zaimportowaniu `calobyte/models.py`, który rejestruje tabele ze wszystkich pakietów, i URL **unpooled** (DDL nie powinien iść przez pooler). Migracje:
  1. `61ac7f2698e4` create users (2026-10-28)
  2. `80b93a51e10e` add sex to users (2026-10-28, poprawka w #12)
  3. `e677c7db66b7` create products recipes (2026-11-07): tabele `products`, `recipes`, `recipe_items` oraz enumy `product_source` i `recipe_source`
  4. `f73a65ade9cb` add passwords sessions meals (2026-11-28): kolumna `users.password_hash` (nullable, więc stary kod dalej działa), tabele `auth_sessions`, `meals`, `meal_items` i enum `meal_type`; downgrade usuwa też enum
  5. `13f64d1897aa` add activities (2026-12-13): tabela `activities` i enum `activity_type`; tylko nowe obiekty, więc stary kod dalej działa; downgrade usuwa też enum
  6. `328fcb9f6a2c` add recipe presentation fields (2026-12-12, w `feat/polish-recipes-data` dołączona po `13f64d1897aa`): `products.unit_weights` (JSONB) oraz `recipes.name_en`, `image_url`, `ingredients` (JSONB), `meal_types` (`text[]`), `unit_weights` (JSONB) i `macros_estimated` (bool). Wszystkie kolumny są nullable albo mają `server_default`, więc stary kod dalej działa
- **Uruchamianie:** w CD (`alembic upgrade head`, a potem `python -m seed` w `deploy-backend.yml`), zob. [ci-cd](ci-cd.md).
- **Seed:** `products` i `recipes` są wypełniane z CSV w `backend/seed/` (108 produktów USDA, 959 przepisów Kaggle po polsku), zob. [backend](backend.md). Seed używa URL unpooled i od `feat/polish-recipes-data` robi upsert oraz usuwa przepisy Kaggle nieobecne w pliku w jednej transakcji (przy błędzie rollback); pusty `recipes.csv` przerywa ładowanie.
- **Testy:** testowa baza to lokalny Postgres (`calobyte_test`), migrowany `alembic upgrade head` przed sesją testów.
- **Tabele:** `users` ([entities/users](../entities/users.md)), `auth_sessions` (sesje logowania, [backend](backend.md)), [meals](../entities/meals.md), [meal_items](../entities/meal_items.md), [activities](../entities/activities.md) oraz [products](../entities/products.md), [recipes](../entities/recipes.md) i [recipe_items](../entities/recipe_items.md). Klucze: `recipe_items.recipe_id` → `recipes` (`CASCADE`), `recipe_items.product_id` → `products` (`RESTRICT`), `products.user_id` i `recipes.user_id` → `users` (`SET NULL`), `meals.user_id`, `activities.user_id` i `auth_sessions.user_id` → `users` (`CASCADE`), `meal_items.meal_id` → `meals` (`CASCADE`).

## Rozbieżności

- Tabele z planu (`users`, `meals`, `meal_items`) istnieją. Ponad plan są `auth_sessions`, `activities` oraz tabele przepisów i produktów, których Miro nie ma.
