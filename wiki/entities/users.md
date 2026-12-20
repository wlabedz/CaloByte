---
title: Encja users
sources: [raw/miro/2026-11-07-board.md, backend/calobyte/users/models.py, backend/calobyte/users/schemas.py, backend/migrations/versions/, raw/github/prs/PR-0017.md, backend/calobyte/users/router.py, backend/calobyte/users/auth.py, backend/calobyte/users/service.py, backend/calobyte/users/passwords.py, backend/calobyte/users/sessions.py, frontend/src/app/core/data/http-user-repository.ts, frontend/src/app/core/active-user.service.ts, frontend/src/app/features/profile/, backend/calobyte/nutrition.py]
code_sha: 6acca49
updated: 2026-12-13
---

# Encja users

## Plan (Miro)

`users` (lub `profile`): `id`, `email/username`, `daily_kcal_target`, `daily_protein_target`, `daily_fat_target`, `daily_carb_target`. Relacja: User 1 → N [meals](meals.md). Cele zasilają progress bary na Dashboardzie.

## Stan w kodzie

Model `User` (`backend/calobyte/users/models.py`), tabela `users` z migracji `61ac7f2698e4` + `80b93a51e10e`:

| Pole | Typ | Uwagi |
|---|---|---|
| `id` | UUID | `gen_random_uuid()` |
| `name`, `surname` | varchar(100) | |
| `email` | varchar(255) | unikalny bez względu na wielkość liter (`users_email_key` na `lower(email)`) |
| `birth_date` | date | |
| `weight_kg` | numeric(5,2) | check 0–500, API przyjmuje 0,01–499,99 |
| `height_cm` | numeric(5,1) | check 0–300, API przyjmuje 0,1–299,9 |
| `activity` | enum `activity_level` | sedentary / light / moderate / active / very_active, domyślnie moderate; ruch na co dzień, bez treningów |
| `sex` | enum `sex` | male / female / other, domyślnie male (dodane w #11 jako test CD) |
| `bmi` | numeric(4,1) | kolumna wyliczana w bazie: `weight_kg / (height_cm/100)^2` |
| `password_hash` | varchar(255) | scrypt z solą (`scrypt$N$r$p$sól$hash`); nullable dla kont sprzed haseł (migracja `f73a65ade9cb`) |
| `created_at`, `updated_at` | timestamptz | `now()` |

API (od `feat/password-meals`): `POST /users` (201, 409 przy zajętym e-mailu) zakłada konto z hasłem (`UserCreate.password`, 8–128 znaków) i od razu loguje, zwracając `AuthResponse` (`token` + `user`). `POST /auth/login` przyjmuje e-mail i hasło; zły e-mail i złe hasło dają ten sam 401 „Nieprawidłowy e-mail lub hasło.”. Konto bez hasła (sprzed tej zmiany) ustawia hasło przy pierwszym logowaniu. `POST /auth/logout` (204) kasuje sesję, `GET /auth/me` zwraca profil. Publiczny `GET /users` usunięto. Sesje są w tabeli `auth_sessions` (skrót SHA-256 losowego tokenu, `user_id` z `CASCADE`, ważność 30 dni), a zalogowanego backend rozpoznaje po nagłówek `Authorization: Bearer <token>` (`backend/calobyte/users/sessions.py`, zob. [backend](../architecture/backend.md)).

**Cele dzienne** (`GET /auth/me/targets`, `nutrition.daily_targets`): nie są zapisywane, tylko liczone z profilu. Kcal = BMR z wzoru Mifflin-St Jeor (offset płci: +5 mężczyzna, −161 kobieta, −78 inna) × współczynnik aktywności (1,2–1,9). Podział energii: 20% białko, 30% tłuszcze, 50% węglowodany (4/9/4 kcal na gram). Wynik w liczbach całkowitych, bez błonnika. Poziom aktywności nie obejmuje treningów (autor PR, 2026-12-13): te dodaje się osobno jako [activities](activities.md), a Pulpit dolicza spalone kcal do celu. API celów ich nie uwzględnia. Waga z profilu służy też do szacowania spalonych kcal.

Front: `HttpUserRepository` (`createUser`, `login`, `logout`, `me`), `ActiveUserService` trzyma `{ id, name, email, token }`, a widok Profil ma logowanie z hasłem i zakładanie konta z hasłem i jego powtórzeniem. `users.id` jest właścicielem przepisów, produktów i [posiłków](meals.md). Walidacja formularza odwzorowuje `UserCreate`, w tym e-mail z kropką w domenie jak `EmailStr`. Wyjątkiem są waga i wzrost: od `feat-physical-activity` formularz przyjmuje 10–499 kg i 100–299 cm, czyli węższy zakres niż API.

## Rozbieżności

- Miro: cele dzienne (`daily_*_target`) jako pola użytkownika. Kod: cele liczone z profilu wzorem Mifflin-St Jeor i podziałem 20/30/50, bez możliwości ustawienia własnych (autor PR, 2026-11-28). Czy to zgodne z wymaganiami, rozstrzyga analityk. [Q-001](../questions.md#q-001)
- Profilu nie da się edytować (brak `PUT`), więc nie można poprawić poziomu aktywności ani wagi, od których zależą cele i szacunek spalonych kcal.
- Brak `username`. Jest `name` + `surname`.
- Uwierzytelnianie (hasło + token sesji) wykracza poza Miro, które nie wspomina o logowaniu; zespół uznał, że bez hasła nie ma sensu (autor PR, 2026-11-28). Konto sprzed haseł może przejąć pierwsza osoba, która zaloguje się jego e-mailem. [Q-009](../questions.md#q-009)
