"""Turns a free-text meal description into ingredients with weights and macros (Gemini).

The result only pre-fills the AddMeal form: the user checks and corrects it before saving."""

from pydantic import ValidationError

from chat import MODEL, REQUEST_TIMEOUT_S, AIServiceError, get_client, logger
from schemas import MealParseResponse

SYSTEM_PROMPT = """Jesteś modułem aplikacji dietetycznej CaloByte. Dostajesz opis posiłku
po polsku (np. "2 kromki chleba żytniego z ketchupem i 3 plastry polędwicy") i rozpisujesz
go na składniki.

Dla każdego składnika podajesz:
- ingredient_name: krótka polska nazwa produktu, np. "Chleb żytni",
- weight_g: szacowaną wagę w gramach; gdy opis podaje sztuki, łyżki, kromki czy plastry,
  przelicz je na typowe gramatury,
- kcal, protein, fat, carbs, fiber: wartości dla TEJ wagi (nie na 100 g), według typowych
  tabel wartości odżywczych; białko, tłuszcze, węglowodany i błonnik w gramach.

name to krótka nazwa całego posiłku po polsku, np. "Kanapki z polędwicą".
Gdy opis nie dotyczy jedzenia, zwróć pustą listę items i name "".
Liczby zaokrąglaj do jednego miejsca po przecinku. Odpowiadasz wyłącznie JSON-em."""

_NUMBER = {"type": "number"}
ANSWER_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "ingredient_name": {"type": "string"},
                        "weight_g": _NUMBER,
                        "kcal": _NUMBER,
                        "protein": _NUMBER,
                        "fat": _NUMBER,
                        "carbs": _NUMBER,
                        "fiber": _NUMBER,
                    },
                    "required": [
                        "ingredient_name", "weight_g", "kcal", "protein", "fat", "carbs", "fiber"
                    ],
                },
            },
        },
        "required": ["name", "items"],
    },
}


def parse_meal(description: str) -> MealParseResponse:
    try:
        interaction = get_client().interactions.create(
            timeout=REQUEST_TIMEOUT_S,
            model=MODEL,
            system_instruction=SYSTEM_PROMPT,
            response_format=ANSWER_FORMAT,
            input=description,
        )
    except Exception as e:
        # Same as chat._create: the Interactions API has its own error classes.
        logger.exception("Gemini meal parsing failed")
        raise AIServiceError(str(e)) from e
    try:
        return MealParseResponse.model_validate_json(interaction.output_text or "")
    except ValidationError as e:
        # E.g. a negative or zero weight: better an error than numbers we can't save.
        raise AIServiceError("Invalid meal estimate") from e
