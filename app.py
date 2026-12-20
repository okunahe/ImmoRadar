
from flask import Flask, render_template, request
from scraper import search_listings
from analyzer import analyze_market

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():

    listings = []
    error = None
    plz = "66111"
    radius = 1
    submitted = False

    if request.method == "POST":

        plz = request.form.get("plz") or "66111"
        radius = request.form.get("radius", 5, type=int)
        submitted = True

        try:
            # 1. Immobilien suchen
            listings = search_listings(
                postcode=plz,
                radius=radius,
                max_results=50
            )

            # 2. Marktanalyse berechnen
            for listing in listings:
                analyze_market(listing)

                print("----------------------")
                print("MARKTANALYSE")
                print("Titel:", listing.title)
                print("Ort:", listing.location)
                print("Marktpreis:", listing.market_price)
                print("Preisabweichung:", listing.discount)
                print("Kaltmiete:", listing.estimated_rent)
                print("Rendite:", listing.rental_yield)

            # 3. Immobilien sortieren
            listings.sort(
                key=lambda listing: (
                    listing.price_per_sqm
                    if listing.price_per_sqm is not None
                    else float("inf")
                )
            )

        except Exception as e:
            app.logger.exception("Suche fehlgeschlagen")
            error = "Die Immobiliensuche ist fehlgeschlagen."

    return render_template(
        "index.html",
        plz=plz,
        radius=radius,
        listings=listings,
        error=error,
        submitted=submitted
    )


if __name__ == "__main__":
    app.run(debug=True)
