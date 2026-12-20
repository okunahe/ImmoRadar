import json
from pathlib import Path

DATA_FILE = Path(__file__).with_name(
    "market_prices.json"
)

with open(DATA_FILE, encoding="utf-8") as file:
    MARKET_DATA = json.load(file)


def get_market_price(plz):

    values = MARKET_DATA["werte"].get(str(plz))

    if not values or len(values) < 4:
        return None

    return {
        "rent_per_sqm": values[0],
        "rent_count": values[1],
        "buy_per_sqm": values[2],
        "buy_count": values[3]
    }

if __name__ == "__main__":
    print(get_market_price("66111"))
    print(get_market_price("66115"))
    print(get_market_price("66117"))