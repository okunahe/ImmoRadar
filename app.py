from flask import Flask, render_template, request, jsonify
from scraper import search_listings
from analyzer import analyze_market
from threading import Thread, Lock
from uuid import uuid4

app = Flask(__name__)

jobs = {}
jobs_lock = Lock()


def update_progress(job_id, progress):
    with jobs_lock:
        jobs[job_id]["progress"] = progress


def run_search(job_id, plz, radius):

    try:
        # 1. Immobilien suchen
        listings = search_listings(
            postcode=plz,
            radius=radius,
            progress_callback=lambda progress: update_progress(
                job_id, progress
            )
        )

        update_progress(job_id, 95)

        # 2. Marktanalyse
        total = len(listings)

        for i, listing in enumerate(listings, start=1):

            analyze_market(listing)

            progress = 95 + int(4 * i / total)

            update_progress(job_id, progress)

        # 3. Immobilien sortieren
        listings.sort(
            key=lambda listing: (
                listing.price_per_sqm
                if listing.price_per_sqm is not None
                else float("inf")
            )
        )

        # 4. Suche abgeschlossen
        with jobs_lock:
            jobs[job_id].update({
                "listings": listings,
                "progress": 100,
                "done": True
            })

    except Exception:
        app.logger.exception("Suche fehlgeschlagen")

        with jobs_lock:
            jobs[job_id].update({
                "error": "Die Immobiliensuche ist fehlgeschlagen.",
                "done": True
            })


@app.route("/")
def index():

    return render_template(
        "index.html",
        plz="66111",
        radius=1,
        listings=[],
        error=None,
        submitted=False
    )


@app.route("/search", methods=["POST"])
def start_search():

    plz = request.form.get("plz") or "66111"
    radius = request.form.get("radius", 5, type=int)

    job_id = uuid4().hex

    with jobs_lock:
        jobs[job_id] = {
            "plz": plz,
            "radius": radius,
            "progress": 0,
            "listings": [],
            "done": False,
            "error": None
        }

    thread = Thread(
        target=run_search,
        args=(job_id, plz, radius),
        daemon=True
    )

    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/progress/<job_id>")
def progress(job_id):

    with jobs_lock:
        job = jobs.get(job_id)

        if job is None:
            return jsonify({
                "error": "Suche nicht gefunden."
            }), 404

        return jsonify({
            "progress": job["progress"],
            "done": job["done"],
            "error": job["error"]
        })


@app.route("/results/<job_id>")
def results(job_id):

    with jobs_lock:
        job = jobs.get(job_id)

        if job is None:
            return "Suche nicht gefunden.", 404

        if not job["done"]:
            return "Suche läuft noch.", 409

        job = jobs.pop(job_id)

    return render_template(
        "index.html",
        plz=job["plz"],
        radius=job["radius"],
        listings=job["listings"],
        error=job["error"],
        submitted=True
    )


if __name__ == "__main__":
    app.run(debug=True, threaded=True)