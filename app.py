from flask import Flask, render_template, request
from scraper import search_listings

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():

    listings = []
    error = None
    plz = ""
    radius = 20
    submitted = False

    if request.method == "POST":

        plz = request.form.get("plz", "").strip()
        radius = request.form.get("radius", type=int)
        submitted = True

        try:
            # Scraper aufrufen
            listings = search_listings(
                postcode=plz,
                radius=radius,
                max_results=10
            )

            # Aufsteigend nach Quadratmeterpreis sortieren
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