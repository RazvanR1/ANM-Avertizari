"""Constants for ANM Avertizări."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "anm_avertizari"

CONF_COUNTY: Final = "county"
CONF_LOCALITY: Final = "locality"
CONF_LOCATION: Final = "location"

URL_GENERAL: Final = "https://www.meteoromania.ro/avertizari-xml.php"
URL_NOWCASTING: Final = "https://www.meteoromania.ro/avertizari-nowcasting-xml.php"

# Nowcasting is tiny and urgent; the general file is ~170 KB and changes a few times a day.
SCAN_INTERVAL: Final = timedelta(minutes=2)
GENERAL_INTERVAL: Final = timedelta(minutes=10)

EVENT_NEW_WARNING: Final = "anm_avertizare_noua"

SOURCE_GENERAL: Final = "general"
SOURCE_NOWCASTING: Final = "nowcasting"

# Levels, lowest to highest. "verde" means nothing active.
LEVEL_GREEN: Final = "verde"
LEVEL_YELLOW: Final = "galben"
LEVEL_ORANGE: Final = "portocaliu"
LEVEL_RED: Final = "rosu"
LEVELS: Final = [LEVEL_GREEN, LEVEL_YELLOW, LEVEL_ORANGE, LEVEL_RED]

# Phenomena exposed as binary sensors, each with the Romanian stems that point to it.
PHENOMENA: Final[dict[str, tuple[str, ...]]] = {
    "vant": ("vant", "vantul", "rafal", "vijeli", "viscol"),
    "ploi": ("ploi", "ploaie", "averse", "precipitati", "cantitati de apa", "l/mp"),
    "ninsoare": ("ninsor", "ninsoare", "ninge", "viscol", "strat de zapada", "lapovit"),
    "polei": ("polei", "ghetus", "depuneri de gheata", "chiciur", "ploaie care ingheata"),
    "canicula": ("canicul", "disconfort termic", "temperaturi ridicate", "val de caldura"),
    "ger": ("ger", "temperaturi scazute", "temperaturi foarte scazute", "inghet", "val de frig"),
    "ceata": ("ceata", "vizibilitate"),
    "furtuna": ("descarcari electrice", "grindina", "instabilitate", "furtun", "oraj"),
}

# County codes as ANM uses them (car plate codes) and their names.
COUNTIES: Final[dict[str, str]] = {
    "AB": "Alba",
    "AR": "Arad",
    "AG": "Argeș",
    "BC": "Bacău",
    "BH": "Bihor",
    "BN": "Bistrița-Năsăud",
    "BT": "Botoșani",
    "BR": "Brăila",
    "BV": "Brașov",
    "B": "București",
    "BZ": "Buzău",
    "CL": "Călărași",
    "CS": "Caraș-Severin",
    "CJ": "Cluj",
    "CT": "Constanța",
    "CV": "Covasna",
    "DB": "Dâmbovița",
    "DJ": "Dolj",
    "GL": "Galați",
    "GR": "Giurgiu",
    "GJ": "Gorj",
    "HR": "Harghita",
    "HD": "Hunedoara",
    "IL": "Ialomița",
    "IS": "Iași",
    "IF": "Ilfov",
    "MM": "Maramureș",
    "MH": "Mehedinți",
    "MS": "Mureș",
    "NT": "Neamț",
    "OT": "Olt",
    "PH": "Prahova",
    "SJ": "Sălaj",
    "SM": "Satu Mare",
    "SB": "Sibiu",
    "SV": "Suceava",
    "TR": "Teleorman",
    "TM": "Timiș",
    "TL": "Tulcea",
    "VL": "Vâlcea",
    "VS": "Vaslui",
    "VN": "Vrancea",
}

PLATFORMS: Final = ["binary_sensor", "event", "sensor"]
