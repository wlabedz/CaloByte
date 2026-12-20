import csv
import json

import pytest

from seed.prepare import (
    MAX_PORTION_KCAL,
    PRODUCT_COLUMNS,
    SOURCE_COLUMNS,
    main,
    prepare_products,
    prepare_recipes,
)

KAGGLE_HEADER = [
    "", "recipe_name", "prep_time", "cook_time", "total_time", "servings",
    "yield", "ingredients", "directions", "rating", "url", "cuisine_path",
    "nutrition", "timing", "img_src",
]


def _write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _recipe_row(external_id, url, nutrition, img="http://img", name="Dish"):
    return [
        external_id, name, "", "", "", "2", "", "water", "Boil.", "", url,
        "/Drinks/", nutrition, "", img,
    ]


MACROS = "Total Fat 10g, Total Carbohydrate 20g, Protein 5g, Dietary Fiber 2g"


def test_prepare_recipes(tmp_path):
    src = tmp_path / "kaggle.csv"
    _write(src, KAGGLE_HEADER, [
        ["0", " Apple Pie ", "15 mins", "1 hrs 30 mins", "1 hrs 45 mins", "8",
         "8 servings", "2 cups flour, 1 egg, Salt", "Mix.", "4.5",
         "http://x/1", "/Desserts/Pies/", MACROS, "t", "https://img/1.jpg"],
    ])
    out = tmp_path / "recipes_en.csv"
    assert prepare_recipes(src, out) == 1
    rows = _read(out)
    assert "img_src" not in rows[0]
    assert list(rows[0]) == SOURCE_COLUMNS
    assert SOURCE_COLUMNS[-1] == "image_url"
    r = rows[0]
    assert r["external_id"] == "0"
    assert r["name"] == "Apple Pie"
    assert r["category"] == "Desserts"
    assert r["category_path"] == "Desserts/Pies"
    assert (r["prep_min"], r["cook_min"], r["total_min"]) == ("15", "90", "105")
    assert json.loads(r["ingredients_json"]) == ["2 cups flour", "1 egg, Salt"]
    assert r["kcal"] == "190"
    assert r["source_url"] == "http://x/1"
    assert r["image_url"] == "https://img/1.jpg"


def test_duplicate_url_keeps_first_row(tmp_path):
    src = tmp_path / "kaggle.csv"
    _write(src, KAGGLE_HEADER, [
        _recipe_row("5", "http://x/dup", MACROS, name="First"),
        _recipe_row("9", "http://x/dup", MACROS, name="Second"),
        _recipe_row("7", "http://x/other", MACROS),
    ])
    out = tmp_path / "recipes_en.csv"
    assert prepare_recipes(src, out) == 2
    rows = _read(out)
    assert [r["external_id"] for r in rows] == ["5", "7"]
    assert rows[0]["name"] == "First"


def test_zero_kcal_row_is_dropped(tmp_path):
    src = tmp_path / "kaggle.csv"
    _write(src, KAGGLE_HEADER, [
        _recipe_row("1", "http://x/1", ""),
        _recipe_row("2", "http://x/2", MACROS),
    ])
    out = tmp_path / "recipes_en.csv"
    assert prepare_recipes(src, out) == 1
    assert [r["external_id"] for r in _read(out)] == ["2"]


def test_implausible_portion_kcal_row_is_dropped(tmp_path):
    just_under = "Total Fat 277g, Total Carbohydrate 0g, Protein 0g, Dietary Fiber 0g"
    over = "Total Fat 278g, Total Carbohydrate 0g, Protein 0g, Dietary Fiber 0g"
    assert 277 * 9 <= MAX_PORTION_KCAL < 278 * 9
    src = tmp_path / "kaggle.csv"
    _write(src, KAGGLE_HEADER, [
        _recipe_row("1", "http://x/1", over),
        _recipe_row("2", "http://x/2", just_under),
    ])
    out = tmp_path / "recipes_en.csv"
    assert prepare_recipes(src, out) == 1
    assert [r["external_id"] for r in _read(out)] == ["2"]


def _usda(tmp_path, with_fdc=True):
    d = tmp_path / "usda"
    d.mkdir()
    _write(d / "food.csv", ["fdc_id", "data_type", "description"],
           [["100", "sr_legacy_food", "Apples, raw, with skin"]])
    _write(d / "nutrient.csv", ["id", "name", "unit_name"], [
        ["1008", "Energy", "KCAL"], ["1003", "Protein", "G"],
        ["1004", "Total lipid (fat)", "G"],
        ["1005", "Carbohydrate, by difference", "G"],
        ["1079", "Fiber, total dietary", "G"],
    ])
    _write(d / "food_nutrient.csv", ["id", "fdc_id", "nutrient_id", "amount"], [
        ["1", "100", "1008", "52"], ["2", "100", "1003", "0.26"],
        ["3", "100", "1004", "0.17"], ["4", "100", "1005", "13.8"],
    ])
    return d


SEL = ["fdc_id", "name_pl", "unit_weights_json"]


def test_prepare_products(tmp_path):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    _write(sel, SEL, [["100", "Jabłko", '{"piece": 180, "cup": 125.5}']])
    out = tmp_path / "products.csv"
    prepare_products(d, sel, out)
    rows = _read(out)
    assert rows == [{
        "external_id": "100", "name": "Jabłko", "name_en": "Apples, raw, with skin",
        "kcal": "52", "protein": "0.26", "fat": "0.17", "carbs": "13.8",
        "fiber": "0", "unit_weights_json": '{"piece": 180, "cup": 125.5}',
    }]
    assert list(rows[0]) == PRODUCT_COLUMNS
    assert PRODUCT_COLUMNS[-1] == "unit_weights_json"


def test_missing_fdc_id(tmp_path):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    _write(sel, SEL, [["999", "Nic", "{}"]])
    with pytest.raises(ValueError, match="999"):
        prepare_products(d, sel, tmp_path / "p.csv")


def test_malformed_selection_row(tmp_path):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    sel.write_text("fdc_id,name_pl,unit_weights_json\n100,Mleko 3,25%,{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="100"):
        prepare_products(d, sel, tmp_path / "p.csv")


@pytest.mark.parametrize("raw", [
    None, "", "not json", "[]", "5", '{"bucket": 1}', '{"g": 1}', '{"portion": 100}',
    '{"piece": 0}', '{"piece": -2}', '{"piece": "x"}', '{"piece": true}',
    '{"piece": null}',
])
def test_invalid_unit_weights_raise_with_fdc_id(tmp_path, raw):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    _write(sel, SEL, [["100", "Jabłko", raw if raw is not None else ""]])
    with pytest.raises(ValueError, match="100"):
        prepare_products(d, sel, tmp_path / "p.csv")


def test_missing_unit_weights_column_raises(tmp_path):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    _write(sel, ["fdc_id", "name_pl"], [["100", "Jabłko"]])
    with pytest.raises(ValueError, match="100"):
        prepare_products(d, sel, tmp_path / "p.csv")


def test_empty_unit_weights_object_is_valid(tmp_path):
    d = _usda(tmp_path)
    sel = tmp_path / "sel.csv"
    _write(sel, SEL, [["100", "Jabłko", "{}"]])
    prepare_products(d, sel, tmp_path / "p.csv")
    assert _read(tmp_path / "p.csv")[0]["unit_weights_json"] == "{}"


def test_cli_requires_kaggle_or_usda_dir(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["prepare", "--out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "--kaggle" in capsys.readouterr().err


def test_cli_kaggle_only_writes_recipes_en(tmp_path, monkeypatch):
    src = tmp_path / "kaggle.csv"
    _write(src, KAGGLE_HEADER, [_recipe_row("1", "http://x/1", MACROS)])
    out = tmp_path / "out"
    monkeypatch.setattr(
        "sys.argv", ["prepare", "--kaggle", str(src), "--out", str(out)]
    )
    main()
    assert [p.name for p in out.iterdir()] == ["recipes_en.csv"]
