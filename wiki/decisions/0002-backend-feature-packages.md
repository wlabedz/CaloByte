---
title: "0002: Backend podzielony według funkcji i zasady pilnowane w CI"
sources: [raw/miro/2026-11-07-board.md, backend/AGENTS.md, backend/CLAUDE.md, backend/tests/test_architecture.py]
code_sha: 8af1511
updated: 2026-12-20
---

# 0002: Backend podzielony według funkcji i zasady pilnowane w CI

**Status:** przyjęta (2026-12-12, PR #48 z brancha `refactor/backend-feature-packages` zmergowany do `main` po review zespołu). Układ różni się od planu z Miro, a analityk jeszcze tego nie potwierdził, zob. [Q-005](../questions.md#q-005).

**Decyzja:**
- Kod backendu jest podzielony według funkcji (`backend/calobyte/{users, catalog, meals, activities, chat}/`), z częścią wspólną w `core/` i `nutrition.py`.
- Routery obsługują HTTP, a logika jest w `service.py`.
- Zasady są w `backend/AGENTS.md`. Claude Code wczytuje je przez `backend/CLAUDE.md`, a inne narzędzia AI mogą czytać `AGENTS.md` bezpośrednio.
- Zasady, które da się sprawdzić automatycznie, są testami w `backend/tests/test_architecture.py`.

**Dlaczego:**
- Płaski katalog miał 24 pliki `.py`, a moduły były splątane (parser posiłków importował klienta Gemini z czatu).
- Zmiana jednej funkcji dotyka jednego katalogu, więc cztery osoby rzadziej wchodzą sobie w te same pliki.
- Sam dokument łatwo pominąć. Job `backend` jest wymaganym checkiem na `main` (ustawienie GitHuba, sprawdzone 2026-12-12), więc złamana zasada blokuje merge.

**Odrzucone:**
- **Warstwy z Miro** (`api/`, `services/`): jedna funkcja jest rozrzucona po kilku katalogach.
- **Pakiet o nazwie `app`:** koliduje z `app.py`, czyli entrypointem Vercela.
- **CQRS, repozytoria, szyna zdarzeń:** aplikacja to głównie CRUD, więc dodałyby kod bez korzyści.
- **`pyproject.toml` na konfigurację narzędzi:** mógłby zmienić sposób, w jaki Vercel instaluje zależności, dlatego są osobne `ruff.toml`, `mypy.ini` i `pytest.ini`.

**Konsekwencje:**
- Nowy pakiet wymaga wpisu w `ALLOWED_IMPORTS`, a pakiet z tabelami także importu w `calobyte/models.py`. Pierwszy taki przypadek to `activities` (2026-12-13), z tymi samymi dozwolonymi zależnościami co `meals`.
- Zmiana zasady wymaga zmiany `AGENTS.md`, tej strony i testu w jednym PR.
- Sprawdzanie właściciela danych, stałą liczbę zapytań w nowych endpointach i język trzeba nadal pilnować w review.

Szczegóły: [architecture/backend](../architecture/backend.md).
