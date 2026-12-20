def calculate_price_per_sqm(
    price: float | None,
    area: float | None,
) -> float | None:
    if price is None or area is None or area <= 0:
        return None

    return round(price / area, 2)

def analyze_deal(price, area, plz):

    market = get_market_price(plz)

    if not market or not price or not area:
        return None

    market_price = market["buy_per_sqm"]

    if not market_price or market_price <= 0:
        return None

    if price <= 0 or area <= 0:
        return None

    price_per_sqm = price / area

    discount = (
        1 - price_per_sqm / market_price
    ) * 100

    rent = market["rent_per_sqm"]

    estimated_rent = rent * area if rent else None

    rental_yield = (
        estimated_rent * 12 / price * 100
        if estimated_rent else None
    )

    return {
        "market_price": market_price,
        "discount": round(discount, 1),
        "estimated_rent": estimated_rent,
        "rental_yield": rental_yield
    }