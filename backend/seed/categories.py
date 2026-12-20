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

CATEGORY_OVERRIDES: dict[str, str] = {
    "20": DESSERTS, "26": DESSERTS, "133": DESSERTS, "135": DESSERTS, "147": DESSERTS,
    "149": DESSERTS, "165": DESSERTS, "178": DESSERTS, "179": DESSERTS, "245": DESSERTS,
    "272": DRINKS, "280": DRINKS, "290": DRINKS, "308": DESSERTS, "356": DESSERTS, "401": DESSERTS,
    "412": DESSERTS, "417": DESSERTS, "447": DESSERTS, "453": DESSERTS, "457": DESSERTS,
    "465": DESSERTS, "468": DESSERTS, "470": DESSERTS, "471": DESSERTS, "481": DESSERTS,
    "482": DESSERTS, "483": DESSERTS, "493": DRINKS, "494": DESSERTS, "495": DESSERTS,
    "544": DESSERTS, "626": DESSERTS, "645": DRINKS, "649": DRINKS, "702": DESSERTS, "713": DRINKS,
    "751": DESSERTS, "752": DESSERTS, "772": DESSERTS, "777": DESSERTS, "894": DESSERTS,
    "895": DESSERTS, "916": DESSERTS, "947": DESSERTS, "950": DESSERTS, "951": DESSERTS,
    "960": DESSERTS, "964": DESSERTS, "970": DESSERTS, "974": DESSERTS, "985": DESSERTS,
    "988": DESSERTS, "990": DESSERTS, "995": DESSERTS, "1042": DESSERTS, "1066": DESSERTS,
    "1069": DESSERTS,
}


def polish_category(category: str, path: str) -> str:
    text = f"{category} {path}".lower()
    if "dessert" in text:
        return DESSERTS
    if "drink" in text:
        return DRINKS
    return CATEGORY_MAP.get(category, OTHER)
