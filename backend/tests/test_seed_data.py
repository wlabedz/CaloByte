import csv
import json
from pathlib import Path

import pytest

from calobyte.catalog.constants import CATEGORIES, MEAL_TYPES, UNITS
from seed import translate
from seed.categories import CATEGORY_OVERRIDES
from seed.prepare import MAX_PORTION_KCAL

SEED = Path(__file__).parent.parent / "seed"
BREAD_IDS = {"172688", "174924", "172684", "168013"}
LIQUID_IDS = {
    "171267", "171265", "171269", "170874", "170886", "171284", "170894",
    "169098", "174852", "174832", "173647", "173227", "171890",
}
UNTRANSLATED_NAME_IDS = {"713", "959"}
RECIPE_BOUNDS = {
    "portion": (20, 1500), "ml": (0.85, 1.5), "piece": (1, 1500), "slice": (5, 300),
    "tbsp": (3, 30), "tsp": (1, 10), "cup": (50, 400),
}
POLISH_LETTERS = set("ąćęłńóśźż")
BOUNDS = {
    "piece": (1, 400), "slice": (15, 80), "tbsp": (3, 30), "tsp": (1, 10),
    "cup": (50, 400), "ml": (0.85, 1.5),
}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _weights(row):
    return json.loads(row["unit_weights_json"])


def test_source_recipes_are_complete():
    rows = read(SEED / "recipes_en.csv")
    assert len(rows) == 959
    assert len({r["source_url"] for r in rows}) == 959
    assert all(r["image_url"].startswith("https://") for r in rows)


def test_products_have_sane_unit_weights():
    for row in read(SEED / "products.csv"):
        weights = _weights(row)
        assert set(weights) <= set(UNITS) - {"g", "portion"}
        for unit, weight in weights.items():
            low, high = BOUNDS[unit]
            assert low <= weight <= high, (row["name"], unit, weight)


def test_selection_and_products_agree_on_unit_weights():
    selection = {r["fdc_id"]: r for r in read(SEED / "usda_selection.csv")}
    products = read(SEED / "products.csv")
    assert len(products) == len(selection) == 108
    for row in products:
        assert _weights(row) == _weights(selection[row["external_id"]]), row["name"]


def test_slice_only_for_bread():
    for row in read(SEED / "products.csv"):
        assert ("slice" in _weights(row)) == (row["external_id"] in BREAD_IDS), row["name"]


def test_spoon_weights_are_consistent():
    for row in read(SEED / "products.csv"):
        w = _weights(row)
        if "tbsp" in w and "tsp" in w:
            assert 2.25 <= w["tbsp"] / w["tsp"] <= 3.75, row["name"]
        if "cup" in w and "tbsp" in w:
            assert 0.75 <= w["cup"] / (w["tbsp"] * 250 / 15) <= 1.25, row["name"]


def test_ml_weights_are_plausible_densities():
    for row in read(SEED / "products.csv"):
        w = _weights(row)
        if "ml" in w:
            assert 0.85 <= w["ml"] <= 1.5, row["name"]
        if "ml" in w and "cup" in w:
            assert 0.75 <= w["cup"] / (w["ml"] * 250) <= 1.25, row["name"]
        if "ml" in w and "tbsp" in w:
            assert 0.75 <= w["tbsp"] / (w["ml"] * 15) <= 1.25, row["name"]


def test_product_names_match_in_both_files():
    selection = {r["fdc_id"]: r["name_pl"] for r in read(SEED / "usda_selection.csv")}
    products = {r["external_id"]: r["name"] for r in read(SEED / "products.csv")}
    assert selection == products


def test_liquids_have_ml_and_cup():
    products = {r["external_id"]: r for r in read(SEED / "products.csv")}
    for fdc_id in LIQUID_IDS:
        w = _weights(products[fdc_id])
        assert {"ml", "cup"} <= set(w), products[fdc_id]["name"]


def test_enough_products_have_units():
    assert sum(1 for r in read(SEED / "products.csv") if _weights(r)) >= 65


def _max_kcal_per_gram(kcal, fat):
    fat_share = min(1.0, 9 * float(fat) / float(kcal))
    return 4 + 5 * fat_share


@pytest.mark.parametrize("kcal, fat, portion, plausible", [
    ("1191", "0", 150, False),
    ("1191", "10", 150, False),
    ("600", "0", 150, True),
    ("1191", "123", 150, True),
    ("175", "19", 22, True),
    ("175", "19", 15, False),
])
def test_fat_aware_density_limit(kcal, fat, portion, plausible):
    assert (float(kcal) / portion <= _max_kcal_per_gram(kcal, fat)) is plausible


def _recipes():
    return read(SEED / "recipes.csv")


def test_recipes_are_complete_and_unique():
    rows = _recipes()
    assert len(rows) == 959
    assert len({r["source_url"] for r in rows}) == 959
    assert len({r["external_id"] for r in rows}) == 959
    assert set(translate.RECIPE_COLUMNS) <= set(rows[0])
    assert all(r["image_url"].startswith("https://") for r in rows)
    assert all(r["category"] in CATEGORIES for r in rows)
    assert all(float(r["kcal"]) <= MAX_PORTION_KCAL for r in rows)


def test_recipe_text_is_polish():
    rows = _recipes()
    sources = {r["external_id"]: r for r in read(SEED / "recipes_en.csv")}
    for row in rows:
        assert row["name"], row["external_id"]
        assert row["name_en"] == sources[row["external_id"]]["name"], row["external_id"]
        assert json.loads(row["ingredients_json"]) != json.loads(
            sources[row["external_id"]]["ingredients_json"]
        ), row["external_id"]
        assert row["directions"] != sources[row["external_id"]]["directions"], row["external_id"]
    for row in rows:
        if row["external_id"] not in UNTRANSLATED_NAME_IDS:
            assert row["name"] != row["name_en"], row["external_id"]
        assert POLISH_LETTERS & set(row["directions"].lower()), row["external_id"]


def test_recipe_json_columns_are_valid():
    for row in _recipes():
        ingredients = json.loads(row["ingredients_json"])
        details = json.loads(row["ingredients_details_json"])
        assert isinstance(ingredients, list) and ingredients, row["external_id"]
        assert isinstance(details, list) and len(details) == len(ingredients), row["external_id"]
        assert set(json.loads(row["meal_types_json"])) <= set(MEAL_TYPES), row["external_id"]
        weights = json.loads(row["unit_weights_json"])
        assert set(weights) <= set(UNITS), row["external_id"]
        assert "portion" in weights, row["external_id"]
        for unit, weight in weights.items():
            low, high = RECIPE_BOUNDS[unit]
            assert low <= weight <= high, (row["external_id"], unit, weight)
        density = float(row["kcal"]) / weights["portion"]
        assert density <= _max_kcal_per_gram(row["kcal"], row["fat"]), row["external_id"]


def test_translation_cache_has_no_problems():
    assert translate.check(SEED / "recipes_en.csv", SEED / "recipe_translations.jsonl") == []


def test_recipes_csv_is_reproducible_from_sources(tmp_path):
    out = tmp_path / "recipes.csv"
    problems = translate.build(
        SEED / "recipes_en.csv", SEED / "recipe_translations.jsonl", out
    )
    assert problems == []
    assert out.read_bytes() == (SEED / "recipes.csv").read_bytes()


def test_category_overrides_move_sweets_and_drinks_out_of_savoury_categories():
    rows = {r["external_id"]: r for r in _recipes()}
    assert CATEGORY_OVERRIDES["417"] == "Desery"
    assert CATEGORY_OVERRIDES["280"] == "Napoje"
    assert set(CATEGORY_OVERRIDES.values()) == {"Desery", "Napoje"}
    for external_id, category in CATEGORY_OVERRIDES.items():
        row = rows[external_id]
        assert row["category"] == category, external_id
        assert json.loads(row["meal_types_json"]) == [], external_id


def test_almond_flour_is_not_translated_as_sugar():
    row = next(r for r in _recipes() if r["external_id"] == "417")
    assert "100 g blanszowanej mąki migdałowej" in json.loads(row["ingredients_json"])
