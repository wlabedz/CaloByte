import csv
import json
from types import SimpleNamespace

import pytest

from calobyte.core.gemini import AIServiceError
from seed import translate
from seed.prepare import SOURCE_COLUMNS
from seed.translate import (
    RECIPE_COLUMNS as OUT_COLUMNS,
)
from seed.translate import (
    RecipeTranslation,
    build,
    check,
    find_problems,
    find_warnings,
    load_cache,
    run,
    translate_all,
)

SOURCE = {"external_id": "7", "name": "Chicken Soup", "servings": "4",
          "ingredients_json": '["1 cup water", "1 pound chicken"]',
          "kcal": "200", "protein": "20", "fat": "5", "carbs": "10"}


def translation(**kw):
    data = {"external_id": "7", "name": "Rosół", "steps": ["Gotuj w 180°C."],
            "ingredients": [{"amount": 240, "unit": "ml", "name": "woda"},
                            {"amount": 450, "unit": "g", "name": "kurczak"}],
            "meal_types": ["lunch"], "unit_weights": {"portion": 400, "ml": 1}}
    return RecipeTranslation.model_validate({**data, **kw})


def test_good_translation_has_no_problems():
    assert find_problems(SOURCE, translation()) == []


@pytest.mark.parametrize("change", [
    {"ingredients": [{"amount": 240, "unit": "ml", "name": "woda"}]},
    {"steps": ["Piecz w 350°F."]},
    {"steps": ["Dodaj 2 cups mąki."]},
    {"steps": ["Gotuj w 350 degrees F."]},
    {"steps": ["Dodaj 8 OUNCES sera."]},
    {"steps": ["Pokrój na 2 inches."]},
    {"name": ""},
    {"unit_weights": {}},
    {"unit_weights": {"portion": 19}},
    {"unit_weights": {"portion": 1501}},
    {"unit_weights": {"portion": 30}},
    {"unit_weights": {"portion": 400, "bucket": 5}},
    {"unit_weights": {"portion": 400, "g": 1}},
    {"unit_weights": {"portion": 400, "ml": 0}},
    {"unit_weights": {"portion": 400, "ml": -1}},
    {"unit_weights": {"portion": 400, "ml": 250}},
    {"unit_weights": {"portion": 400, "ml": 0.84}},
    {"unit_weights": {"portion": 400, "ml": 1.51}},
    {"meal_types": ["snack"]},
    {"external_id": "8"},
    {"steps": []},
    {"ingredients": [{"amount": 240, "unit": "ml", "name": ""},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 0, "unit": "ml", "name": "woda"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": -2, "unit": "ml", "name": "woda"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 1, "unit": "cups", "name": "woda"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 2, "unit": "tbsp", "name": "oliwy"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 2, "unit": "piece", "name": "jajka"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 1, "unit": "slice", "name": "sera"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 1, "unit": "portion", "name": "sosu"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
    {"ingredients": [{"amount": 1, "unit": "ml", "name": "water cups"},
                     {"amount": 450, "unit": "g", "name": "kurczak"}]},
])
def test_bad_translation_is_reported(change):
    assert find_problems(SOURCE, translation(**change))


def test_boundary_portion_weights_are_accepted():
    assert find_problems(SOURCE, translation(unit_weights={"portion": 35})) == []
    assert find_problems(SOURCE, translation(unit_weights={"portion": 1500})) == []
    source = {**SOURCE, "protein": "1", "fat": "1", "carbs": "1"}
    assert find_problems(source, translation(unit_weights={"portion": 20})) == []


def test_boundary_ml_density_is_accepted():
    assert find_problems(SOURCE, translation(unit_weights={"portion": 400, "ml": 0.85})) == []
    assert find_problems(SOURCE, translation(unit_weights={"portion": 400, "ml": 1.5})) == []


def test_free_polish_ingredient_units_are_fine():
    t = translation(ingredients=[{"amount": 3, "unit": "ząbki", "name": "czosnku"},
                                 {"amount": 2, "unit": "łyżki", "name": "oliwy"}])
    assert find_problems(SOURCE, t) == []


def test_missing_amount_and_unit_are_fine():
    t = translation(ingredients=[{"amount": None, "unit": None, "name": "sól"},
                                 {"amount": 2, "unit": None, "name": "jajka"}])
    assert find_problems(SOURCE, t) == []


def test_english_words_inside_other_words_are_ignored():
    assert find_problems(SOURCE, translation(steps=["Przygotuj cupcake i pinch."])) == []


def test_problem_messages_name_the_problem():
    messages = find_problems(SOURCE, translation(steps=["Piecz w 350°F."], name=""))
    assert len(messages) == 2
    assert all(isinstance(m, str) and m for m in messages)


def test_warning_for_over_1500_kcal():
    assert find_warnings({**SOURCE, "kcal": "1501"})
    assert find_warnings({**SOURCE, "kcal": "1500"}) == []


def write_source(path, count=7, overrides=None):
    rows = []
    for i in range(count):
        row = {c: "" for c in SOURCE_COLUMNS}
        row.update({
            "external_id": str(i), "name": f"Dish {i}", "category": "Soup Recipes",
            "category_path": "Soups/Cream", "servings": "4", "rating": "4.5",
            "ingredients_json": '["1 cup water"]', "directions": "Boil.",
            "source_url": f"http://x/{i}", "kcal": "200", "protein": "20",
            "fat": "5", "carbs": "10", "fiber": "1", "image_url": f"http://img/{i}",
        })
        row.update((overrides or {}).get(i, {}))
        rows.append(row)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SOURCE_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return rows


def good_item(external_id, **kw):
    item = {"external_id": external_id, "name": f"Danie {external_id}",
            "steps": ["Gotuj."], "meal_types": ["lunch"],
            "ingredients": [{"amount": 240, "unit": "ml", "name": "woda"}],
            "unit_weights": {"portion": 300}}
    item.update(kw)
    return item


class FakeGemini:
    def __init__(self, responder):
        self.responder = responder
        self.calls = []

    def __call__(self, **params):
        payload = json.loads(params["input"])
        self.calls.append((params, payload))
        result = self.responder(len(self.calls), payload)
        if isinstance(result, Exception):
            raise result
        if isinstance(result, str):
            return SimpleNamespace(output_text=result)
        return SimpleNamespace(output_text=json.dumps({"translations": result}))


@pytest.fixture
def sleeps(monkeypatch):
    calls = []
    monkeypatch.setattr(translate.time, "sleep", calls.append)
    return calls


def install(monkeypatch, responder):
    fake = FakeGemini(responder)
    monkeypatch.setattr(translate, "create_interaction", fake)
    return fake


def ids_of(payload):
    return [d["id"] for d in payload["dishes"]]


def answer_all(_n, payload):
    return [good_item(i) for i in ids_of(payload)]


def test_translate_all_batches_in_source_order_and_caches(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv")
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", tmp_path / "cache.jsonl", batch_size=3)
    assert [ids_of(p) for _, p in fake.calls] == [["0", "1", "2"], ["3", "4", "5"], ["6"]]
    assert list(load_cache(tmp_path / "cache.jsonl")) == [str(i) for i in range(7)]


def test_request_payload_and_schema(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=1)
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", tmp_path / "cache.jsonl")
    params, payload = fake.calls[0]
    assert payload["dishes"][0] == {
        "id": "0", "name": "Dish 0", "servings": "4", "kcal": "200",
        "protein": "20", "fat": "5", "carbs": "10",
        "ingredients": ["1 cup water"], "directions": "Boil.",
    }
    assert params["system_instruction"]
    assert params["response_format"]["mime_type"] == "application/json"
    schema = params["response_format"]["schema"]
    weights = schema["properties"]["translations"]["items"]["properties"]["unit_weights"]
    assert "g" not in weights["properties"] and "portion" in weights["properties"]
    ingredient_unit = schema["properties"]["translations"]["items"]["properties"][
        "ingredients"]["items"]["properties"]["unit"]
    assert "enum" not in ingredient_unit


def test_second_run_asks_only_for_the_rest(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv")
    cache = tmp_path / "cache.jsonl"

    def failing(n, payload):
        return AIServiceError("quota") if n == 2 else answer_all(n, payload)

    install(monkeypatch, failing)
    with pytest.raises(AIServiceError):
        translate_all(tmp_path / "en.csv", cache, batch_size=3)
    assert list(load_cache(cache)) == ["0", "1", "2"]
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", cache, batch_size=3)
    assert [ids_of(p) for _, p in fake.calls] == [["3", "4", "5"], ["6"]]


def test_invalid_json_caches_nothing(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=2)
    cache = tmp_path / "cache.jsonl"
    install(monkeypatch, lambda n, p: "not json")
    translate_all(tmp_path / "en.csv", cache)
    assert load_cache(cache) == {}


def test_missing_and_unknown_ids(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"
    install(monkeypatch, lambda n, p: [good_item("0"), good_item("99")])
    translate_all(tmp_path / "en.csv", cache)
    assert list(load_cache(cache)) == ["0"]
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", cache)
    assert [ids_of(p) for _, p in fake.calls] == [["1", "2"]]


def test_bad_items_are_asked_again_once_with_problems(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"

    def responder(n, payload):
        if n == 1:
            return [good_item("0"), good_item("1", steps=["Piecz w 350°F."]), good_item("2")]
        return [good_item("1", steps=["Piecz w 180°C."])]

    fake = install(monkeypatch, responder)
    translate_all(tmp_path / "en.csv", cache, batch_size=3)
    assert len(fake.calls) == 2
    second = fake.calls[1][1]
    assert ids_of(second) == ["1"]
    assert second["problems"]["1"]
    assert load_cache(cache)["1"].steps == ["Piecz w 180°C."]


def test_second_answer_with_problems_is_cached_without_looping(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=1)
    cache = tmp_path / "cache.jsonl"
    fake = install(monkeypatch, lambda n, p: [good_item("0", steps=["Piecz w 350°F."])])
    translate_all(tmp_path / "en.csv", cache)
    assert len(fake.calls) == 2
    assert load_cache(cache)["0"].steps == ["Piecz w 350°F."]


def test_failed_second_request_keeps_first_answers(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"

    def responder(n, payload):
        if n == 1:
            return [good_item("0"), good_item("1", steps=["350°F"]), good_item("2")]
        return AIServiceError("down")

    install(monkeypatch, responder)
    with pytest.raises(AIServiceError):
        translate_all(tmp_path / "en.csv", cache, batch_size=3)
    assert sorted(load_cache(cache)) == ["0", "1", "2"]


def test_invalid_second_answer_keeps_first(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=1)
    cache = tmp_path / "cache.jsonl"

    def responder(n, payload):
        return [good_item("0", steps=["350°F"])] if n == 1 else "garbage"

    install(monkeypatch, responder)
    translate_all(tmp_path / "en.csv", cache)
    assert load_cache(cache)["0"].steps == ["350°F"]


def test_pause_between_batches_only(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=7)
    install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", tmp_path / "cache.jsonl", batch_size=3, pause_s=5)
    assert sleeps == [5, 5]


def test_load_cache_missing_file_and_last_line_wins(tmp_path):
    assert load_cache(tmp_path / "none.jsonl") == {}
    path = tmp_path / "cache.jsonl"
    first = translation(name="Pierwszy").model_dump_json()
    second = translation(name="Drugi").model_dump_json()
    path.write_text(f"{first}\n\n{second}\n", encoding="utf-8")
    assert load_cache(path)["7"].name == "Drugi"


def prepare_cache(tmp_path, count=3, source=None, items=None):
    write_source(tmp_path / "en.csv", count=count, overrides=source)
    cache = tmp_path / "cache.jsonl"
    with open(cache, "w", encoding="utf-8") as f:
        for i in range(count):
            item = good_item(str(i), **(items or {}).get(i, {}))
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    return cache


BASE = [c for c in SOURCE_COLUMNS if c != "image_url"]


def test_build_writes_final_csv(tmp_path):
    cache = prepare_cache(tmp_path, count=2)
    out = tmp_path / "recipes.csv"
    assert build(tmp_path / "en.csv", cache, out) == []
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == OUT_COLUMNS
    assert OUT_COLUMNS[: len(BASE)] == BASE
    assert OUT_COLUMNS[len(BASE):] == [
        "name_en", "image_url", "ingredients_details_json", "meal_types_json",
        "unit_weights_json", "macros_estimated",
    ]
    assert [r["external_id"] for r in rows] == ["0", "1"]
    r = rows[1]
    assert r["name"] == "Danie 1"
    assert r["name_en"] == "Dish 1"
    assert r["category"] == "Zupy i gulasze"
    assert r["category_path"] == ""
    assert r["directions"] == "Gotuj."
    assert json.loads(r["ingredients_json"]) == ["240 ml woda"]
    assert json.loads(r["ingredients_details_json"]) == [
        {"amount": 240, "unit": "ml", "name": "woda"}]
    assert json.loads(r["meal_types_json"]) == ["lunch"]
    assert json.loads(r["unit_weights_json"]) == {"portion": 300}
    assert r["macros_estimated"] == "false"
    assert r["image_url"] == "http://img/1"
    assert r["source_url"] == "http://x/1"
    assert (r["kcal"], r["protein"], r["rating"], r["servings"]) == ("200", "20", "4.5", "4")


def test_build_joins_steps_and_formats_ingredients(tmp_path):
    cache = prepare_cache(tmp_path, count=1, items={0: {
        "steps": ["Jeden.", "Dwa."],
        "ingredients": [
            {"amount": 1.5, "unit": "łyżki", "name": "oliwy"},
            {"amount": 2.0, "unit": None, "name": "jajka"},
            {"amount": None, "unit": None, "name": "sól"},
            {"amount": 0.25, "unit": "szklanki", "name": "mąki"},
        ],
    }})
    source = tmp_path / "en.csv"
    with open(source, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows[0]["ingredients_json"] = json.dumps(["a", "b", "c", "d"])
    with open(source, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SOURCE_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    out = tmp_path / "recipes.csv"
    assert build(source, cache, out) == []
    with open(out, newline="", encoding="utf-8") as f:
        r = next(csv.DictReader(f))
    assert r["directions"] == "Jeden.\nDwa."
    assert r["ingredients_json"].startswith('["1,5 łyżki oliwy"')
    assert json.loads(r["ingredients_json"]) == [
        "1,5 łyżki oliwy", "2 jajka", "sól", "0,25 szklanki mąki"]


def test_build_empties_meal_types_for_sweet_categories(tmp_path):
    cache = prepare_cache(tmp_path, count=1, source={0: {"category": "Desserts"}})
    out = tmp_path / "recipes.csv"
    assert build(tmp_path / "en.csv", cache, out) == []
    with open(out, newline="", encoding="utf-8") as f:
        r = next(csv.DictReader(f))
    assert r["category"] == "Desery"
    assert json.loads(r["meal_types_json"]) == []


def test_build_applies_category_overrides_by_external_id(tmp_path, monkeypatch):
    monkeypatch.setattr(translate, "CATEGORY_OVERRIDES", {"1": "Napoje", "2": "Desery"})
    cache = prepare_cache(tmp_path, count=3)
    out = tmp_path / "recipes.csv"
    assert build(tmp_path / "en.csv", cache, out) == []
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [r["category"] for r in rows] == ["Zupy i gulasze", "Napoje", "Desery"]
    assert [json.loads(r["meal_types_json"]) for r in rows] == [["lunch"], [], []]


def test_build_refuses_when_translation_missing(tmp_path):
    cache = prepare_cache(tmp_path, count=3)
    lines = cache.read_text(encoding="utf-8").splitlines()
    cache.write_text("\n".join(lines[:2]) + "\n", encoding="utf-8")
    out = tmp_path / "recipes.csv"
    problems = build(tmp_path / "en.csv", cache, out)
    assert len(problems) == 1 and "2" in problems[0]
    assert not out.exists()


def test_build_refuses_on_problems_and_keeps_existing_output(tmp_path):
    cache = prepare_cache(tmp_path, count=2, items={1: {"steps": ["350°F"]}})
    out = tmp_path / "recipes.csv"
    out.write_text("old", encoding="utf-8")
    problems = build(tmp_path / "en.csv", cache, out)
    assert problems and "1" in problems[0]
    assert out.read_text(encoding="utf-8") == "old"
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".tmp"] == []


def test_build_leaves_old_output_and_no_temp_file_on_write_error(tmp_path, monkeypatch):
    cache = prepare_cache(tmp_path, count=2)
    out = tmp_path / "recipes.csv"
    out.write_text("old", encoding="utf-8")
    opened = []
    real_open = open

    def tracking_open(path, *a, **k):
        opened.append(str(path))
        return real_open(path, *a, **k)

    def boom(self, rows):
        raise RuntimeError("boom")

    monkeypatch.setattr("builtins.open", tracking_open)
    monkeypatch.setattr(translate.csv.DictWriter, "writerows", boom)
    with pytest.raises(RuntimeError):
        build(tmp_path / "en.csv", cache, out)
    assert any(p.endswith(".tmp") for p in opened)
    assert out.read_text(encoding="utf-8") == "old"
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []


def test_build_is_not_blocked_by_warnings(tmp_path):
    cache = prepare_cache(tmp_path, count=1, source={0: {"kcal": "1600"}})
    out = tmp_path / "recipes.csv"
    assert build(tmp_path / "en.csv", cache, out) == []
    assert out.exists()


def test_check_prints_problems_and_warnings_with_dish_name(tmp_path, capsys):
    cache = prepare_cache(
        tmp_path, count=3, source={1: {"kcal": "1600"}}, items={0: {"steps": ["350°F"]}})
    lines = cache.read_text(encoding="utf-8").splitlines()
    cache.write_text("\n".join(lines[:2]) + "\n", encoding="utf-8")
    problems = check(tmp_path / "en.csv", cache)
    out = capsys.readouterr().out
    assert len(problems) == 2
    assert "Dish 0" in out and "Dish 1" in out and "Dish 2" in out
    assert "1500" in out


def test_run_waits_and_resumes_after_service_error(tmp_path, monkeypatch, sleeps, capsys):
    write_source(tmp_path / "en.csv", count=6)
    cache = tmp_path / "cache.jsonl"

    def responder(n, payload):
        return AIServiceError("quota") if n == 2 else answer_all(n, payload)

    install(monkeypatch, responder)
    code = run(tmp_path / "en.csv", cache, batch_size=3, pause_s=5, wait_s=60)
    assert code == 0
    assert len(load_cache(cache)) == 6
    assert 60 in sleeps
    assert "6/6" in capsys.readouterr().out


def test_run_gives_up_after_three_failures_without_progress(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    fake = install(monkeypatch, lambda n, p: AIServiceError("down"))
    code = run(tmp_path / "en.csv", tmp_path / "cache.jsonl", wait_s=60)
    assert code == 1
    assert len(fake.calls) == 3
    assert sleeps.count(60) == 2


def test_run_progress_resets_failure_count(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=9)

    def responder(n, payload):
        if n in (2, 3, 5, 6):
            return AIServiceError("x")
        return answer_all(n, payload)

    install(monkeypatch, responder)
    assert run(tmp_path / "en.csv", tmp_path / "cache.jsonl", batch_size=3, wait_s=60) == 0
    assert len(load_cache(tmp_path / "cache.jsonl")) == 9


NAN_ITEMS = {
    "weights": lambda i: good_item(i, unit_weights={"portion": float("nan")}),
    "amount": lambda i: good_item(
        i, ingredients=[{"amount": float("nan"), "unit": "ml", "name": "woda"}]),
    "infinite": lambda i: good_item(i, unit_weights={"portion": float("inf")}),
}


@pytest.mark.parametrize("kind", list(NAN_ITEMS))
def test_non_finite_first_answer_caches_nothing(tmp_path, monkeypatch, sleeps, kind):
    write_source(tmp_path / "en.csv", count=2)
    cache = tmp_path / "cache.jsonl"
    install(monkeypatch, lambda n, p: [NAN_ITEMS[kind]("0"), good_item("1")])
    translate_all(tmp_path / "en.csv", cache)
    assert load_cache(cache) == {}


@pytest.mark.parametrize("kind", list(NAN_ITEMS))
def test_non_finite_retry_keeps_first_answers(tmp_path, monkeypatch, sleeps, kind):
    write_source(tmp_path / "en.csv", count=1)
    cache = tmp_path / "cache.jsonl"

    def responder(n, payload):
        return [good_item("0", steps=["350°F"])] if n == 1 else [NAN_ITEMS[kind]("0")]

    install(monkeypatch, responder)
    translate_all(tmp_path / "en.csv", cache)
    assert load_cache(cache)["0"].steps == ["350°F"]


@pytest.mark.parametrize("text", [
    "8 oz sera", "2 lb mięsa", "2 lbs mięsa", "1 quart mleka", "2 quarts", "1 pint",
    "2 pints", "1 gallon", "2 gallons", "2 tbsp oliwy", "1 tsp soli", "Piecz w 350 degrees Fahrenheit",
    "Piecz w 350°Fahrenheit", "Piecz w 350 F", "Piecz w 350F", "Piecz w 350 °F", "Add 1 CUP",
])
def test_more_english_measures_are_reported(text):
    assert find_problems(SOURCE, translation(steps=[text]))
    assert find_problems(SOURCE, translation(name=text))


@pytest.mark.parametrize("text", [
    "ketchup", "pinta", "funt", "cupcake", "Piecz w 180°C.", "Dodaj 2 ozdoby", "Fasola 350 g",
    "Przygotuj 5 filetów", "tspy",
])
def test_polish_text_is_not_flagged_as_english_measure(text):
    assert find_problems(SOURCE, translation(steps=[text])) == []


def test_truncated_last_line_is_ignored(tmp_path):
    path = tmp_path / "cache.jsonl"
    good = translation().model_dump_json()
    path.write_text(f"{good}\n" + good[:20], encoding="utf-8")
    assert list(load_cache(path)) == ["7"]


def test_broken_line_in_the_middle_raises_with_line_number(tmp_path):
    path = tmp_path / "cache.jsonl"
    good = translation().model_dump_json()
    path.write_text(f"{good}\n{{broken\n{good}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r":2\b"):
        load_cache(path)


def test_resume_after_truncation_asks_again_and_file_stays_valid(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"
    lines = [json.dumps(good_item(str(i)), ensure_ascii=False) for i in range(2)]
    cache.write_text("\n".join(lines) + "\n" + lines[0][:25], encoding="utf-8")
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", cache)
    assert [ids_of(p) for _, p in fake.calls] == [["2"]]
    assert sorted(load_cache(cache)) == ["0", "1", "2"]
    assert len(cache.read_text(encoding="utf-8").splitlines()) == 3


def test_append_after_complete_line_without_newline(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=2)
    cache = tmp_path / "cache.jsonl"
    cache.write_text(json.dumps(good_item("0"), ensure_ascii=False), encoding="utf-8")
    install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", cache)
    assert sorted(load_cache(cache)) == ["0", "1"]


def test_typo_in_newline_terminated_last_line_raises_and_keeps_file(tmp_path, monkeypatch, sleeps):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"
    good = json.dumps(good_item("0"), ensure_ascii=False)
    cache.write_bytes(f'{good}\n{{"external_id": "1", "name": oops\n'.encode())
    before = cache.read_bytes()
    with pytest.raises(ValueError, match=r":2\b"):
        load_cache(cache)
    fake = install(monkeypatch, answer_all)
    with pytest.raises(ValueError, match=r":2\b"):
        translate_all(tmp_path / "en.csv", cache)
    assert fake.calls == []
    assert cache.read_bytes() == before
    assert not (tmp_path / "cache.jsonl.rejected").exists()


def test_truncated_last_line_is_dropped_printed_and_kept_in_rejected(
    tmp_path, monkeypatch, sleeps, capsys
):
    write_source(tmp_path / "en.csv", count=3)
    cache = tmp_path / "cache.jsonl"
    lines = [json.dumps(good_item(str(i)), ensure_ascii=False) for i in range(2)]
    broken = lines[1][:25]
    cache.write_text(lines[0] + "\n" + broken, encoding="utf-8")
    fake = install(monkeypatch, answer_all)
    translate_all(tmp_path / "en.csv", cache)
    out = capsys.readouterr().out
    assert "cache.jsonl:2" in out and "cache.jsonl.rejected" in out
    assert (tmp_path / "cache.jsonl.rejected").read_text(encoding="utf-8") == broken + "\n"
    assert [ids_of(p) for _, p in fake.calls] == [["1", "2"]]
    assert sorted(load_cache(cache)) == ["0", "1", "2"]


def test_load_cache_reports_truncated_last_line(tmp_path, capsys):
    path = tmp_path / "cache.jsonl"
    good = translation().model_dump_json()
    path.write_text(f"{good}\n" + good[:20], encoding="utf-8")
    assert list(load_cache(path)) == ["7"]
    assert "cache.jsonl:2" in capsys.readouterr().out
    assert path.read_text(encoding="utf-8") == f"{good}\n" + good[:20]
