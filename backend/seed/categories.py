from calobyte.catalog.constants import CATEGORIES

(
    BREAKFAST, MAIN, MEAT, FISH, SOUPS, SALADS, SIDES, SNACKS, BREAD,
    DESSERTS, DRINKS, OTHER,
) = CATEGORIES

CATEGORY_MAP: dict[str, str] = {
    "Breakfast and Brunch": BREAKFAST,
    "Main Dishes": MAIN,
    "Cuisine": MAIN,
    "Everyday Cooking": MAIN,
    "Trusted Brands: Recipes and Tips": MAIN,
    "Holidays and Events Recipes": MAIN,
    "Mexican": MAIN,
    "Meat and Poultry": MEAT,
    "BBQ & Grilling": MEAT,
    "Seafood": FISH,
    "Soups, Stews and Chili Recipes": SOUPS,
    "Soup Recipes": SOUPS,
    "Salad": SALADS,
    "Side Dish": SIDES,
    "Sauces and Condiments": SIDES,
    "Fruits and Vegetables": SIDES,
    "Appetizers and Snacks": SNACKS,
    "Bread": BREAD,
    "Quick Bread Recipes": BREAD,
    "Desserts": DESSERTS,
    "Drinks Recipes": DRINKS,
}

def polish_category(category: str, path: str) -> str:
    text = f"{category} {path}".lower()
    if "dessert" in text:
        return DESSERTS
    if "drink" in text:
        return DRINKS
    return CATEGORY_MAP.get(category, OTHER)
