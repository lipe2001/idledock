from pathlib import Path

ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "mascots"
THEMES = [
    dict(
        id="bulbasaur",
        name="Bulbasaur",
        number=1,
        region="Kanto",
        kind="Planta",
        accent="#91b9a0",
        surface="#23352e",
    ),
    dict(
        id="charmander",
        name="Charmander",
        number=4,
        region="Kanto",
        kind="Fogo",
        accent="#d7a17c",
        surface="#382b25",
    ),
    dict(
        id="squirtle",
        name="Squirtle",
        number=7,
        region="Kanto",
        kind="Água",
        accent="#91b8cb",
        surface="#22313b",
    ),
    dict(
        id="chikorita",
        name="Chikorita",
        number=152,
        region="Johto",
        kind="Planta",
        accent="#acbe83",
        surface="#2c3525",
    ),
    dict(
        id="cyndaquil",
        name="Cyndaquil",
        number=155,
        region="Johto",
        kind="Fogo",
        accent="#d4b280",
        surface="#343027",
    ),
    dict(
        id="totodile",
        name="Totodile",
        number=158,
        region="Johto",
        kind="Água",
        accent="#84b5c7",
        surface="#23343e",
    ),
    dict(
        id="treecko",
        name="Treecko",
        number=252,
        region="Hoenn",
        kind="Planta",
        accent="#9fbc86",
        surface="#27352a",
    ),
    dict(
        id="torchic",
        name="Torchic",
        number=255,
        region="Hoenn",
        kind="Fogo",
        accent="#d6aa82",
        surface="#372c25",
    ),
    dict(
        id="mudkip",
        name="Mudkip",
        number=258,
        region="Hoenn",
        kind="Água",
        accent="#92b6cf",
        surface="#253441",
    ),
    dict(
        id="turtwig",
        name="Turtwig",
        number=387,
        region="Sinnoh",
        kind="Planta",
        accent="#a9ba86",
        surface="#2d3628",
    ),
    dict(
        id="chimchar",
        name="Chimchar",
        number=390,
        region="Sinnoh",
        kind="Fogo",
        accent="#d8a17b",
        surface="#382b26",
    ),
    dict(
        id="piplup",
        name="Piplup",
        number=393,
        region="Sinnoh",
        kind="Água",
        accent="#9cbcd4",
        surface="#263441",
    ),
    dict(
        id="pikachu",
        name="Pikachu",
        number=25,
        region="Extra",
        kind="Elétrico",
        accent="#d8c57d",
        surface="#353225",
    ),
]
BY_ID = {theme["id"]: theme for theme in THEMES}
DEFAULT_THEMES = ("treecko", "mudkip")


def get_theme(theme_id, account=0):
    return BY_ID.get(theme_id, BY_ID[DEFAULT_THEMES[account % 2]])


def asset_path(theme_id, animated=False):
    theme = get_theme(theme_id)
    return ASSET_ROOT / (theme["id"] + (".gif" if animated else ".png"))
