import requests
import json
from pathlib import Path

URL = (
    "https://immobilienpreisatlas.de"
    "/api/public/atlas/werte?ebene=plz"
)

response = requests.get(URL, timeout=30)
response.raise_for_status()

data = response.json()

file_path = Path(__file__).with_name(
    "market_prices.json"
)

with open(file_path, "w", encoding="utf-8") as file:
    json.dump(data, file, ensure_ascii=False, indent=2)

print("JSON erfolgreich gespeichert!")
print("Dateipfad:", file_path)
print("Anzahl PLZ:", len(data["werte"]))

print("Preisdaten gespeichert!")
print("Dateigröße:", file_path.stat().st_size / 1024, "KB")

print("Datenstand:", data["stand"])
print("Anzahl PLZ:", len(data["werte"]))
print("Saarbrücken:", data["werte"].get("66111"))