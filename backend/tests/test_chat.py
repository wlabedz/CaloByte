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


def answer(*picked, message="Proszę!", extra=None):
    return json.dumps({"message": message, "recipes": [
        {"id": str(id), "meal": meal, **(extra or {})} for id, meal in picked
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
        (oatmeal.id, "Śniadanie"), extra={"title": "Protein Oatmeal"},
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


MEAT_LINES = [
    "kurczak", "450 g kurczaka", "2 kurczaki", "6 kurczaków", "1 kurczę", "połowa kurczęcia",
    "indyk", "200 g indyka", "filet z indycząt", "kaczka", "1 kaczka", "udko z kaczki", "2 kaczek",
    "1 gęś", "500 g gęsi", "gęsina", "królik", "1 kg królika", "2 króliki",
    "100 g boczku", "boczek", "2 plastry bekonu", "bekon", "2 plastry szynki", "szynka", "10 plastrów szynek",
    "kiełbasa", "200 g kiełbasy", "2 kiełbas", "kabanos", "2 kabanosy", "parówka", "4 parówki", "6 parówek",
    "chorizo", "80 g salami", "100 g pancetty", "prosciutto", "kotlet", "2 kotlety", "4 kotletów",
    "stek", "200 g steku", "2 steki", "mostek", "schab", "500 g schabu", "polędwica", "300 g polędwicy",
    "2 polędwic", "karkówka", "500 g karkówki", "4 karkówek", "żeberka", "1 kg żeberek", "żeberko",
    "łopatka", "1 kg łopatki", "2 łopatek", "golonka", "2 golonki", "3 golonek",
    "udko", "4 udka", "6 udek", "skrzydełka", "500 g skrzydełek", "pierś", "2 piersi", "4 piersi z kurczaka",
    "wołowina", "500 g wołowiny", "wieprzowina", "300 g wieprzowiny", "jagnięcina", "300 g jagnięciny",
    "baranina", "cielęcina", "200 g cielęciny", "mięso mielone", "500 g mięsa", "mielonka",
    "wątróbka", "300 g wątróbki", "wątroba", "pasztet", "100 g pasztetu", "2 pasztetów", "smalec",
    "2 łyżki smalcu", "słonina", "100 g słoniny", "kaszanka", "kaszanki", "kaszanek", "salceson",
    "100 g salcesonu", "mortadela", "100 g mortadeli", "rosół", "500 ml rosołu", "kostka rosołowa",
    "1 łyżeczka żelatyny", "żelatyna", "galaretka", "1 opakowanie galaretki", "2 galaretki", "dziczyzna", "flaki", "500 g flaków", "wędlina", "200 g wędlin",
    "drób", "500 g drobiu", "mięso drobiowe", "mięso", "boczek wędzony",
    "podroby", "200 g podrobów", "podrób", "podróbki",
]

FISH_LINES = [
    "ryba", "2 filety z ryby", "500 g ryb", "łosoś", "200 g łososia", "4 łososie", "tuńczyk", "puszka tuńczyka",
    "2 tuńczyków", "dorsz", "300 g dorsza", "2 dorsze", "tilapia", "2 filety z tilapii", "anchois",
    "4 filety anchois", "śledź", "3 śledzie", "300 g śledzi", "200 g śledzia", "makrela", "2 makreli",
    "3 makrele", "sardynki", "puszka sardynek", "1 sardynka", "sardele", "4 sardele", "50 g sardeli",
    "karp", "1 kg karpia", "2 karpie", "pstrąg", "2 pstrągi", "4 pstrągów", "1 pstrąga", "mintaj",
    "300 g mintaja", "miruna", "2 filety miruny", "sandacz", "300 g sandacza", "2 sandacze",
    "okoń", "400 g okonia", "3 okonie", "szczupak", "1 kg szczupaka", "węgorz", "200 g węgorza",
    "halibut", "300 g halibuta", "morszczuk", "2 filety morszczuka", "dorada", "2 dorady", "3 dorad",
    "1 dorada", "sola", "2 sola", "flądra", "2 flądry", "400 g flądr", "kawior", "50 g kawioru",
    "ikra", "200 g ikry", "szprotki", "sushi", "surimi", "łosoś wędzony", "sos rybny",
    "anchovy", "6 anchovies", "filet anchovy", "sos Worcestershire", "1 łyżka sosu worcestershire",
    "2 łyżki sosu Worcester",
]

SHELLFISH_LINES = [
    "krewetki", "200 g krewetek", "1 krewetka", "krab", "200 g kraba", "2 kraby", "pałeczki krabowe",
    "homar", "1 homara", "2 homary", "małże", "500 g małży", "mule", "500 g mułów", "1 kg mulami",
    "ostrygi", "6 ostryg", "ostryga", "kalmary", "300 g kalmarów", "kalmar", "przegrzebki",
    "6 przegrzebków", "przegrzebek", "ośmiornica", "300 g ośmiornicy", "2 ośmiornic", "langusta",
    "langustynki", "owoce morza", "300 g owoców morza", "mieszanka owocami morza", "raki",
    "10 raków", "rak", "1 raka", "ślimaki", "20 ślimaków", "scampi", "sepia", "300 g sepii",
]

DAIRY_LINES = [
    "mleko", "240 ml mleka", "szklanka mleka", "mleczko", "masło", "45 g masła", "2 łyżki masła",
    "maślanka", "200 ml maślanki", "maślanką", "ghee", "śmietana", "60 ml śmietany", "2 łyżki śmietan",
    "jogurt", "150 g jogurtu", "kefir", "200 ml kefiru", "twaróg", "250 g twarogu", "ser", "50 g sera żółtego",
    "serek wiejski", "4 plastry serów", "mozzarella", "100 g mozzarelli", "2 kule mozzarelli",
    "parmezan", "50 g parmezanu", "feta", "200 g fety", "ricotta", "100 g ricotty", "cheddar",
    "30 g cheddara", "mascarpone", "200 g mascarpone", "gorgonzola", "gorgonzoli", "halloumi",
    "brie", "ser brie", "camembert", "120 g camemberta", "gouda", "100 g goudy", "ser gouda", "edamer",
    "100 g edamera", "ementaler", "100 g ementalera", "emmentaler", "emmentalera", "oscypek",
    "1 oscypek", "2 oscypki", "100 g oscypka", "oscypków", "bryndza", "100 g bryndzy", "skyr",
    "150 g skyru", "kajmak", "2 łyżki kajmaku", "crème fraîche", "150 g crème fraîche", "creme fraiche",
    "grana padano", "30 g grana padano", "pecorino", "50 g pecorina", "50 g pecorino", "provolone", "100 g provolone",
    "burrata", "1 burrata", "125 g burraty", "lody", "lody waniliowe", "200 g lodów", "gałka lodów",
    "budyń", "1 opakowanie budyniu", "2 budyniów", "serwatka", "bita śmietana",
]

EGG_LINES = [
    "jajko", "2 jajka", "6 jaj", "jajecznica", "żółtko", "3 żółtka", "6 żółtek", "białko", "2 białka",
    "4 białek", "majonez", "2 łyżki majonezu", "omlet", "1 omlet", "300 g omletu", "beza", "4 bezy",
    "bezy", "bezę", "bezą", "aioli", "2 łyżki aioli",
]

NUT_LINES = [
    "orzech", "garść orzechów", "orzechy włoskie", "50 g orzeszków ziemnych", "orzeszek", "30 g migdałów",
    "migdał", "migdały", "orzechy pekan", "20 pekanów", "pistacje", "30 g pistacji", "pistacja",
    "nerkowiec", "nerkowce", "30 g nerkowców", "orzechy nerkowca", "orzechy makadamia", "makadamia",
    "masło orzechowe", "orzechy laskowe", "olej arachidowy", "fistaszki", "50 g fistaszków", "fistaszek",
    "nugat", "100 g nugatu", "nutella", "2 łyżki nutelli", "praliny", "pralina", "6 pralin", "100 g pralin",
    "gianduja", "100 g gianduji", "amaretti", "50 g amaretti", "amaretto", "2 łyżki amaretto",
    "marcepan", "100 g marcepanu",
]

GLUTEN_LINES = [
    "mąka", "100 g mąki pszennej", "mąka żytnia", "200 g mączki", "mączka", "4 tortille", "tortilla",
    "kuskus", "200 g kuskusu", "bulgur", "kasza bulgur", "jęczmień", "kasza jęczmienna", "płatki jęczmienne",
    "żyto", "chleb żytni", "pszenica", "makaron", "200 g makaronu", "makarony", "penne", "makaron penne",
    "spaghetti", "lasagne", "tagliatelle", "fusilli", "ravioli", "tortellini", "cannelloni",
    "kluski", "200 g klusek", "kluski śląskie", "kopytka", "300 g kopytek", "gnocchi", "300 g gnocchi",
    "chleb", "2 kromki chleba", "bułka", "2 bułki", "2 bułek", "1 bułka tarta", "bułeczki", "4 bułeczek",
    "bagietka", "1 bagietka", "2 bagietki", "2 bagietek", "ciabatta", "2 plastry ciabatty", "focaccia",
    "focaccia z rozmarynem", "pieczywo", "kromka pieczywa", "pieczywa", "grzanki", "garść grzanek",
    "sucharki", "100 g sucharków", "krakersy", "100 g krakersów", "panierka", "bułka do panierowania",
    "panko", "100 g panko", "ciasto francuskie", "kruche ciasto", "2 ciasta", "ciastka", "100 g ciastek",
    "owies", "100 g owsa", "owsianka", "płatki owsiane", "200 g płatków owsianych", "orkisz",
    "200 g orkiszu", "mąka orkiszowa", "otręby", "2 łyżki otrębów", "otręby pszenne", "seitan", "200 g seitanu",
    "semolina", "100 g semoliny", "pęczak", "200 g pęczaku", "kasza pęczak", "pęczaków",
    "naleśnik", "4 naleśniki", "6 naleśników", "pierogi", "pieróg", "20 pierogów", "pierożki", "10 pierożków",
    "uszka", "10 uszek", "uszka z grzybami", "pizza", "spód do pizzy", "1 pizza", "rogal", "2 rogale",
    "4 rogali", "croissant", "2 croissanty", "kajzerka", "2 kajzerki", "3 kajzerek", "paluszki",
    "paluszki rybne", "100 g paluszków", "wafle", "wafel", "200 g wafli", "pączek", "4 pączki", "6 pączków",
    "strudel", "300 g strudla", "piwo", "250 ml piwa", "słód", "200 g słodu", "200 g słodów", "ekstrakt słodowy",
    "2 łyżki sosu sojowego", "sos sojowy", "łyżka sosem sojowym", "marynata w sosie sojowym",
    "2 łyżki sosów sojowych", "tamari", "pita", "2 pity", "chleb pita", "kasza manna", "200 g kaszy manny",
    "herbatniki", "200 g pokruszonych herbatników maślanych", "1 herbatnik", "biszkopt", "300 g biszkoptu",
    "biszkopty", "6 biszkoptów", "gotowy spód do tarty", "1 spód do pizzy", "spod tarty",
]

EXTRA_LINES = {
    "bez soi": ["soja", "200 g soi", "mleko sojowe", "olej sojowy", "tofu", "200 g tofu", "miso", "2 łyżki miso",
                "tempeh", "200 g tempehu", "edamame", "200 g edamame", "sos sojowy", "natto"],
    "bez sezamu": ["sezam", "2 łyżki sezamu", "olej sezamowy", "tahini", "2 łyżki tahini", "hummus",
                   "200 g hummusu", "chałwa", "100 g chałwy", "50 g chałw", "bułka z sezamem"],
    "bez selera": ["seler", "100 g selera", "seler naciowy", "2 selery", "2 selerów", "korzeń selera"],
    "bez gorczycy": ["gorczyca", "łyżeczka gorczycy", "musztarda", "2 łyżki musztardy", "musztarda dijon",
                     "3 musztard", "ziarna gorczycy"],
}

HONEY_LINES = ["miód", "2 łyżki miodu", "miodem", "miodzie", "miód akacjowy"]

ALLERGEN_LINES = {
    "wegetariańska": MEAT_LINES + FISH_LINES + SHELLFISH_LINES,
    "wegańska": MEAT_LINES + FISH_LINES + SHELLFISH_LINES + DAIRY_LINES + EGG_LINES + HONEY_LINES,
    "bez laktozy": DAIRY_LINES,
    "bez glutenu": GLUTEN_LINES,
    "bez jaj": EGG_LINES,
    "bez orzechów": NUT_LINES,
    "bez ryb": FISH_LINES,
    "bez skorupiaków i mięczaków": SHELLFISH_LINES,
    **EXTRA_LINES,
}

PLAIN_LINES = [
    "200 g ryżu", "300 g ryżu", "2 marchewki", "1 łyżka oliwy z oliwek", "oliwa z oliwek", "1 cebula", "sól",
    "pieprz", "1 łyżeczka pieprzu mielonego", "natka pietruszki", "1 pęczek pietruszki", "1 pęczek koperku",
    "1 ząbek czosnku", "2 ząbki czosnku", "2 pomidory", "1 puszka pomidorów", "400 g fasoli", "fasola",
    "1 szczypta soli", "drobno posiekany szczypiorek", "1 łyżka oleju rzepakowego", "200 g ziemniaków",
    "100 g brokułów", "1 cukinia", "1 łyżka octu balsamicznego", "bezglutenowy", "1 gęsty sos pomidorowy",
    "2 łyżki wody", "sok z cytryny", "1 papryka", "pęczek rzodkiewek", "1 ogórek", "kasza gryczana",
    "200 g soczewicy", "1 awokado", "szpinak", "garść rukoli",
]


def shown_lines(db, diet, lines):
    db.add_all(
        Recipe(name=f"R{i:04d}", source=RecipeSource.kaggle, external_id=f"p-{i}", servings=2,
               ingredients_text=[line], directions="d", kcal=400, protein=20, fat=10, carbs=50, fiber=3)
        for i, line in enumerate(lines)
    )
    db.commit()
    found = recipe_search.search_recipes(db, diets=[diet], limit=len(lines))
    return {lines[int(r["title"][1:])] for r in found}


@pytest.mark.parametrize("diet", list(ALLERGEN_LINES))
def test_diet_stems_hide_nominative_genitive_and_plural_forms(db_session, diet):
    lines = ALLERGEN_LINES[diet]

    assert sorted(shown_lines(db_session, diet, lines)) == []


@pytest.mark.parametrize("diet", list(diets.DIETS))
def test_diet_stems_leave_everyday_plain_ingredients_alone(db_session, diet):
    assert shown_lines(db_session, diet, PLAIN_LINES) == set(PLAIN_LINES)


PUNCTUATED_LINES = [
    ("bez jaj", ["(beza)", "/beza", '"beza"', "'beza'", "beza.", "beza,", "beza;", "beza:", "–beza",
                 "—beza", "+beza", "*beza*", "[beza]", "„beza”", "deser-beza", "100\u00a0g\u00a0bezy"]),
    ("bez ryb", ["(ikra)", "sałatka-ikra", "100\u00a0g\u00a0ikry", "sałatka/ikra", "składnik: ikra"]),
    ("bez soi", ["mleko/soi", "(soi)", "ser,soi"]),
    ("bez glutenu", ["(pita)", "kasza (pity)", "„uszka”", "chleb\npita", "zupa\t uszka", "«uszka»",
                    "kasza\u2011pity", "•uszka", "zupa • uszka", "zupa\u2009uszka", "zupa\u200auszka",
                    "zupa\u2010uszka", "zupa\u2212uszka", "zupa!uszka", "zupa?uszka", "zupa&uszka",
                    "zupa|uszka", "zupa…uszka"]),
    ("bez skorupiaków i mięczaków", ["/rak", "(rak)", "zupa-rak"]),
    ("wegetariańska", ["(podroby)", "100 g podrobów", "podróbki", "(anchovy)", "5 anchovy"]),
]


@pytest.mark.parametrize("diet,lines", PUNCTUATED_LINES, ids=[d for d, _ in PUNCTUATED_LINES])
def test_word_start_stems_match_after_punctuation_and_odd_whitespace(db_session, diet, lines):
    assert shown_lines(db_session, diet, lines) == set()


def test_word_start_stems_do_not_match_inside_everyday_words(db_session):
    lines = ["1 puszka pomidorów", "(puszka)", "400 g fasoli", "fasola (czerwona)", "solone kapary",
             "1 szczypta soli", "1 pęczek pietruszki", "konfitura z niespodzianką"]
    for diet in ("bez glutenu", "bez ryb", "wegetariańska", "bez skorupiaków i mięczaków"):
        assert shown_lines(db_session, diet, lines) == set(lines)
        db_session.query(Recipe).delete()
        db_session.commit()


def test_excluded_words_from_the_model_ignore_punctuation_like_the_haystack(db_session):
    make_recipe(db_session, "Napój 1", ingredients=("1 l Coca-Cola",))
    make_recipe(db_session, "Napój 2", ingredients=("1 l coca cola",))
    make_recipe(db_session, "Napój 3", ingredients=("1 l COCA  –  COLA",))
    make_recipe(db_session, "Woda", ingredients=("1 l wody",))
    make_recipe(db_session, "Mleko 50", ingredients=("mleko 50% tłuszczu",))
    make_recipe(db_session, "Zupa 500", ingredients=("500 g jarzyn",))

    assert search(db_session, exclude_ingredients=["coca-cola"]) == ["Mleko 50", "Woda", "Zupa 500"]
    assert search(db_session, exclude_ingredients=["Coca Cola"]) == ["Mleko 50", "Woda", "Zupa 500"]
    assert search(db_session, exclude_ingredients=["(coca-cola)"]) == ["Mleko 50", "Woda", "Zupa 500"]
    assert search(db_session, exclude_ingredients=["50%"]) == ["Napój 1", "Napój 2", "Napój 3", "Woda", "Zupa 500"]
    assert search(db_session, exclude_ingredients=["-", " . ", "()"]) == [
        "Mleko 50", "Napój 1", "Napój 2", "Napój 3", "Woda", "Zupa 500"]


@pytest.mark.parametrize("diet_names", [[], ["bez jaj"], ["wegańska"], list(diets.DIETS)])
def test_search_normalises_the_text_once_per_recipe_however_many_diets_are_given(
    db_session, count_queries, diet_names
):
    make_recipe(db_session, "Zupa", ingredients=("woda",))

    with count_queries() as statements:
        search(db_session, diets=diet_names, exclude_ingredients=["kiwi", "coca-cola"])

    assert len(statements) == 1
    assert statements[0].lower().count("regexp_replace(") == 1
    assert "materialized" in statements[0].lower()


def test_search_without_exclusions_keeps_the_plain_query(db_session, count_queries):
    make_recipe(db_session, "Zupa", ingredients=("woda",))

    with count_queries() as statements:
        search(db_session, query="zupa", exclude_ingredients=[" - "])

    assert len(statements) == 1
    assert "regexp_replace" not in statements[0].lower()
    assert "with" not in statements[0].lower().split("select")[0]


def test_reviewed_allergen_dishes_are_hidden_by_their_diets(db_session):
    for name, line in [("Sernik na zimno", "200 g pokruszonych herbatników maślanych"),
                       ("Tiramisu", "200 g biszkoptów"), ("Tarta owocowa", "1 gotowy spód do tarty"),
                       ("Gulasz", "1 łyżka sosu Worcestershire"), ("Deser", "1 opakowanie galaretki")]:
        make_recipe(db_session, name, ingredients=("ryż", line))
    make_recipe(db_session, "Ryż", ingredients=("ryż",))

    assert search(db_session, diets=["bez glutenu"]) == ["Deser", "Gulasz", "Ryż"]
    assert search(db_session, diets=["bez ryb"]) == [
        "Deser", "Ryż", "Sernik na zimno", "Tarta owocowa", "Tiramisu"]
    assert search(db_session, diets=["wegetariańska"]) == [
        "Ryż", "Sernik na zimno", "Tarta owocowa", "Tiramisu"]
    assert search(db_session, diets=["wegańska"]) == ["Ryż", "Tarta owocowa", "Tiramisu"]


def test_a_single_excluded_word_given_as_a_string_is_not_split_into_letters(db_session):
    make_recipe(db_session, "Owsianka", ingredients=("240 ml mleka",))
    make_recipe(db_session, "Sałatka", ingredients=("2 kiwi",))

    assert search(db_session, exclude_ingredients="kiwi") == ["Owsianka"]
    assert search(db_session, exclude_ingredients="Mlek") == ["Sałatka"]


def test_a_single_diet_name_given_as_a_string_is_a_one_element_list(db_session):
    make_recipe(db_session, "Owsianka", ingredients=("240 ml mleka",))
    make_recipe(db_session, "Ryż", ingredients=("ryż",))

    assert search(db_session, diets="bez laktozy") == ["Ryż"]
    with pytest.raises(diets.UnknownDietError):
        recipe_search.search_recipes(db_session, diets="keto")


def test_every_diet_has_a_probe_list():
    assert set(ALLERGEN_LINES) == set(diets.DIETS)


def test_vegetarian_and_vegan_are_composed_from_shared_stems():
    assert set(diets.DIETS["wegetariańska"]) >= set(diets.DIETS["bez ryb"])
    assert set(diets.DIETS["wegetariańska"]) >= set(diets.DIETS["bez skorupiaków i mięczaków"])
    for diet in ("wegetariańska", "bez laktozy", "bez jaj"):
        assert set(diets.DIETS["wegańska"]) >= set(diets.DIETS[diet])
    for stems in diets.DIETS.values():
        assert len(stems) == len(set(stems))


def test_search_applies_every_stem_of_the_named_diets(db_session):
    for name, line in [("Owsianka", "240 ml mleka"), ("Jajecznica", "3 jajka"), ("Gulasz", "300 g wołowiny"),
                       ("Makaron", "200 g makaronu"), ("Sernik", "500 g twarogu")]:
        make_recipe(db_session, name, ingredients=("ryż", line))
    make_recipe(db_session, "Prosty ryż", ingredients=PLAIN_LINES)

    assert search(db_session, diets=["bez laktozy"]) == ["Gulasz", "Jajecznica", "Makaron", "Prosty ryż"]
    assert search(db_session, diets=["bez laktozy", "bez jaj"]) == ["Gulasz", "Makaron", "Prosty ryż"]
    assert search(db_session, diets=["wegańska"]) == ["Makaron", "Prosty ryż"]
    assert search(db_session, diets=["wegańska", "bez glutenu"]) == ["Prosty ryż"]
    assert search(db_session, diets=["bez glutenu"], exclude_ingredients=["wołow"]) == [
        "Jajecznica", "Prosty ryż", "Sernik"]


def test_search_matches_stems_at_the_start_of_a_name_and_of_a_word(db_session):
    make_recipe(db_session, "Uszka z grzybami", ingredients=("1 puszka pomidorów",))
    make_recipe(db_session, "Zupa", ingredients=("1 puszka pomidorów", "fasola"))

    assert search(db_session, diets=["bez glutenu"]) == ["Zupa"]
    assert search(db_session, diets=["wegetariańska"]) == ["Uszka z grzybami", "Zupa"]


def test_search_rejects_unknown_diets_with_the_allowed_names(db_session):
    with pytest.raises(diets.UnknownDietError) as error:
        recipe_search.search_recipes(db_session, diets=["bez laktozy", "keto"])

    assert "keto" in str(error.value)
    for diet in diets.DIETS:
        assert diet in str(error.value)


def test_run_chat_returns_an_unknown_diet_to_the_model_as_an_error(db_session, fake_gemini):
    interactions = fake_gemini(
        interaction("i-1", [function_call({"diets": ["keto"]})]),
        interaction("i-2", output_text=answer()),
    )

    chat.run_chat(db_session, "Kolacja keto", None)

    result = interactions.calls[1]["input"][0]
    assert result["is_error"] is True
    assert all(diet in result["result"][0]["text"] for diet in diets.DIETS)


def test_run_chat_filters_by_diets_in_the_database(db_session, fake_gemini):
    make_recipe(db_session, "Owsianka", ingredients=("240 ml mleka",))
    make_recipe(db_session, "Kurczak z ryżem", ingredients=("450 g piersi z kurczaka", "ryż"))
    interactions = fake_gemini(
        interaction("i-1", [function_call({"query": "", "diets": ["bez laktozy"]})]),
        interaction("i-2", output_text=answer()),
    )

    chat.run_chat(db_session, "Kolacja bez nabiału", None)

    result = interactions.calls[1]["input"][0]
    assert result["is_error"] is False
    assert [r["title"] for r in json.loads(result["result"][0]["text"])] == ["Kurczak z ryżem"]


def test_search_tool_offers_the_diets_as_an_enum_of_the_known_names():
    diets_parameter = chat.SEARCH_RECIPES_TOOL["parameters"]["properties"]["diets"]

    assert diets_parameter["type"] == "array"
    assert diets_parameter["items"]["enum"] == list(diets.DIETS)


def test_system_prompt_names_the_diets_and_sends_everything_else_to_exclusions():
    for diet in diets.DIETS:
        assert diet in chat.SYSTEM_PROMPT
    assert "diets" in chat.SYSTEM_PROMPT
    assert "exclude_ingredients" in chat.SYSTEM_PROMPT
    assert "mozzarell" not in chat.SYSTEM_PROMPT
    assert "około tysiąca przepisów po polsku" in chat.SYSTEM_PROMPT
    assert "po polsku" in chat.SYSTEM_PROMPT
    assert "title" not in chat.SYSTEM_PROMPT
    assert "sprawdzić skład" in chat.SYSTEM_PROMPT


def test_system_prompt_maps_dairy_free_wording_to_the_lactose_free_diet():
    line = next(line for line in chat.SYSTEM_PROMPT.splitlines() if "bez nabiału" in line)
    for wording in ("bez nabiału", "bezmleczna", "bez mleka", "bez laktozy"):
        assert wording in line


def test_search_tool_lists_all_categories_in_polish():
    description = json.dumps(chat.SEARCH_RECIPES_TOOL, ensure_ascii=False)

    for category in CATEGORIES:
        assert category in description
    assert "Desery i napoje są pomijane" in description
    assert " i ".join(SWEET_CATEGORIES).lower().capitalize() == "Desery i napoje"
    assert "English" not in description
    assert "Breakfast" not in description
    assert "przybliżone" in description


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
