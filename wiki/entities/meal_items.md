---
title: Encja meal_items
sources: [raw/miro/2026-11-07-board.md, backend/calobyte/meals/models.py, backend/calobyte/meals/schemas.py, backend/migrations/versions/, frontend/src/app/core/models.ts, frontend/src/app/features/add-meal/]
code_sha: 34b5ecd
updated: 2026-12-12
---

# Encja meal_items

## Plan (Miro)

Pola: `id`, `meal_id` (FK → [meals](meals.md)), `ingredient_name`, `weight_g`, `kcal`, `protein`, `fat`, `carbs`, `fiber`. Rekordy powstają z odpowiedzi LLM (`POST /meals/parse-ai`). Użytkownik może poprawić gramatury przed zapisem.

## Stan w kodzie

**Baza** (migracja `f73a65ade9cb`): model `MealItem` (`backend/calobyte/meals/models.py`), tabela `meal_items` z polami z planu oraz `position` (kolejność w posiłku). `meal_id` → `meals` z `ON DELETE CASCADE`. Makro `Numeric(7,2)`, check `meal_item_weight_pos` (`weight_g > 0`) i `meal_item_macros_nonneg` (makro ≥ 0). Makro to wartości dla podanej gramatury, nie na 100 g.

**API:** składniki przychodzą w `MealIn.items` (`MealItemIn`) i wracają w `MealOut.items`. Osobnych endpointów nie ma.

**Frontend:** `MealItem` w `core/models.ts`. W AddMeal składniki pochodzą z `parse-ai`, z wyszukiwarki katalogu produktów (100 g), z porcji przepisu (składniki przepisu użytkownika podzielone przez liczbę porcji albo jeden wiersz z makro na porcję dla przepisu z katalogu, bez wagi) albo są dopisywane ręcznie. Zmiana gramatury przelicza makro proporcjonalnie (na bazie wartości na gram), a ręcznie poprawione makro staje się nową bazą.

## Rozbieżności

- Sumy `total_*` w `meals` są liczone ze składników przez backend (autor PR, 2026-11-28); czy to zgodne z wymaganiami, rozstrzyga analityk. [Q-008](../questions.md#q-008)
- Kolumna `position` nie występuje w Miro.
