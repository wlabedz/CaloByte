# Zasady pracy w backendzie

Obowiązują każdego, kto zmienia `backend/`: ludzi i narzędzia AI. Uzasadnienie jest w [decyzji 0002](../wiki/decisions/0002-backend-feature-packages.md). Zasady z oznaczeniem **[CI]** sprawdzają testy, ruff albo mypy w jobie `backend`, bez którego PR-a nie da się zmergować.

## Gdzie co trafia

Kod jest podzielony według funkcji w `calobyte/`. `app.py` tylko składa aplikację i musi zostać w `backend/` pod tą nazwą, bo to entrypoint Vercela.

| Plik w pakiecie | Odpowiada za |
|---|---|
| `router.py` | HTTP: ścieżki, kody odpowiedzi, zamiana wyjątków na `HTTPException` |
| `schemas.py` | walidacja wejścia i kształt odpowiedzi (Pydantic) |
| `service.py` | logika: obliczenia, reguły, zapis złożony z kilku kroków |
| `models.py` | tabele SQLAlchemy |

Twórz tylko te pliki, których pakiet potrzebuje. Prosty odczyt albo usunięcie jednego rekordu może zostać w routerze.

## Zasady

1. **Zależności między pakietami [CI].** `core` i `nutrition` nie importują innych pakietów. `users` może użyć tylko ich. `catalog`, `meals` i `activities` mogą dodatkowo użyć `users`, a `chat` także `catalog`. Zawsze importy bezwzględne (`from calobyte...`).
2. **HTTP tylko w routerach [CI].** Serwis zgłasza własny wyjątek (np. `UnknownProductError`), a router zamienia go na kod HTTP. FastAPI importują tylko routery, `core/db.py` i `users/auth.py`.
3. **Zapis wymaga logowania [CI].** Każdy `POST`, `PUT`, `PATCH` i `DELETE` ma parametr `CurrentUser`. Wyjątki to rejestracja, logowanie i wylogowanie. Nowy wyjątek wymaga zgody w review.
4. **Cudze dane są chronione.** Przed zmianą lub usunięciem sprawdź właściciela i dodaj test z drugim użytkownikiem. Testy w CI nie wykryją braku tego sprawdzenia w nowym endpoincie.
5. **Gemini tylko przez `core/gemini.py` [CI].** Używaj `create_interaction`, przed wywołaniem zwolnij połączenie z bazą (`release_connection`), wymuszaj JSON schematem i waliduj odpowiedź Pydanticiem. Wartości odżywcze przepisów bierz z bazy, nie z odpowiedzi modelu.
6. **Zmiana modelu to także migracja [CI].** Dodaj ją w tym samym PR. Musi działać ze starą wersją kodu, bo CD uruchamia ją przed wdrożeniem. Nowy `models.py` zaimportuj w `calobyte/models.py`.
7. **Stała liczba zapytań.** Relacje czytane w pętli pobieraj przez `selectinload`, a tabelom zapisywanym po wiele wierszy dodaj `default=uuid.uuid4` przy `id`. Sprawdzaj to w teście fiksturą `count_queries`, licząc wszystkie zapytania, nie tylko `SELECT`.
8. **Przypięte wersje [CI].** Paczki w `requirements*.txt` mają wersję z `==`. Aktualizacje rób w osobnym PR.
9. **Język.** Kod, nazwy i docstringi po angielsku. Komunikaty API dla użytkownika i prompty po polsku.
10. **Testy.** Nowe zachowanie ma test, który bez zmiany nie przechodzi. Testy działają na prawdziwym Postgresie, a Gemini jest podmienione.

## Czego nie dodajemy

CQRS, repozytoriów, interfejsów z jedną implementacją ani szyny zdarzeń. Przy tej skali to dodatkowy kod bez korzyści. Osobny `queries.py` na odczyty jest w porządku, gdy `service.py` robi się za duży.

## Przed zgłoszeniem PR-a

W `backend/`, z lokalnym Postgresem (zob. [CLAUDE.md](../CLAUDE.md)):

```bash
python -m ruff check .
python -m mypy
python -m pytest
```

## Zmiana zasad

Zasady można zmieniać, ale jawnie: w jednym PR zmień ten plik, decyzję 0002 i `tests/test_architecture.py`. Nie wyłączaj ani nie osłabiaj testu tylko po to, żeby PR przeszedł. AI nie robi tego bez wyraźnej zgody osoby, z którą pracuje.
