from decimal import Decimal

CATEGORIES: tuple[str, ...] = (
    "Śniadania",
    "Dania główne",
    "Mięso i drób",
    "Ryby i owoce morza",
    "Zupy i gulasze",
    "Sałatki",
    "Dodatki",
    "Przekąski",
    "Pieczywo",
    "Desery",
    "Napoje",
    "Inne",
)
SWEET_CATEGORIES: tuple[str, ...] = ("Desery", "Napoje")
UNITS: tuple[str, ...] = ("portion", "g", "ml", "piece", "tbsp", "tsp", "cup", "slice")
MEAL_TYPES: tuple[str, ...] = ("breakfast", "lunch", "dinner")
DEFAULT_RATING = Decimal("4.5")
