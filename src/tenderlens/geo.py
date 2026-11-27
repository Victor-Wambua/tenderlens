"""Kenya county list and tile-cartogram grid positions (schematic, not survey geometry)."""
from __future__ import annotations

COUNTY_TILES: dict[str, tuple[int, int]] = {
    "Mandera": (9, 0), "Turkana": (2, 1), "Marsabit": (5, 1), "Wajir": (8, 1), "West Pokot": (2, 2), "Samburu": (4, 2),
    "Isiolo": (5, 2), "Meru": (6, 2), "Garissa": (8, 2), "Trans Nzoia": (1, 3), "Elgeyo-Marakwet": (2, 3),
    "Baringo": (3, 3), "Laikipia": (4, 3), "Nyeri": (5, 3), "Tharaka-Nithi": (6, 3), "Kitui": (7, 3),
    "Tana River": (8, 3), "Lamu": (9, 3), "Bungoma": (0, 4), "Uasin Gishu": (1, 4), "Nandi": (2, 4),
    "Nakuru": (3, 4), "Nyandarua": (4, 4), "Kirinyaga": (5, 4), "Embu": (6, 4), "Kilifi": (9, 4),
    "Busia": (0, 5), "Kakamega": (1, 5), "Kericho": (2, 5), "Narok": (3, 5), "Kiambu": (4, 5),
    "Murang'a": (5, 5), "Machakos": (6, 5), "Makueni": (7, 5), "Taita Taveta": (8, 5), "Mombasa": (9, 5),
    "Siaya": (0, 6), "Vihiga": (1, 6), "Bomet": (2, 6), "Kajiado": (3, 6), "Nairobi": (4, 6), "Kwale": (9, 6),
    "Kisumu": (0, 7), "Nyamira": (1, 7), "Kisii": (2, 7), "Homa Bay": (0, 8), "Migori": (1, 8),
}
COUNTIES = sorted(COUNTY_TILES)
_LOWER = {c.lower(): c for c in COUNTIES}


def normalise_county(raw: str | None) -> str:
    """Return the canonical county name, or '' when not stated / not recognisable."""
    if not raw:
        return ""
    r = raw.strip().lower().replace(" county", "")
    return _LOWER.get(r, "")
