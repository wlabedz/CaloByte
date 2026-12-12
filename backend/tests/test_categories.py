import csv

import pytest

from calobyte.catalog.constants import CATEGORIES
from seed.categories import CATEGORY_MAP, polish_category


@pytest.mark.parametrize("category, path, expected", [
    ("Breakfast and Brunch", "Breakfast and Brunch/Drinks", "Napoje"),
    ("Cuisine", "Cuisine/Asian/Desserts", "Desery"),
    ("Breakfast and Brunch", "Breakfast and Brunch/Eggs", "Śniadania"),
    ("Soups, Stews and Chili Recipes", "Soups, Stews and Chili Recipes/Stews", "Zupy i gulasze"),
    ("Something new", "Something new", "Inne"),
    ("Desserts", "Desserts/Pies", "Desery"),
    ("BBQ & Grilling", "BBQ & Grilling", "Mięso i drób"),
    ("Mexican", "Mexican", "Dania główne"),
    ("Quick Bread Recipes", "Quick Bread Recipes", "Pieczywo"),
    ("", "", "Inne"),
])
def test_polish_category(category, path, expected):
    assert polish_category(category, path) == expected


def test_all_results_are_known_categories():
    results = {polish_category(name, name) for name in CATEGORY_MAP}
    results |= {polish_category("Unknown", "Unknown")}
    assert results <= set(CATEGORIES)


def test_every_category_in_current_seed_is_mapped():
    with open("seed/recipes.csv", newline="", encoding="utf-8") as f:
        names = {r["category"] for r in csv.DictReader(f)}
    assert len(names) == 21
    assert all(polish_category(n, n) != "Inne" for n in names)
