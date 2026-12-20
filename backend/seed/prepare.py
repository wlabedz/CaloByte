"""One-off script: build cleaned recipes_en.csv and products.csv seed files.

Raw Kaggle / USDA files are read as plain data via csv and never copied.
Usage (from backend/):
  python -m seed.prepare --kaggle <recipes.csv> --out seed
  python -m seed.prepare --usda-dir <SR Legacy dir> --out seed
Recipes are written to <out>/recipes_en.csv (English intermediate file).
"""

import argparse
import csv
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from calobyte.catalog.constants import UNITS
from calobyte.nutrition import kcal_from_macros
from seed.parsing import (
    parse_category,
    parse_minutes,
    parse_nutrition,
    split_ingredients,
)

MAX_PORTION_KCAL = 2500
SOURCE_COLUMNS = [
    "external_id", "name", "category", "category_path", "servings", "prep_min",
    "cook_min", "total_min", "ingredients_json", "directions", "rating",
    "source_url", "kcal", "protein", "fat", "carbs", "fiber", "image_url",
]
PRODUCT_COLUMNS = [
    "external_id", "name", "name_en", "kcal", "protein", "fat", "carbs", "fiber",
    "unit_weights_json",
]
NUTRIENT_IDS = {
    "kcal": "1008", "protein": "1003", "fat": "1004", "carbs": "1005",
    "fiber": "1079",
}

csv.field_size_limit(2**31 - 1)


def _num(value: Decimal) -> str:
    return format(value.normalize(), "f") if value else "0"


def _minutes(text: str) -> str:
    m = parse_minutes(text)
    return "" if m is None else str(m)


def prepare_recipes(kaggle_path: Path, out_path: Path) -> int:
    count = 0
    seen_urls: set[str] = set()
    with open(kaggle_path, newline="", encoding="utf-8") as src, open(
        out_path, "w", newline="", encoding="utf-8"
    ) as dst:
        reader = csv.reader(src)
        header = next(reader)
        idx = {name: i for i, name in enumerate(header)}
        writer = csv.DictWriter(dst, fieldnames=SOURCE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in reader:
            fields = {name: row[i] for name, i in idx.items()}

            def col(name: str, fields: dict[str, str] = fields) -> str:
                return fields[name]

            category, category_path = parse_category(col("cuisine_path"))
            macros = parse_nutrition(col("nutrition"))
            kcal = kcal_from_macros(
                macros["protein"], macros["carbs"], macros["fat"]
            ).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            url = col("url")
            if url in seen_urls or kcal == 0 or kcal > MAX_PORTION_KCAL:
                continue
            seen_urls.add(url)
            writer.writerow({
                "external_id": row[0],
                "name": col("recipe_name").strip(),
                "category": category or "",
                "category_path": category_path or "",
                "servings": col("servings").strip(),
                "prep_min": _minutes(col("prep_time")),
                "cook_min": _minutes(col("cook_time")),
                "total_min": _minutes(col("total_time")),
                "ingredients_json": json.dumps(
                    split_ingredients(col("ingredients")), ensure_ascii=False
                ),
                "directions": col("directions"),
                "rating": col("rating").strip(),
                "source_url": url,
                "kcal": str(kcal),
                "protein": _num(macros["protein"]),
                "fat": _num(macros["fat"]),
                "carbs": _num(macros["carbs"]),
                "fiber": _num(macros["fiber"]),
                "image_url": col("img_src").strip(),
            })
            count += 1
    return count


def _unit_weights_json(fdc_id: str, raw: str | None) -> str:
    allowed = {u for u in UNITS if u not in ("g", "portion")}
    try:
        weights = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        weights = None
    valid = isinstance(weights, dict) and all(
        k in allowed
        and isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
        and v > 0
        for k, v in weights.items()
    )
    if not valid:
        raise ValueError(
            f"fdc_id {fdc_id} has invalid unit_weights_json {raw!r}: expected a "
            f"JSON object with keys from {sorted(allowed)} and numbers above 0"
        )
    return json.dumps(weights, ensure_ascii=False)


def prepare_products(usda_dir: Path, selection_path: Path, out_path: Path) -> int:
    with open(selection_path, newline="", encoding="utf-8") as f:
        selection = list(csv.DictReader(f))
    for r in selection:
        if None in r or r.get("name_pl") is None:
            raise ValueError(
                f"malformed row in {selection_path.name} for fdc_id "
                f"{r.get('fdc_id')}: unquoted comma or missing field"
            )
    wanted = {r["fdc_id"] for r in selection}

    descriptions: dict[str, str] = {}
    with open(usda_dir / "food.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in wanted:
                descriptions[r["fdc_id"]] = r["description"]

    by_nutrient = {v: k for k, v in NUTRIENT_IDS.items()}
    values: dict[str, dict[str, Decimal]] = {}
    with open(usda_dir / "food_nutrient.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in wanted and r["nutrient_id"] in by_nutrient:
                values.setdefault(r["fdc_id"], {})[
                    by_nutrient[r["nutrient_id"]]
                ] = Decimal(r["amount"])

    with open(out_path, "w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=PRODUCT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for r in selection:
            fdc = r["fdc_id"]
            if fdc not in descriptions:
                raise ValueError(f"fdc_id {fdc} not found in USDA food.csv")
            vals = values.get(fdc, {})
            if "kcal" not in vals:
                raise ValueError(f"fdc_id {fdc} has no Energy value")
            writer.writerow({
                "external_id": fdc,
                "name": r["name_pl"],
                "name_en": descriptions[fdc],
                **{k: _num(vals.get(k, Decimal(0))) for k in NUTRIENT_IDS},
                "unit_weights_json": _unit_weights_json(fdc, r.get("unit_weights_json")),
            })
    return len(selection)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaggle", type=Path)
    ap.add_argument("--usda-dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.kaggle is None and args.usda_dir is None:
        ap.error("at least one of --kaggle or --usda-dir is required")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.kaggle is not None:
        n = prepare_recipes(args.kaggle, args.out / "recipes_en.csv")
        print(f"recipes: {n}")
    if args.usda_dir is not None:
        m = prepare_products(
            args.usda_dir, args.out / "usda_selection.csv", args.out / "products.csv"
        )
        print(f"products: {m}")


if __name__ == "__main__":
    main()
