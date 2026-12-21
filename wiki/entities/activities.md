---
title: Encja activities
sources: [backend/calobyte/activities/, backend/migrations/versions/, frontend/src/app/core/models.ts, frontend/src/app/core/data/, frontend/src/app/core/day-balance.ts, frontend/src/app/features/dashboard/]
code_sha: 1297146
updated: 2026-12-13
---

# Encja activities

## Plan (Miro)

Brak. Aktywność fizyczna i spalone kalorie nie występują na tablicy: to dodatek ponad plan (autor PR, 2026-12-13).

## Stan w kodzie

Trening zalogowanego użytkownika, który zwiększa dzienny cel kalorii. To co innego niż `users.activity`, czyli poziom codziennego ruchu, z którego liczony jest sam cel ([users](users.md)).

Model `Activity` (`backend/calobyte/activities/models.py`), tabela `activities` z migracji `13f64d1897aa`:

| Pole | Typ | Uwagi |
|---|---|---|
| `id` | UUID | `gen_random_uuid()` |
| `user_id` | UUID | FK → `users`, `ON DELETE CASCADE` |
| `activity_type` | enum `activity_type` | walking / running / cycling / swimming / strength / yoga / football / other |
| `duration_min` | integer | check > 0, API przyjmuje 1–1440 |
| `kcal` | numeric(7,2) | check > 0, API przyjmuje 1–10000 |
| `performed_at` | timestamptz | API wymaga strefy czasowej, lata 2000–2099 |
| `created_at` | timestamptz | `now()` |

Indeks `activities_user_performed_idx` na `(user_id, performed_at)`.

**API** (`backend/calobyte/activities/router.py`, wszystko wymaga zalogowania):

- `GET /activities?from=&to=`: aktywności zalogowanego, od najstarszej; `from` włącznie, `to` wyłącznie.
- `POST /activities` (201): `kcal` podaje klient, backend ich nie przelicza.
- `DELETE /activities/{id}` (204): cudza albo nieznana aktywność daje 404.
- `GET /activities/rates`: szacowane kcal na minutę dla każdego rodzaju, do podpowiedzi w formularzu. Wzór (`service.kcal_rates`): (MET − 1) × waga z profilu / 60. Jeden MET jest odjęty, bo spoczynkowe spalanie jest już w dziennym celu. Wartości MET są stałe dla rodzaju, bez intensywności.

**Reguła liczenia** (autor PR, 2026-12-13): poziom aktywności w profilu opisuje ruch na co dzień, bez treningów, a treningi dodaje się osobno. Inaczej te same kalorie liczyłyby się dwa razy. Wzór na cel się nie zmienił.

**Frontend:** `ActivityRepository` → `HttpActivityRepository`, formularz i lista na Pulpicie oraz wykres kaskadowy bilansu dnia, zob. [frontend](../architecture/frontend.md). Formularz zapisuje aktywność z bieżącą godziną.

Testy: `backend/tests/test_activities_api.py`.

## Rozbieżności

- Miro nie przewiduje aktywności, a sposób liczenia celu jest otwartym pytaniem. [Q-001](../questions.md#q-001)
- Profilu nie da się edytować, więc konto, które przy rejestracji wliczyło treningi w poziom aktywności, liczy je podwójnie.
- Spalone kcal uwzględnia tylko Pulpit. Statystyki i Historia porównują kalorie z celem bez treningów. Cele białka, tłuszczów i węglowodanów nie rosną z aktywnością.
- Nie ma edycji aktywności ani dodawania jej na inny dzień niż dzisiejszy.
