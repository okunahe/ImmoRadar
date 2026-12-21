
import re
import time
from models import Listing
from urllib.parse import urljoin
from analyzer import calculate_price_per_sqm
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.kleinanzeigen.de"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/140.0 Safari/537.36"
    )
}

def parse_number(text: str) -> float | None:
    if not text:
        return None

    match = re.search(r"[\d.,]+", text)

    if not match:
        return None

    value = match.group()
    value = value.replace(".", "").replace(",", ".")

    try:
        return float(value)
    except ValueError:
        return None

def find_location_id(
    postcode: str,
    headers: dict,
) -> str:
    url = f"{BASE_URL}/s-ort-empfehlungen.json"

    response = requests.get(
        url,
        params={"query": postcode},
        headers=headers,
        timeout=15,
    )

    response.raise_for_status()
    locations = response.json()

    for location_id, location_name in locations.items():
        if location_id == "0":
            continue

        if (
            isinstance(location_name, str)
            and location_name.startswith(postcode)
        ):
            print(
                f"PLZ {postcode} → "
                f"{location_name} → l{location_id}"
            )
            return location_id.lstrip("_")

    raise ValueError(
        f"Keine passende Location-ID "
        f"für PLZ {postcode} gefunden."
    )

def build_page_url(base_url, page):
    if page == 1:
        return base_url

    prefix, suffix = base_url.rsplit("/", 1)

    return f"{prefix}/seite:{page}/{suffix}"

def get_max_pages(soup: BeautifulSoup) -> int:

    pages = [1]

    for link in soup.select('a[href*="/seite:"]'):

        href = link.get("href", "")

        match = re.search(r"/seite:(\d+)/", href)

        if match:
            pages.append(int(match.group(1)))

    return max(pages)

def search_listings(
    postcode: str,
    radius: int,
    max_results: int | None = None,
    max_pages: int | None = None,
    progress_callback=None,
) -> list[Listing]:

    if not re.fullmatch(r"\d{5}", postcode):
        raise ValueError("Die PLZ muss genau 5 Ziffern haben.")

    if radius <= 0:
        raise ValueError("Der Radius muss größer als 0 sein.")

    if max_results is not None and max_results <= 0:
        return []

    location_id = find_location_id(
        postcode,
        HEADERS,
    )

    # TODO: Mehrfamilienhaus und Einfamilienhaus
    # Kategorie c196 = Eigentumswohnungen kaufen

    url = (
        f"{BASE_URL}/s-wohnung-kaufen/{postcode}/"
        f"c196l{location_id}r{radius}"
    )

    print("\nSuche:", url)
    print("URL exakt:", repr(url))
    # -----------------------------------
    # 1. Suchergebnisse mit BeautifulSoup
    # -----------------------------------

    anzeige_links = []
    bekannte_links = set()

    with requests.Session() as session:
        session.headers.update(HEADERS)

        page = 1

        while True:

            page_url = build_page_url(url, page)

            print(f"\nLade Suchseite {page}: {page_url}")

            try:
                response = session.get(
                    page_url,
                    timeout=30
                )

                response.raise_for_status()

            except requests.RequestException as error:
                print("Fehler beim Laden:", error)
                break

            soup = BeautifulSoup(
                response.text,
                "html.parser"
            )

            # Seitenanzahl automatisch erkennen
            if max_pages is None:
                max_pages = get_max_pages(soup)

                print(f"Erkannte Seitenanzahl: {max_pages}")

            cards = soup.select(
                "#srchrslt-results article[data-href]"
            )

            if not cards:
                break

            neue_links = 0

            for article in cards:

                href = article.get("data-href")

                if not href or "/s-anzeige/" not in href:
                    continue

                listing_url = urljoin(BASE_URL, href)

                if listing_url in bekannte_links:
                    continue

                bekannte_links.add(listing_url)
                anzeige_links.append(listing_url)

                neue_links += 1

                if (
                    max_results is not None
                    and len(anzeige_links) >= max_results
                ):
                    break

            print(f"Neue Anzeigen: {neue_links}")
            print(f"Anzeigen insgesamt: {len(anzeige_links)}")

            if progress_callback:
                progress_callback(
                    min(10, int(10 * page / max_pages))
                )

            if (
                max_results is not None
                and len(anzeige_links) >= max_results
            ):
                break

            if neue_links == 0:
                break

            if page >= max_pages:
                break

            page += 1

            time.sleep(1)

    print("\nAnzeigen insgesamt:", len(anzeige_links))
    total_listings = len(anzeige_links[:max_results])

    if progress_callback:
        progress_callback(10)

    # -----------------------------------
    # 2. Einzelne Anzeigen auslesen
    # -----------------------------------
    listings = []

    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        for index, listing_url in enumerate(
            anzeige_links[:max_results],
            start=1
        ):

            if progress_callback:
                progress_callback(
                    10 + int(
                        85 * (index - 1) / total_listings
                    )
                )
            print("\n--------------------")
            print("Lade:", listing_url)

            try:
                response = session.get(
                    listing_url,
                    timeout=15,
                )

                response.raise_for_status()

            except requests.RequestException as error:
                print(
                    "Anzeige konnte nicht geladen werden:",
                    error,
                )
                continue

            detail_soup = BeautifulSoup(
                response.text,
                "html.parser",
            )

            # --------------------
            # Foto
            # --------------------

            # Wohnungsfoto
            # Wohnungsfoto
            image_url = None

            selectors = [
                "img#viewad-image",
                'img[src*="img.kleinanzeigen.de"]',
                'img[data-src*="img.kleinanzeigen.de"]',
                'meta[property="og:image"]'
            ]

            for selector in selectors:
                image = detail_soup.select_one(selector)

                if image:
                    image_url = (
                            image.get("data-src")
                            or image.get("src")
                            or image.get("content")
                    )

                    if image_url and image_url.startswith("https://"):
                        break

                    image_url = None

            print("Bild-URL:", image_url)
            # --------------------
            # Titel
            # --------------------

            h1 = detail_soup.select_one("h1")

            if h1 is None:
                print("Kein Titel gefunden.")
                continue

            title = h1.get_text(
                " ",
                strip=True,
            )

            # --------------------
            # Kaufpreis
            # --------------------

            price = None

            price_meta = detail_soup.select_one(
                'meta[itemprop="price"]'
            )

            if price_meta:
                price_content = price_meta.get(
                    "content"
                )

                if isinstance(price_content, str):
                    try:
                        price = int(
                            float(price_content)
                        )
                    except ValueError:
                        price = None

            # --------------------
            # Wohnfläche, Zimmer, Hausgeld
            # --------------------

            area = None
            rooms = None
            house_fee = None

            details = detail_soup.select(
                    "li.addetailslist--detail, #viewad-details li"
                )

            for detail in details:
                    text = detail.get_text(
                        " ",
                        strip=True,
                    )

                    # Wohnfläche
                    if "Wohnfläche" in detail.get_text():

                        spans = detail.find_all("span")

                        if spans:
                            area_text = spans[-1].get_text(strip=True)

                            area_match = re.search(
                                r"(\d+(?:[.,]\d+)?)",
                                area_text
                            )

                            if area_match:
                                area = float(
                                    area_match.group(1).replace(",", ".")
                                )

                    # Zimmer
                    if detail.get_text(strip=True).startswith("Zimmer"):

                        spans = detail.find_all("span")

                        if spans:
                            rooms_text = spans[-1].get_text(strip=True)

                            rooms_match = re.search(
                                r"(\d+(?:[.,]\d+)?)",
                                rooms_text
                            )

                            if rooms_match:
                                rooms = float(
                                    rooms_match.group(1).replace(",", ".")
                                )

                    # Hausgeld
                    if text.startswith("Hausgeld"):
                        house_fee_match = re.search(
                            r"Hausgeld\s+([\d.,]+)",
                            text,
                        )

                        if house_fee_match:
                            house_fee = parse_number(
                                house_fee_match.group(1)
                            )

            # --------------------
            # Ort
            # --------------------

            location = ""

            location_element = detail_soup.select_one(
                '[itemprop="addressLocality"]'
            )

            if location_element:
                location = location_element.get_text(
                    " ",
                    strip=True,
                )

            # --------------------
            # Preis pro m²
            # --------------------

            price_per_sqm = calculate_price_per_sqm(
                price,
                area,
            )

            # --------------------
            # Ausgabe
            # --------------------

            print("Titel:", title)
            print("Kaufpreis:", price)
            print("Wohnfläche:", area)
            print("Zimmer:", rooms)
            print("Hausgeld:", house_fee)
            print("Preis pro m²:", price_per_sqm)
            print("Ort:", location)
            print("URL:", listing_url)

            # --------------------
            # Listing speichern
            # --------------------

            listings.append(
                Listing(
                    title=title,
                    price=price,
                    area=area,
                    rooms=rooms,
                    house_fee=house_fee,
                    price_per_sqm=price_per_sqm,
                    location=location,
                    url=listing_url,
                    image_url=image_url
                )
            )

            # Kleine Pause zwischen Detailseiten
            time.sleep(1)
    finally:
        session.close()

    if progress_callback:
        progress_callback(95)

    return listings


# -----------------------------------
# Test ohne Telegram
# -----------------------------------

if __name__ == "__main__":

    results = search_listings(
        postcode="66111",
        radius=5,
        max_results=50,
    )

    print(
        f"\n{len(results)} Immobilien gefunden\n"
    )

    for listing in results:
        print("--------------------")
        print("Titel:", listing.title)
        print("Preis:", listing.price)
        print("Fläche:", listing.area)
        print("Zimmer:", listing.rooms)
        print("Hausgeld:", listing.house_fee)
        print("€/m²:", listing.price_per_sqm)
        print("Ort:", listing.location)
        print("URL:", listing.url)
