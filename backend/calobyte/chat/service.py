import json
import logging
from typing import Any, NamedTuple

from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from calobyte.catalog.constants import CATEGORIES, SWEET_CATEGORIES
from calobyte.chat import diets, recipe_search
from calobyte.core.db import release_connection
from calobyte.core.gemini import create_interaction

logger = logging.getLogger(__name__)

# Each round is one more Gemini request, so this also guards the free-tier quota.
# Two rounds may search; the third goes without tools and must answer (see run_chat).
# The prompt asks for at most two searches, but flash-lite does not always keep to it.
MAX_TOOL_ROUNDS = 3
FALLBACK_MESSAGE = "Przepraszam, nie udało mi się przygotować odpowiedzi. Spróbuj zapytać inaczej."

SYSTEM_PROMPT = f"""Jesteś asystentem dietetycznym w aplikacji CaloByte. Odpowiadasz po polsku.

Rozmawiasz o wszystkim, co dotyczy jedzenia i zdrowego trybu życia: kalorie i makroskładniki,
zapotrzebowanie energetyczne, wartości odżywcze produktów, nawyki żywieniowe, nawodnienie,
gotowanie, zakupy, a także ruch i sen w związku z dietą. Na takie pytania (np. "Ile kcal
powinien mieć obiad?", "Ile białka jest w jajku?") odpowiadasz od razu z własnej wiedzy,
konkretnie i z liczbami, bez szukania przepisów. Na luźne pytania i small talk odpowiadasz
krótko i życzliwie. Gdy temat nie ma nic wspólnego z jedzeniem ani zdrowiem, odpowiedz
jednym zdaniem, że w tym nie pomożesz, i zaproponuj rozmowę o diecie.

Przepisy wyszukujesz narzędziem search_recipes tylko wtedy, gdy użytkownik prosi o przepis,
pomysł na posiłek albo jadłospis. Przy powitaniach, podziękowaniach, small talku, pytaniach
ogólnych i tematach spoza diety nie wywołujesz narzędzia, tylko od razu zwracasz odpowiedź
z pustą listą recipes. Baza aplikacji to około tysiąca przepisów po polsku,
z wartościami odżywczymi na porcję. Polecasz wyłącznie przepisy zwrócone przez narzędzie.
Parametry narzędzia podajesz po polsku.

Zasady wyszukiwania:
- Wyszukiwanie dopasowuje fragment słowa, więc w języku polskim podawaj krótkie rdzenie bez
  końcówek ("kurcza", "ryż", "mlek"), zarówno w query, jak i w exclude_ingredients, bo
  odmienione formy ("kurczaka", "mleka") inaczej by umknęły.
- Używaj krótkich zapytań (jedno, dwa słowa, np. "kurcza", "owsian") albo samej kategorii;
  gdy wyszukiwanie nic nie zwróci, poluzuj filtry lub zmień zapytanie.
- Na jedno pytanie wyszukuj najwyżej dwa razy (jadłospis: wszystkie posiłki naraz w jednym
  kroku). Potem odpowiedz z tym, co masz.
- Baza nie ma tagów diet, a wykluczanie po nazwach składników jest przybliżone. Dla diet i
  alergii z listy ({", ".join(diets.DIETS)}) zawsze podawaj nazwę w parametrze diets, bo
  narzędzie samo zna wszystkie pasujące słowa.
- Dieta "bez nabiału", "bezmleczna" i "bez mleka" to w parametrze diets "bez laktozy".
- Dla każdej innej alergii lub niechcianego składnika użyj exclude_ingredients z krótkimi
  rdzeniami słów i wykluczaj raczej więcej niż mniej, gdy nie masz pewności.
- Przy alergii przypomnij w odpowiedzi, że użytkownik powinien sprawdzić skład na stronie
  przepisu, bo wykluczanie po nazwach składników nie daje gwarancji.
- Gdy układasz jadłospis na dzień, rozdziel kalorie między posiłki. Suma kalorii ma być
  bliska celowi użytkownika; jeśli wyraźnie brakuje, dodaj przekąskę albo dodatek.
- Jeśli w bazie nie ma nic pasującego, powiedz to wprost zamiast polecać coś na siłę.

Odpowiedź zwracasz jako JSON:
- message: odpowiedź dla użytkownika, zwykły tekst bez markdown, zwykle kilka zdań. Nie
  wypisuj w niej kalorii ani makroskładników poleconych przepisów, aplikacja pokazuje je sama.
- recipes: polecane przepisy w kolejności posiłków. id to identyfikator z wyników
  narzędzia, meal to nazwa posiłku (np. Śniadanie, Obiad). Gdy nic nie polecasz (także przy
  zwykłych pytaniach), zostaw pustą listę.

Nie proponuj diet poniżej 1200 kcal dziennie. Jeśli użytkownik wspomina o chorobach,
ciąży lub zaburzeniach odżywiania, zasugeruj konsultację z lekarzem lub dietetykiem.
Nie udzielasz porad medycznych."""

SWEETS_SKIPPED = " i ".join(SWEET_CATEGORIES).lower().capitalize()

SEARCH_RECIPES_TOOL = {
    "type": "function",
    "name": "search_recipes",
    "description": (
        "Przeszukuje bazę przepisów aplikacji (po polsku). Kalorie i makroskładniki są na "
        f"porcję. {SWEETS_SKIPPED} są pomijane, chyba że podasz ich kategorię. Wyszukiwanie "
        "dopasowuje fragment słowa, więc podawaj krótkie polskie rdzenie bez końcówek. "
        "Wykluczenia składników są przybliżone, bo opierają się na nazwach."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "Fragmenty słów, które muszą wystąpić w nazwie lub składnikach przepisu, "
                    'np. "kurcza" albo "kurcza ryż". Puste, by szukać tylko po filtrach.'
                ),
            },
            "category": {
                "type": "string",
                "description": f"Kategoria przepisu, jedna z: {', '.join(CATEGORIES)}.",
            },
            "max_calories": {"type": "integer", "description": "Maksymalna liczba kcal na porcję."},
            "min_protein": {
                "type": "integer",
                "description": "Minimalna ilość białka w gramach na porcję.",
            },
            "exclude_ingredients": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Krótkie rdzenie słów spoza listy diets, które nie mogą wystąpić w nazwie "
                    'ani składnikach, np. ["seler", "kiwi"].'
                ),
            },
            "diets": {
                "type": "array",
                "items": {"type": "string", "enum": list(diets.DIETS)},
                "description": (
                    "Diety i alergie, które wykluczają wszystkie pasujące składniki. Zawsze "
                    "używaj tego parametru dla nazw z listy."
                ),
            },
        },
    },
}

# The model only picks recipes by id; nutrition and links are filled in from the database
# here, so the numbers shown to the user can't be made up by the model.
ANSWER_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": {
        "type": "object",
        "properties": {
            "message": {"type": "string"},
            "recipes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "meal": {"type": "string"},
                    },
                    "required": ["id", "meal"],
                },
            },
        },
        "required": ["message", "recipes"],
    },
}


class RecommendedRecipe(recipe_search.FoundRecipe):
    meal: str


class ChatResult(NamedTuple):
    message: str
    recipes: list[RecommendedRecipe]
    interaction_id: str


class _PickedRecipe(BaseModel):
    id: str
    meal: str


class _Answer(BaseModel):
    message: str
    recipes: list[_PickedRecipe]


def _create(input, previous_id: str | None, tools: bool = True):
    # system_instruction, tools and response_format are per interaction,
    # so they are sent again on every call, including follow-ups.
    params: dict[str, Any] = {
        "system_instruction": SYSTEM_PROMPT,
        "response_format": ANSWER_FORMAT,
        "input": input,
    }
    if tools:
        params["tools"] = [SEARCH_RECIPES_TOOL]
    if previous_id:
        params["previous_interaction_id"] = previous_id
    return create_interaction(**params)


def _tool_result(call, text: str, is_error: bool = False) -> dict:
    return {
        "type": "function_result",
        "name": call.name,
        "call_id": call.id,
        "is_error": is_error,
        "result": [{"type": "text", "text": text}],
    }


def _run_tool(db: Session, call, found: dict[str, recipe_search.FoundRecipe]) -> dict:
    if call.name != "search_recipes":
        return _tool_result(call, f"Unknown tool: {call.name}", is_error=True)
    try:
        recipes = recipe_search.search_recipes(db, **(call.arguments or {}))
    except diets.UnknownDietError as e:
        return _tool_result(call, str(e), is_error=True)
    except (TypeError, AttributeError) as e:
        # Unknown or malformed arguments go back to the model, so it can retry.
        return _tool_result(call, f"Invalid search arguments: {e}", is_error=True)
    except SQLAlchemyError as e:
        db.rollback()
        logger.exception("Recipe search failed")
        return _tool_result(call, f"Recipe search failed: {type(e).__name__}", is_error=True)
    found.update({recipe["id"]: recipe for recipe in recipes})
    return _tool_result(call, json.dumps(recipes, ensure_ascii=False))


def run_chat(db: Session, message: str, interaction_id: str | None) -> ChatResult:
    found: dict[str, recipe_search.FoundRecipe] = {}
    release_connection(db)
    interaction = _create(message, interaction_id)

    for round_ in range(1, MAX_TOOL_ROUNDS + 1):
        calls = [step for step in interaction.steps or [] if step.type == "function_call"]
        if not calls:
            break
        # The last round goes without tools, so the model has to answer with what it found
        # instead of searching again (it used to end in FALLBACK_MESSAGE).
        results = [_run_tool(db, call, found) for call in calls]
        release_connection(db)
        interaction = _create(results, interaction.id, tools=round_ < MAX_TOOL_ROUNDS)

    try:
        answer = _Answer.model_validate_json(interaction.output_text or "")
    except ValidationError:
        return ChatResult(FALLBACK_MESSAGE, [], interaction.id)

    # Recipes picked from an earlier turn of the conversation weren't searched now.
    missing = [picked.id for picked in answer.recipes if picked.id not in found]
    if missing:
        found.update({recipe["id"]: recipe for recipe in recipe_search.get_recipes(db, missing)})

    recipes: list[RecommendedRecipe] = [
        {
            **found[picked.id],
            "meal": picked.meal,
        }
        for picked in answer.recipes
        if picked.id in found
    ]
    return ChatResult(answer.message, recipes, interaction.id)
