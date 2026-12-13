import csv
import json
from pathlib import Path

from calobyte.catalog.constants import UNITS

SEED = Path(__file__).parent.parent / "seed"
BREAD_IDS = {"172688", "174924", "172684", "168013"}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _weights(row):
    return json.loads(row["unit_weights_json"])


def test_source_recipes_are_complete():
    rows = read(SEED / "recipes_en.csv")
    assert len(rows) == 960
    assert len({r["source_url"] for r in rows}) == 960
    assert all(r["image_url"].startswith("https://") for r in rows)


def test_products_have_sane_unit_weights():
    for row in read(SEED / "products.csv"):
        weights = _weights(row)
        assert set(weights) <= set(UNITS) - {"g", "portion"}
        assert all(0 < w <= 2000 for w in weights.values())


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
