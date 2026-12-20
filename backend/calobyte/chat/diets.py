class UnknownDietError(ValueError):
    def __init__(self, unknown: list[str]):
        self.unknown = unknown
        super().__init__(
            f"Unknown diets: {', '.join(map(str, unknown))}. Allowed: {', '.join(DIETS)}."
        )


MEAT = (
    "kurcz", "kurz", "indyk", "indycz", "kacz", "gęś", "gęsi", "gęsin", "królik", "woł",
    "wieprz", "jagnię", "baran", "cielę", "dziczyzn", "boczek", "boczk", "bekon", "szynk",
    "szynek", "wędlin", "kiełbas", "kabanos", "parówk", "parówek", "chorizo", "salami",
    "pancett", "prosciutt", "mortadel", "salceson", "kaszank", "kaszanek", "pasztet", "mięs",
    "mielonk", "drób", "podrob", "podrób", "drobiu", "drobiow", "schab", "polędwic", "karkówk",
    "karkówek", "żeber", "łopatk", "łopatek", "golon", " udk", " udek", "skrzydeł", "pierś",
    "piersi", "kotlet", "stek", "wątrób", "wątrob", "flak", "smalec", "smalc", "słonin",
    "rosół", "rosoł", "żelatyn", "galaretk",
)

FISH = (
    "ryb", "łoso", "tuńczyk", "dorsz", "dorad", "tilapi", "anchois", "anchov", "śledź",
    "śledzi", "makrel", "sardyn", "sardel", "karp", "pstrąg", "mintaj", "mirun", "sandacz",
    "okoń", "okoni", "szczupak", "węgorz", "halibut", "morszczuk", " sola", "flądr", "kawior",
    " ikr", "szprot", "sushi", "surimi", "worcester",
)

SHELLFISH = (
    "krewet", "krab", "homar", "langust", "małż", "mule", "mułów", "mulami", "ostryg", "kalmar",
    "przegrzebk", "przegrzebek", "ośmiorn", "owoce morza", "owoców morza", "owocami morza",
    "scampi", "sepi", " rak", "ślimak",
)

DAIRY = (
    "mlek", "mlecz", "masł", "maśl", "maseł", "ghee", "śmiet", "jogurt", "kefir", "twar", "ser",
    "mozzarell", "parmez", "fet", "ricott", "cheddar", "mascarpone", "gorgonzol", "halloumi",
    "brie", "camembert", "goud", "edamer", "ementaler", "emmentaler", "oscyp", "bryndz", "skyr",
    "kajmak", "crème", "creme", "fraîche", "fraiche", "grana", "padano", "pecorin", "provolon",
    "burrat", "lody", "lodów", "lodach", "lodami", "lodzie", "budyń", "budyn",
)

EGGS = (
    "jaj", "żółtk", "żółtek", "białk", "białek", "majonez", "omlet", " beza", " bezy", " bezę",
    " bezą", " bezów", " bezami", "aioli",
)

HONEY = ("miód", "miod")

GLUTEN = (
    "mąk", "mącz", "pszen", "żyt", "jęczm", "mann", "makaron", "spaghetti", "penne", "lasagn",
    "tagliatell", "fusilli", "farfalle", "rigatoni", "pappardelle", "ravioli", "tortellini",
    "cannelloni", "kluski", "klusek", "kopytk", "kopytek", "gnocchi", "chleb", "pieczyw",
    "bułk", "bułek", "bułecz", "bagiet", "ciabatt", "focacc", "grzank", "grzanek", "suchar",
    "krakers", "panier", "panko", "ciast", "tortill", "naan", " pita", " pity", " pitą",
    " pitę", "kuskus", "bulgur", "owies", "owsa", "owsian", "orkisz", "otręb", "seitan",
    "semolin", "pęczak", "naleśnik", "pierog", "pieróg", "pierożk", " uszk", " uszek", "pizz",
    "rogal", "croissant", "kajzer", "paluszk", "wafl", "wafel", "pączk", "pączek", "strudel",
    "strudl", "piw", "słód", "słodu", "słodów", "słodow", "sos soj", "sosu soj", "sosem soj",
    "sosie soj", "sosy soj", "sosów soj", "tamari", "herbatnik", "biszkopt", "spód", " spod",
)

NUTS = (
    "orzech", "orzesz", "arachid", "fistaszk", "fistaszek", "migdał", "marcepan", "pekan",
    "pistac", "nerkowc", "nerkowiec", "makadam", "macadam", "nugat", "nutell", "pralin",
    "gianduj", "amarett",
)

SOY = (
    "soj", " soi", "tofu", "miso", "tempeh", "edamame", "natto", "tamari",
)

SESAME = (
    "sezam", "tahin", "hummus", "humus", "chałw",
)

CELERY = (
    "seler", "vegeta",
)

MUSTARD = (
    "gorczyc", "musztard", "dijon",
)


def _combine(*groups: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(stem for group in groups for stem in group))


DIETS: dict[str, tuple[str, ...]] = {
    "wegetariańska": _combine(MEAT, FISH, SHELLFISH),
    "wegańska": _combine(MEAT, FISH, SHELLFISH, DAIRY, EGGS, HONEY),
    "bez laktozy": DAIRY,
    "bez glutenu": GLUTEN,
    "bez jaj": EGGS,
    "bez orzechów": NUTS,
    "bez ryb": FISH,
    "bez skorupiaków i mięczaków": SHELLFISH,
    "bez soi": SOY,
    "bez sezamu": SESAME,
    "bez selera": CELERY,
    "bez gorczycy": MUSTARD,
}


def stems_for(names: list[str] | str) -> tuple[str, ...]:
    if isinstance(names, str):
        names = [names]
    unknown = [name for name in names if not isinstance(name, str) or name not in DIETS]
    if unknown:
        raise UnknownDietError(unknown)
    return _combine(*(DIETS[name] for name in names))
