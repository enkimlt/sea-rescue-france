"""Build the data snapshot used by the notebook.

Source: "Opérations coordonnées par les CROSS" (SECMAR), Direction des affaires
maritimes, published on data.gouv.fr under the Licence Ouverte:
https://www.data.gouv.fr/datasets/operations-coordonnees-par-les-cross

The raw files are too large for the repository (about 200 MB together), so this
script keeps only the scope studied in the project (mainland France, 2010
onwards), joins the two tables and writes one compressed CSV in data/.
The notebook only reads that snapshot, so the demo never depends on the network.

It also downloads the external dataset used for the bonus: daily weather
(Open-Meteo historical archive, CC BY 4.0, https://open-meteo.com) at one
coastal city per CROSS rescue centre.

Usage:
    python prepare_data.py                 # downloads the raw files into data/raw/
    python prepare_data.py --raw-dir PATH  # reuses raw files already on disk
"""

import argparse
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://secmar.antoine-augusti.fr/"  # download links listed on data.gouv.fr
RAW_FILES = ["operations.csv", "operations_stats.csv"]
FIRST_YEAR = 2010  # 17 recent years: enough summers for the forecast, and a small enough snapshot

# External dataset: one representative coastal city per CROSS (latitude, longitude)
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_POINTS = {
    "Gris-Nez": ("Boulogne-sur-Mer", 50.73, 1.61),
    "Jobourg": ("Cherbourg", 49.64, -1.62),
    "Corsen": ("Brest", 48.39, -4.49),
    "Étel": ("La Rochelle", 46.16, -1.15),
    "La Garde": ("Toulon", 43.12, 5.93),
    "Corse": ("Ajaccio", 41.93, 8.74),
}
WEATHER_VARIABLES = "temperature_2m_max,wind_speed_10m_max,precipitation_sum"

# Columns kept from operations.csv (one row per operation). The columns left out are listed and
# justified in the notebook (section 1): administrative authority, report numbers, time zone,
# wind direction in degrees (the 8-sector category is kept).
OPERATIONS_COLUMNS = [
    "operation_id", "type_operation", "pourquoi_alerte", "moyen_alerte", "qui_alerte",
    "categorie_qui_alerte", "cross", "departement", "est_metropolitain", "evenement",
    "categorie_evenement", "zone_responsabilite", "latitude", "longitude",
    "vent_direction_categorie", "vent_force", "mer_force",
    "date_heure_reception_alerte", "date_heure_fin_operation", "systeme_source",
]

# Columns kept from operations_stats.csv (same operation_id, one row per operation). Left out:
# date parts that can be recomputed, duplicates (distance in metres, aggregated craft counts),
# detailed people counts (we keep the totals), "without migrants" variants, shipping lanes,
# and craft types that are empty or only recorded since 2021 (see the notebook, section 1).
STATS_COLUMNS = [
    "operation_id", "annee", "mois", "jour_semaine", "est_weekend", "est_jour_ferie",
    "est_vacances_scolaires", "phase_journee", "distance_cote_milles_nautiques",
    "prefecture_maritime", "maree_coefficient", "maree_categorie",
    "nombre_personnes_secourues", "nombre_personnes_assistees", "nombre_personnes_blessees",
    "nombre_personnes_tous_deces_ou_disparues", "nombre_personnes_impliquees",
    "nombre_flotteurs_commerce_impliques", "nombre_flotteurs_peche_impliques",
    "nombre_flotteurs_plaisance_a_moteur_impliques", "nombre_flotteurs_plaisance_a_voile_impliques",
    "nombre_flotteurs_plaisance_voile_legere_impliques", "nombre_flotteurs_annexe_impliques",
    "nombre_flotteurs_kitesurf_impliques", "nombre_flotteurs_planche_a_voile_impliques",
    "nombre_flotteurs_canoe_kayak_aviron_impliques", "nombre_flotteurs_surf_impliques",
    "nombre_flotteurs_vehicule_nautique_a_moteur_impliques",
    "nombre_flotteurs_autre_loisir_nautique_impliques", "nombre_flotteurs_autre_impliques",
    "nombre_aeronefs_impliques", "sans_flotteur_implique",
]


# Function to download the raw SECMAR files if they are not already on disk
# Input: raw_dir, the folder where the raw CSV files are stored
# Output: None (files are written to raw_dir)
def download_raw_files(raw_dir):
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name in RAW_FILES:
        target = raw_dir / name
        if target.exists():  # already downloaded: keep it
            continue
        print(f"Downloading {name} ...")
        with requests.get(BASE_URL + name, stream=True, timeout=300) as response:
            response.raise_for_status()
            with open(target, "wb") as f:
                for chunk in response.iter_content(chunk_size=1 << 20):
                    f.write(chunk)


# Function to build the project snapshot from the raw files
# Input: raw_dir, the folder holding operations.csv and operations_stats.csv
# Output: a dataframe with one row per operation, mainland France, FIRST_YEAR onwards
def build_snapshot(raw_dir):
    operations = pd.read_csv(raw_dir / "operations.csv", usecols=OPERATIONS_COLUMNS, low_memory=False)
    stats = pd.read_csv(raw_dir / "operations_stats.csv", usecols=STATS_COLUMNS, low_memory=False)
    # The two tables have exactly one row per operation_id, so this is a 1-to-1 join
    data = operations.merge(stats, on="operation_id", how="inner", validate="one_to_one")
    # Scope of the project: mainland France only, from FIRST_YEAR
    data = data[(data["est_metropolitain"] == True) & (data["annee"] >= FIRST_YEAR)]
    return data.drop(columns="est_metropolitain").sort_values("date_heure_reception_alerte")


# Function to download the daily weather of each CROSS area (external dataset)
# Input: start and end dates as "YYYY-MM-DD" strings
# Output: a dataframe with one row per (CROSS, day): max temperature, max wind, rain
def download_weather(start, end):
    frames = []
    for cross, (city, lat, lon) in WEATHER_POINTS.items():
        params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
                  "daily": WEATHER_VARIABLES, "timezone": "Europe/Paris"}
        for attempt in range(5):  # the free API limits calls per minute: wait and retry
            response = requests.get(WEATHER_URL, params=params, timeout=120)
            if response.status_code != 429:
                break
            time.sleep(65)
        response.raise_for_status()
        daily = pd.DataFrame(response.json()["daily"])  # one column per variable + "time"
        daily.insert(0, "city", city)
        daily.insert(0, "cross", cross)
        frames.append(daily.rename(columns={"time": "date"}))
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    args = parser.parse_args()

    download_raw_files(args.raw_dir)
    snapshot = build_snapshot(args.raw_dir)
    output = Path("data") / f"secmar_metropole_{FIRST_YEAR}_{date.today():%Y%m%d}.csv.gz"
    output.parent.mkdir(exist_ok=True)
    snapshot.to_csv(output, index=False, compression="gzip")
    size_mb = output.stat().st_size / 1e6
    print(f"{len(snapshot):,} operations, {snapshot.shape[1]} columns -> {output} ({size_mb:.1f} MB)")

    # External dataset: weather over the same period as the operations
    first_day = f"{FIRST_YEAR}-01-01"
    last_day = pd.to_datetime(snapshot["date_heure_reception_alerte"]).max().strftime("%Y-%m-%d")
    weather = download_weather(first_day, last_day)
    weather_file = Path("data") / f"meteo_open-meteo_{FIRST_YEAR}_{date.today():%Y%m%d}.csv"
    weather.to_csv(weather_file, index=False)
    print(f"{len(weather):,} weather rows -> {weather_file}")
