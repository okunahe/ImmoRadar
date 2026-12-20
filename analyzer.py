import re
from market_prices import get_market_price

def calculate_price_per_sqm(
    price: float | None,
    area: float | None,
) -> float | None:
    if price is None or area is None or area <= 0:
        return None

    return round(price / area, 2)

def analyze_market(listing):

    listing.market_price = None
    listing.discount = None
    listing.estimated_rent = None
    listing.rental_yield = None

    # PLZ aus dem Standort extrahieren
    match = re.search(
        r"\b\d{5}\b",
        listing.location or ""
    )

    if not match:
        return listing

    plz = match.group()

    market = get_market_price(plz)

    if not market:
        return listing

    # Regionaler Kaufpreis pro m²
    listing.market_price = market["buy_per_sqm"]

    # Preisabweichung in Prozent
    if listing.price_per_sqm and listing.market_price:
        listing.discount = round(
            (
                1 - listing.price_per_sqm
                / listing.market_price
            ) * 100,
            1
        )

    # Geschätzte monatliche Kaltmiete
    if listing.area and market["rent_per_sqm"]:
        listing.estimated_rent = round(
            listing.area * market["rent_per_sqm"],
            2
        )

    # Jährliche Bruttomietrendite
    if listing.price and listing.estimated_rent:
        listing.rental_yield = round(
            listing.estimated_rent * 12
            / listing.price * 100,
            2
        )

    return listing