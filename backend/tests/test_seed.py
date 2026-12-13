import csv
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from calobyte.catalog.models import Product, ProductSource, Recipe, RecipeSource
from seed.load import load_catalog
from seed.prepare import PRODUCT_COLUMNS
from seed.translate import RECIPE_COLUMNS


def _write(path: Path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def _product(i, **kw):
    row = {"external_id": str(i), "name": f"Produkt {i}", "name_en": f"Product {i}",
           "kcal": "100", "protein": "4.8", "fat": "1", "carbs": "20", "fiber": "2",
           "unit_weights_json": json.dumps({"piece": 150})}
    row.update(kw)
    return row


def _recipe(i, **kw):
    row = {"external_id": str(i), "name": f"Przepis {i}", "category": "Desserts",
           "category_path": "Desserts/Fruit", "servings": "4", "prep_min": "10",
           "cook_min": "", "total_min": "", "ingredients_json": json.dumps(["1 egg", "2 cups, flour"]),
           "directions": "Mix.", "rating": "4.8", "source_url": "http://x/1",
           "kcal": "250.5", "protein": "5", "fat": "6", "carbs": "30", "fiber": "1",
           "name_en": f"Recipe {i}", "image_url": f"http://img/{i}.jpg",
           "ingredients_details_json": json.dumps(
               [{"amount": 2, "unit": "szklanki", "name": "mąka"}], ensure_ascii=False),
           "meal_types_json": json.dumps(["lunch", "dinner"]),
           "unit_weights_json": json.dumps({"portion": 300, "cup": 120.5}),
           "macros_estimated": "false"}
    row.update(kw)
    return row


@pytest.fixture
def seed_dir(tmp_path):
    _write(tmp_path / "products.csv", PRODUCT_COLUMNS, [_product(1), _product(2)])
    _write(tmp_path / "recipes.csv", RECIPE_COLUMNS, [_recipe(1), _recipe(2), _recipe(3)])
    return tmp_path


def test_first_run_inserts_all(db_session, seed_dir):
    report = load_catalog(db_session, seed_dir)
    assert (report.products.inserted, report.products.updated, report.products.unchanged) == (2, 0, 0)
    assert (report.recipes.inserted, report.recipes.updated, report.recipes.unchanged) == (3, 0, 0)
    r = db_session.scalars(select(Recipe).where(Recipe.external_id == "1")).one()
    assert r.ingredients_text == ["1 egg", "2 cups, flour"]
    assert r.cook_min is None
    assert r.source == RecipeSource.kaggle


def test_seed_is_idempotent(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    before = {r.external_id: r.updated_at for r in db_session.scalars(select(Recipe))}
    report = load_catalog(db_session, seed_dir)
    assert (report.products.inserted, report.products.updated, report.products.unchanged) == (0, 0, 2)
    assert (report.recipes.inserted, report.recipes.updated, report.recipes.unchanged) == (0, 0, 3)
    db_session.expire_all()
    after = {r.external_id: r.updated_at for r in db_session.scalars(select(Recipe))}
    assert before == after


def test_seed_updates_changed_row_only(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    user_recipe = Recipe(name="Moje", source=RecipeSource.user, servings=1,
                         ingredients_text=[], directions="x", kcal=1, protein=0, fat=0, carbs=0, fiber=0)
    db_session.add(user_recipe)
    db_session.commit()
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS,
           [_recipe(1), _recipe(2, name="Nowa nazwa"), _recipe(3)])
    report = load_catalog(db_session, seed_dir)
    assert (report.recipes.inserted, report.recipes.updated, report.recipes.unchanged) == (0, 1, 2)
    db_session.expire_all()
    assert db_session.scalars(select(Recipe).where(Recipe.external_id == "2")).one().name == "Nowa nazwa"
    assert db_session.get(Recipe, user_recipe.id).name == "Moje"


def test_seed_creates_no_user_records(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    assert db_session.scalars(select(Recipe).where(Recipe.source == RecipeSource.user)).all() == []
    assert db_session.scalars(select(Product).where(Product.source == ProductSource.user)).all() == []


def _user_recipe():
    return Recipe(name="Moje", source=RecipeSource.user, servings=1,
                  ingredients_text=[], directions="x", kcal=1, protein=0, fat=0, carbs=0, fiber=0)


def test_new_columns_are_stored(db_session, seed_dir):
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS,
           [_recipe(1, macros_estimated="true", image_url="", name_en="")])
    load_catalog(db_session, seed_dir)
    r = db_session.scalars(select(Recipe).where(Recipe.external_id == "1")).one()
    assert r.meal_types == ["lunch", "dinner"]
    assert r.unit_weights == {"portion": 300, "cup": 120.5}
    assert r.ingredients == [{"amount": 2, "unit": "szklanki", "name": "mąka"}]
    assert r.macros_estimated is True
    assert r.image_url is None
    assert r.name_en is None
    p = db_session.scalars(select(Product).where(Product.external_id == "1")).one()
    assert p.unit_weights == {"piece": 150}


def test_second_load_is_all_unchanged(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    report = load_catalog(db_session, seed_dir)
    assert (report.products.unchanged, report.products.updated, report.products.removed) == (2, 0, 0)
    assert (report.recipes.unchanged, report.recipes.updated, report.recipes.removed) == (3, 0, 0)
    assert report.recipes.inserted == 0


def test_missing_recipe_is_removed(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    user_recipe = _user_recipe()
    db_session.add(user_recipe)
    db_session.commit()
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS, [_recipe(1), _recipe(3)])
    _write(seed_dir / "products.csv", PRODUCT_COLUMNS, [_product(1)])
    report = load_catalog(db_session, seed_dir)
    assert report.recipes.removed == 1
    assert (report.recipes.inserted, report.recipes.updated, report.recipes.unchanged) == (0, 0, 2)
    assert report.products.removed == 0
    db_session.expire_all()
    ids = {r.external_id for r in db_session.scalars(select(Recipe).where(Recipe.source == RecipeSource.kaggle))}
    assert ids == {"1", "3"}
    assert db_session.get(Recipe, user_recipe.id).name == "Moje"
    assert len(db_session.scalars(select(Product)).all()) == 2


def test_rename_keeps_recipe_id(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    before = db_session.scalars(select(Recipe).where(Recipe.external_id == "2")).one().id
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS,
           [_recipe(1), _recipe(2, name="Zmieniona"), _recipe(3)])
    load_catalog(db_session, seed_dir)
    db_session.expire_all()
    after = db_session.scalars(select(Recipe).where(Recipe.external_id == "2")).one()
    assert (after.id, after.name) == (before, "Zmieniona")


def test_empty_recipes_file_raises_and_writes_nothing(db_session, seed_dir):
    load_catalog(db_session, seed_dir)
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS, [])
    _write(seed_dir / "products.csv", PRODUCT_COLUMNS, [_product(1, name="Zmieniony"), _product(9)])
    with pytest.raises(ValueError, match="recipes.csv"):
        load_catalog(db_session, seed_dir)
    db_session.expire_all()
    assert len(db_session.scalars(select(Recipe)).all()) == 3
    names = {p.external_id: p.name for p in db_session.scalars(select(Product))}
    assert names == {"1": "Produkt 1", "2": "Produkt 2"}


@pytest.mark.parametrize("value", ["", "True", "yes", "0"])
def test_bad_macros_estimated_raises_and_writes_nothing(db_session, seed_dir, value):
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS,
           [_recipe(1), _recipe(2, macros_estimated=value)])
    with pytest.raises(ValueError, match="macros_estimated"):
        load_catalog(db_session, seed_dir)
    assert db_session.scalars(select(Recipe)).all() == []
    assert db_session.scalars(select(Product)).all() == []


def test_failure_while_removing_keeps_previous_recipes(db_session, seed_dir, monkeypatch):
    load_catalog(db_session, seed_dir)
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS,
           [_recipe(1, name="Zmieniona"), _recipe(4)])

    def boom(*args, **kwargs):
        raise RuntimeError("removal failed")

    monkeypatch.setattr("seed.load._remove_missing", boom)
    with pytest.raises(RuntimeError):
        load_catalog(db_session, seed_dir)
    db_session.expire_all()
    rows = {r.external_id: r.name for r in db_session.scalars(select(Recipe))}
    assert rows == {"1": "Przepis 1", "2": "Przepis 2", "3": "Przepis 3"}


def test_main_prints_removed(db_session, seed_dir, monkeypatch, capsys, engine):
    from seed import __main__ as entry
    load_catalog(db_session, seed_dir)
    _write(seed_dir / "recipes.csv", RECIPE_COLUMNS, [_recipe(1)])
    monkeypatch.setattr(entry, "__file__", str(seed_dir / "__main__.py"))
    entry.main()
    out = capsys.readouterr().out
    assert "recipes: inserted=0 updated=0 unchanged=1 removed=2" in out
    assert "products: inserted=0 updated=0 unchanged=2 removed=0" in out
