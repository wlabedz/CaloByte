DIETS: dict[str, tuple[str, ...]] = {
    "wegetariańska": (
        "kurcza", "kurz", "indyk", "indycz", "kacz", "woł", "wieprz", "jagnię", "baran", "cielę",
        "boczek", "boczk", "bekon", "szynk", "kiełbas", "salami", "pancett",
        "prosciutt", "mięs", "drób",
        "drobiu", "drobiow", "ryb", "łoso", "tuńczyk", "dorsz", "tilapi", "anchois", "krewet",
        "krab", "homar", "małż",
    ),
    "bez laktozy": (
        "mlek", "mlecz", "ser", "masł", "maśl", "ghee", "śmiet", "jogurt", "kefir", "twar",
        "mozzarell", "parmez", "fet", "ricott", "cheddar", "mascarpone", "gorgonzol", "halloumi",
        "brie",
    ),
    "bez glutenu": (
        "mąk", "mącz", "pszen", "żyt", "jęczm", "mann", "makaron", "spaghetti", "penne", "lasagn",
        "tagliatell", "fusilli", "kluski", "chleb", "bułk", "bułek", "tortill", "pita", "kuskus",
        "bulgur", "panier", "krakers", "ciast", "sos sojow", "sosu sojow",
    ),
    "bez jaj": ("jaj", "żółtk", "białk", "majonez"),
    "bez orzechów": (
        "orzech", "orzesz", "arachid", "migdał", "marcepan", "pekan", "pistac", "nerkowc",
        "makadam",
    ),
}


def prompt_rules() -> str:
    return "\n".join(f"  {diet}: {', '.join(stems)}" for diet, stems in DIETS.items())
