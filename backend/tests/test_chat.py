import json
import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

from calobyte.catalog.constants import CATEGORIES, SWEET_CATEGORIES
from calobyte.catalog.models import Recipe, RecipeSource
from calobyte.chat import diets, recipe_search
from calobyte.chat import router as chat_router
from calobyte.chat import service as chat
from calobyte.core import gemini


def make_recipe(db, name, category="Dania główne", ingredients=("sól",), **kw):
    vals = {"kcal": Decimal(400), "protein": Decimal(20), "fat": Decimal(10),
            "carbs": Decimal(50), "fiber": Decimal(3)}
    vals.update(kw)
    r = Recipe(name=name, source=RecipeSource.kaggle, external_id="k-" + name, category=category,
               servings=2, ingredients_text=list(ingredients), directions="d", **vals)
    db.add(r)
    db.commit()
    return r


def card(recipe, meal):
    return {**recipe_search.summary(recipe), "meal": meal}


def interaction(id, steps=(), output_text=None):
    return SimpleNamespace(id=id, steps=list(steps), output_text=output_text)


def function_call(arguments, name="search_recipes"):
    return SimpleNamespace(type="function_call", name=name, id="call-1", arguments=arguments)


def answer(*picked, message="Proszę!"):
    return json.dumps({"message": message, "recipes": [
        {"id": str(id), "meal": meal, **extra} for id, meal, *rest in picked for extra in [*rest, {}][:1]
    ]})


class FakeInteractions:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **params):
        self.calls.append(params)
        return self.responses.pop(0)


@pytest.fixture
def fake_gemini(monkeypatch):
    def install(*responses):
        interactions = FakeInteractions(*responses)
        monkeypatch.setattr(gemini, "get_client", lambda: SimpleNamespace(interactions=interactions))
        return interactions

    return install


def test_chat_returns_reply(client, auth, db_session, monkeypatch):
    oatmeal = make_recipe(db_session, "Owsianka proteinowa", category="Śniadania")
    recipe = card(oatmeal, "Śniadanie")
    monkeypatch.setattr(chat_router, "run_chat", lambda db, message, interaction_id: chat.ChatResult("Proszę!", [recipe], "i-1"))

    r = client.post("/chat", headers=auth, json={"message": "Coś na śniadanie"})

    assert r.status_code == 200
    assert r.json() == {"message": "Proszę!", "recipes": [recipe], "interaction_id": "i-1"}


def test_chat_requires_login(client):
    assert client.post("/chat", json={"message": "Hej"}).status_code == 401


def test_chat_rejects_empty_message(client, auth):
    r = client.post("/chat", headers=auth, json={"message": ""})
    assert r.status_code == 422


def test_chat_returns_502_when_gemini_fails(client, auth, monkeypatch):
    def fail(db, message, interaction_id):
        raise gemini.AIServiceError("quota")

    monkeypatch.setattr(chat_router, "run_chat", fail)

    r = client.post("/chat", headers=auth, json={"message": "Hej"})

    assert r.status_code == 502


def test_run_chat_fills_recipes_from_the_database(db_session, fake_gemini):
    oatmeal = make_recipe(db_session, "Owsianka proteinowa", category="Śniadania",
                          ingredients=["1 szklanka płatków owsianych", "1 miarka odżywki białkowej"],
                          kcal=Decimal("419.6"))
    make_recipe(db_session, "Naleśniki", category="Śniadania", kcal=Decimal(700))
    interactions = fake_gemini(
        interaction("i-1", [function_call({"category": "Śniadania", "max_calories": 500})]),
        interaction("i-2", output_text=answer((oatmeal.id, "Śniadanie"))),
    )

    message, recipes, interaction_id = chat.run_chat(db_session, "Śniadanie na 500 kcal", None)

    assert message == "Proszę!"
    assert recipes == [card(oatmeal, "Śniadanie")]
    assert recipes[0]["calories"] == 420
    assert interaction_id == "i-2"
    assert "previous_interaction_id" not in interactions.calls[0]
    assert interactions.calls[1]["previous_interaction_id"] == "i-1"
    tool_result = interactions.calls[1]["input"][0]
    assert tool_result["call_id"] == "call-1"
    assert [r["title"] for r in json.loads(tool_result["result"][0]["text"])] == ["Owsianka proteinowa"]


def test_run_chat_uses_the_title_from_the_database(db_session, fake_gemini):
    oatmeal = make_recipe(db_session, "Owsianka proteinowa")
    fake_gemini(interaction("i-1", output_text=answer(
        (oatmeal.id, "Śniadanie", {"title": "Protein Oatmeal"}),
    )))

    _, recipes, _ = chat.run_chat(db_session, "Śniadanie", None)

    assert [r["title"] for r in recipes] == ["Owsianka proteinowa"]
    assert "original_title" not in recipes[0]


def test_answer_format_asks_the_model_only_for_id_and_meal():
    item = chat.ANSWER_FORMAT["schema"]["properties"]["recipes"]["items"]

    assert set(item["properties"]) == {"id", "meal"}
    assert item["required"] == ["id", "meal"]


def test_run_chat_continues_conversation_and_fetches_earlier_recipes(db_session, fake_gemini):
    oatmeal = make_recipe(db_session, "Owsianka proteinowa")
    interactions = fake_gemini(interaction("i-3", output_text=answer(
        (oatmeal.id, "Śniadanie"),
        (uuid.uuid4(), "Obiad"),
        ("not-a-uuid", "Kolacja"),
        message="To samo co wcześniej.",
    )))

    _, recipes, _ = chat.run_chat(db_session, "Przypomnij śniadanie", "i-2")

    assert interactions.calls[0]["previous_interaction_id"] == "i-2"
    assert [recipe["id"] for recipe in recipes] == [str(oatmeal.id)]


@pytest.mark.parametrize("call", [
    function_call({"cuisine": "italian"}),  # argument the tool doesn't have
    function_call({}, name="get_weather"),
])
def test_run_chat_reports_bad_tool_calls_to_the_model(db_session, fake_gemini, call):
    interactions = fake_gemini(
        interaction("i-1", [call]),
        interaction("i-2", output_text=answer(message="Nie umiem.")),
    )

    message, recipes, _ = chat.run_chat(db_session, "Zupa", None)

    assert interactions.calls[1]["input"][0]["is_error"] is True
    assert (message, recipes) == ("Nie umiem.", [])


def test_run_chat_reports_database_errors_to_the_model(db_session, fake_gemini, monkeypatch):
    def fail(db, **kwargs):
        raise OperationalError("select", {}, Exception("connection lost"))

    monkeypatch.setattr(recipe_search, "search_recipes", fail)
    interactions = fake_gemini(
        interaction("i-1", [function_call({"query": "zupa"})]),
        interaction("i-2", output_text=answer(message="Baza nie działa.")),
    )

    message, _, _ = chat.run_chat(db_session, "Zupa", None)

    assert interactions.calls[1]["input"][0]["is_error"] is True
    assert message == "Baza nie działa."


def test_run_chat_wraps_gemini_errors(db_session, monkeypatch):
    def fail(**params):
        raise ValueError("No API key was provided.")

    monkeypatch.setattr(gemini, "get_client", lambda: SimpleNamespace(interactions=SimpleNamespace(create=fail)))

    with pytest.raises(gemini.AIServiceError):
        chat.run_chat(db_session, "Hej", None)


def test_run_chat_falls_back_on_invalid_json(db_session, fake_gemini):
    fake_gemini(interaction("i-1", output_text="not json"))

    message, recipes, interaction_id = chat.run_chat(db_session, "Hej", None)

    assert (message, recipes, interaction_id) == (chat.FALLBACK_MESSAGE, [], "i-1")


def names(results):
    return [r["title"] for r in results]


def search(db, **kw):
    return names(recipe_search.search_recipes(db, **kw))


def test_search_matches_all_words_in_name_or_ingredients(db_session):
    make_recipe(db_session, "Kurczak z ryżem", ingredients=["450 g piersi z kurczaka", "ryż"])
    make_recipe(db_session, "Kurczak w cytrynie", ingredients=["1 kurczak", "1 cytryna"])
    make_recipe(db_session, "Sałatka ryżowa", category="Sałatki", ingredients=["1 szklanka RYŻU"])

    assert search(db_session, query="kurcza ryż") == ["Kurczak z ryżem"]
    assert search(db_session, query="ryż") == ["Kurczak z ryżem", "Sałatka ryżowa"]
    assert search(db_session, query="100%") == []


def test_search_matches_polish_capitals_and_letters_case_insensitively(db_session):
    make_recipe(db_session, "Żurek", ingredients=["ŻÓŁTKO"])

    assert search(db_session, query="żurek") == ["Żurek"]
    assert search(db_session, query="ŻÓŁTK") == ["Żurek"]


def test_search_filters_macros_category_and_excluded_ingredients(db_session):
    make_recipe(db_session, "Stek", category="Mięso i drób", ingredients=["1 stek wołowy"],
                protein=Decimal(40), kcal=Decimal(600))
    make_recipe(db_session, "Miska z tofu", ingredients=["200 g tofu", "ryż"], protein=Decimal(25), kcal=Decimal(450))
    make_recipe(db_session, "Sałatka z boczkiem", category="Sałatki", ingredients=["boczek"], protein=Decimal(30),
                kcal=Decimal(300))

    assert search(db_session, min_protein=30) == ["Sałatka z boczkiem", "Stek"]
    assert search(db_session, max_calories=500) == ["Miska z tofu", "Sałatka z boczkiem"]
    assert search(db_session, category="mięso i drób") == ["Stek"]
    assert search(db_session, exclude_ingredients=["Woł", "boczek", " "]) == ["Miska z tofu"]


def test_search_skips_sweets_unless_the_category_is_given(db_session):
    make_recipe(db_session, "Brownie", category="Desery")
    make_recipe(db_session, "Koktajl", category="Napoje")
    make_recipe(db_session, "Zupa", category=None)
    make_recipe(db_session, "Omlet", category="Śniadania")
    make_recipe(db_session, "Zepsute", category="Inne", kcal=Decimal(0))

    assert search(db_session) == ["Omlet", "Zupa"]
    assert search(db_session, category="Desery") == ["Brownie"]
    assert search(db_session, category="napoje") == ["Koktajl"]
    assert search(db_session, category="śniadania") == ["Omlet"]
    assert search(db_session, category="  ") == ["Omlet", "Zupa"]


def test_search_finds_recipes_without_a_category(db_session):
    make_recipe(db_session, "Zupa pomidorowa", category=None, ingredients=["pomidory"])

    assert search(db_session, query="pomidor") == ["Zupa pomidorowa"]
    assert search(db_session, query="pomidor", exclude_ingredients=["ser"]) == ["Zupa pomidorowa"]


def test_search_ignores_the_category_path(db_session):
    make_recipe(db_session, "Omlet", category="Śniadania", category_path="Napoje")

    assert search(db_session, category="napoje") == []
    assert search(db_session) == ["Omlet"]


def test_search_ranks_name_matches_first(db_session):
    make_recipe(db_session, "Gulasz jagnięcy", ingredients=["2 szklanki bulionu z kurczaka"], rating=Decimal(5))
    make_recipe(db_session, "Curry z kurczakiem", ingredients=["kurczak"], rating=Decimal(4))

    assert search(db_session, query="kurcza") == ["Curry z kurczakiem", "Gulasz jagnięcy"]


def test_search_orders_by_rating_with_the_default_for_missing_ones(db_session):
    make_recipe(db_session, "B", rating=Decimal("4.9"))
    make_recipe(db_session, "A")
    make_recipe(db_session, "C", rating=Decimal("3.0"))
    make_recipe(db_session, "D", rating=Decimal("4.5"))

    assert search(db_session) == ["B", "A", "D", "C"]
    assert search(db_session, limit=1) == ["B"]


def test_search_excludes_dairy_by_polish_stems(db_session):
    for name, ingredient in [("Owsianka", "240 ml mleka"), ("Zapiekanka", "50 g sera żółtego"),
                             ("Puree", "45 g masła"), ("Zupa krem", "60 ml śmietany")]:
        make_recipe(db_session, name, ingredients=(ingredient,))
    make_recipe(db_session, "Kurczak z ryżem", ingredients=("450 g piersi z kurczaka", "ryż"))

    found = recipe_search.search_recipes(
        db_session, exclude_ingredients=["mlek", "mlecz", "ser", "masł", "śmiet", "jogurt"])

    assert [r["title"] for r in found] == ["Kurczak z ryżem"]


ALLERGEN_LINES = {
    "wegetariańska": ["450 g piersi z kurczaka", "200 g mielonej wołowiny", "100 g boczku", "2 filety z dorsza",
                      "150 g łososia", "kaczka", "300 g jagnięciny", "200 g cielęciny", "80 g salami",
                      "100 g krewetek", "puszka tuńczyka", "mięso mielone", "porcja drobiu", "200 g małży",
                      "krab", "kawałek indyka", "2 plastry szynki", "kiełbasa", "bekon", "wieprzowina",
                      "100 g pancetty", "2 anchois", "tilapia", "homar", "prosciutto"],
    "bez laktozy": ["240 ml mleka", "100 g mozzarelli", "100 g parmezanu", "200 g fety", "ricotta",
                    "200 ml maślanki", "2 łyżki masła", "100 g sera żółtego", "30 g cheddara", "200 g mascarpone",
                    "250 g twarogu", "kefir", "gorgonzola", "halloumi", "ser brie", "60 ml śmietany",
                    "jogurt grecki"],
    "bez glutenu": ["200 g makaronu", "2 kromki chleba", "2 bułek", "1 bułka tarta", "100 g mąki pszennej",
                    "200 g mączki", "4 tortille", "kuskus", "kasza bulgur", "kasza jęczmienna", "chleb żytni",
                    "panierka", "krakersy", "ciasto francuskie", "2 łyżki sosu sojowego", "makaron penne",
                    "spaghetti", "kasza manna"],
    "bez jaj": ["2 jajka", "3 żółtka", "2 białka", "2 łyżki majonezu", "jaja przepiórcze"],
    "bez orzechów": ["50 g orzeszków ziemnych", "30 g migdałów", "garść orzechów włoskich", "orzechy pekan",
                     "30 g pistacji", "orzechy nerkowca", "orzechy makadamia", "masło orzechowe",
                     "orzechy laskowe", "olej arachidowy"],
}

PLAIN_LINES = ["200 g ryżu", "2 marchewki", "1 łyżka oliwy z oliwek", "1 cebula", "sól", "pieprz",
               "natka pietruszki", "1 ząbek czosnku", "2 pomidory", "drobno posiekany szczypiorek",
               "1 łyżka oleju rzepakowego", "200 g ziemniaków", "100 g brokułów", "1 cukinia"]


@pytest.mark.parametrize("diet", list(ALLERGEN_LINES))
def test_diet_stems_hide_inflected_allergen_lines_and_keep_plain_dishes(db_session, diet):
    for i, line in enumerate(ALLERGEN_LINES[diet]):
        make_recipe(db_session, f"Z alergenem {i}", ingredients=("200 g ryżu", line))
    make_recipe(db_session, "Prosty ryż", ingredients=PLAIN_LINES)

    assert search(db_session, exclude_ingredients=list(diets.DIETS[diet])) == ["Prosty ryż"]


def test_diet_stems_come_from_one_constant_that_covers_the_brief():
    brief = {
        "wegetariańska": "kurcza indyk woł wieprz boczek szynk kiełbas bekon ryb łoso tuńczyk krewet mięs",
        "bez laktozy": "mlek mlecz ser masł śmiet jogurt",
        "bez glutenu": "mąk pszen makaron chleb bułk",
        "bez jaj": "jaj",
        "bez orzechów": "orzech migdał",
    }
    assert set(diets.DIETS) == set(brief)
    for diet, stems in brief.items():
        assert set(stems.split()) <= set(diets.DIETS[diet])


def test_system_prompt_lists_every_diet_stem_and_the_polish_database_rules():
    for stems in diets.DIETS.values():
        for stem in stems:
            assert stem in chat.SYSTEM_PROMPT
    assert "po polsku" in chat.SYSTEM_PROMPT
    assert "około tysiąca przepisów po polsku" in chat.SYSTEM_PROMPT
    assert "title" not in chat.SYSTEM_PROMPT
    assert "sprawdzić skład" in chat.SYSTEM_PROMPT


def test_search_tool_lists_all_categories_in_polish():
    description = json.dumps(chat.SEARCH_RECIPES_TOOL, ensure_ascii=False)

    for category in CATEGORIES:
        assert category in description
    assert "English" not in description
    assert "Breakfast" not in description
    assert "best effort" not in description
    assert "przybliżone" in description
    assert all(category in CATEGORIES for category in SWEET_CATEGORIES)


def test_search_returns_each_name_once(db_session):
    make_recipe(db_session, "Chleb bananowy")
    r = Recipe(name="Chleb bananowy", source=RecipeSource.kaggle, external_id="dup", servings=1,
               ingredients_text=[], directions="d", kcal=1, protein=1, fat=1, carbs=1, fiber=1)
    db_session.add(r)
    db_session.commit()

    assert names(recipe_search.search_recipes(db_session)) == ["Chleb bananowy"]


def test_run_chat_answers_without_tools_after_the_last_search_round(db_session, fake_gemini, monkeypatch):
    # A model that keeps searching must still get to answer instead of FALLBACK_MESSAGE.
    monkeypatch.setattr(recipe_search, "search_recipes", lambda db, **kw: [])
    search = interaction("i", [function_call({"query": "owsianka"})])
    gemini = fake_gemini(*[search] * chat.MAX_TOOL_ROUNDS, interaction("last", output_text=answer()))

    message, recipes, interaction_id = chat.run_chat(db_session, "Śniadanie?", None)

    assert (message, recipes, interaction_id) == ("Proszę!", [], "last")
    assert len(gemini.calls) == chat.MAX_TOOL_ROUNDS + 1
    assert all("tools" in call for call in gemini.calls[:-1])
    assert "tools" not in gemini.calls[-1]


def test_chat_releases_the_connection_while_gemini_answers(client, auth, db_session, monkeypatch):
    responses = [
        interaction("i-1", [function_call({"query": "płatki"})]),
        interaction("i-2", output_text=answer()),
    ]
    open_transactions = []

    def create(**params):
        open_transactions.append(db_session.in_transaction())
        return responses.pop(0)

    fake = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(gemini, "get_client", lambda: fake)

    assert client.post("/chat", headers=auth, json={"message": "Owsianka"}).status_code == 200
    assert open_transactions == [False, False]


@pytest.mark.parametrize("arguments", [
    {"query": None}, {"query": ["płatki"]}, {"category": None}, {"exclude_ingredients": [1]},
])
def test_run_chat_returns_malformed_arguments_to_the_model(db_session, fake_gemini, arguments):
    interactions = fake_gemini(
        interaction("i-1", [function_call(arguments)]),
        interaction("i-2", output_text=answer()),
    )

    chat.run_chat(db_session, "Owsianka", None)

    assert interactions.calls[1]["input"][0]["is_error"] is True
