---
title: Encja meals
sources: [raw/miro/2026-11-07-board.md, backend/calobyte/meals/models.py, backend/calobyte/meals/schemas.py, backend/calobyte/meals/router.py, backend/calobyte/meals/service.py, backend/calobyte/meals/parser.py, backend/migrations/versions/, frontend/src/app/core/models.ts, frontend/src/app/core/data/, frontend/src/app/features/add-meal/, frontend/src/app/features/dashboard/, frontend/src/app/features/history/]
code_sha: 1297146
updated: 2026-12-21
---

# Encja meals

## Plan (Miro)

Pełny CRUD. Pola: `id`, `user_id` (FK → [users](users.md)), `name`, `meal_type` (śniadanie/obiad/kolacja), `eaten_at` (timestamp), `total_kcal`, `total_protein`, `total_fat`, `total_carbs`, `total_fiber`, `raw_prompt`. Relacja: Meal 1 → N [meal_items](meal_items.md), kasowanie kaskadowe.

Endpointy z planu: `GET /meals` (z filtrami i paginacją w wariancie twistu: `?page=&limit=&min_kcal=`), `DELETE /meals/:id`, `POST /meals/parse-ai` (parsowanie opisu przez LLM), `GET /meals/stats` (twist: wykres). Walidacja Pydantic zwraca 400/404/422.

## Stan w kodzie

**Baza** (od `feat/password-meals`, migracja `f73a65ade9cb`): model `Meal` (`backend/calobyte/meals/models.py`), tabela `meals` ze wszystkimi polami z planu oraz `created_at`. `meal_type` to enum `meal_type` (`breakfast` / `lunch` / `dinner`), `eaten_at` to `timestamptz`, sumy `total_*` są `Numeric(7,2)`, a `raw_prompt` jest opcjonalny. `user_id` → `users` z `ON DELETE CASCADE`, indeks `meals_user_eaten_idx` na `(user_id, eaten_at)`. `items` to relacja do [meal_items](meal_items.md) posortowana po `position`, usuwana razem z posiłkiem.

**API** (`backend/calobyte/meals/router.py`, wszystkie wymagają zalogowania):

- `GET /meals?from=&to=`: posiłki zalogowanego, od najstarszego. `from` jest włącznie, `to` wyłącznie (obie daty ze strefą czasową). Bez paginacji i filtrów z twistu.
- `POST /meals` (201): przyjmuje `MealIn` (`name`, `meal_type`, `eaten_at` ze strefą i z lat 2000–2099, opcjonalny `raw_prompt`, 1–50 składników). Sumy `total_*` **liczy backend** ze składników; klient ich nie wysyła.
- `GET /meals/{id}`, `DELETE /meals/{id}` (204): cudzy albo nieznany posiłek daje 404.
- `PUT /meals/{id}` (od `feat/meal-edit`): przyjmuje ten sam `MealIn` co `POST` i zastępuje nazwę, porę, datę, `raw_prompt` i **wszystkie składniki** (stare są usuwane), a sumy `total_*` liczy od nowa. Wspólną logikę z tworzeniem ma `meals/service.py` (`update_meal`). Cudzy albo nieznany posiłek daje 404, jak przy `GET` i `DELETE`.
- `POST /meals/parse-ai`: opis posiłku (do 2000 znaków) idzie do Gemini (`calobyte/meals/parser.py`, ten sam model i klient co czat), który zwraca JSON ze schematu: nazwę i składniki z gramaturą i makro. Nic nie zapisuje; wynik użytkownik poprawia w AddMeal. Błąd Gemini albo niepoprawna odpowiedź dają 502.
- `GET /auth/me/targets`: cele dzienne zalogowanego, zob. [users](users.md).

**Frontend:** interfejs `Meal` w `core/models.ts` z `items: MealItem[]`, polskie etykiety w `MEAL_TYPE_LABELS`. `MealRepository` → `HttpMealRepository` (`getTargets`, `getMeals(range?)`, `getMeal`, `createMeal`, `updateMeal`, `deleteMeal`, `parseMeal`); dane przykładowe usunięto. Pulpit pobiera tylko dzisiejsze posiłki (lokalna północ do północy), Historia wszystkie. Pulpit odejmuje je w wykresie bilansu od celu powiększonego o [aktywności](activities.md). **Plan:** zaplanowany posiłek to zwykły rekord `meals` z `eaten_at` w przyszłości (backend przyjmuje daty do 2100 r.); nie ma osobnego statusu ani kolumny. AddMeal przyjmuje dzień z adresu (`?date=YYYY-MM-DD`). Nowy widok **AddMeal** (`/#/meals/new`), zob. [frontend](../architecture/frontend.md); ten sam widok pod `/#/meals/:id/edit` edytuje zapisany posiłek („Edytuj” na Pulpicie, nazwa posiłku w Historii). Posiłek można złożyć także z porcji [przepisu](recipes.md): składniki trafiają do `meal_items` jako kopia, bez powiązania z przepisem.

Testy: `backend/tests/test_meals_api.py` (17, w tym edycja z drugim użytkownikiem i stała liczba zapytań; Gemini podmienione).

## Rozbieżności

- `meal_type` ma w kodzie tylko trzy wartości, jak w Miro, bez przekąsek. Nie wiadomo, czy to celowe. [Q-007](../questions.md#q-007)
- Sumy `total_*` są w kodzie wyliczane przez backend ze składników przy zapisie (autor PR, 2026-11-28), więc posiłek bez składników nie da się zapisać. Czy tak ma być według wymagań, rozstrzyga analityk. [Q-008](../questions.md#q-008)
- Posiłek nie pamięta, z którego przepisu powstał (brak `recipe_id`); Miro nie przewiduje przepisów.
- Brak paginacji i filtru `min_kcal` z twistu oraz `GET /meals/stats`; statystyki liczy front z `GET /meals`. Od `feat/meal-edit` CRUD jest pełny (`PUT /meals/{id}`), a edycja zastępuje cały posiłek; nie ma częściowej zmiany (`PATCH`).
