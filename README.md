# Rescue at sea in mainland France: when, where and why the CROSS are called

Final project of the course *Programming for Data Science* (ESILV, Hugo Alatrista-Salas).

**Team:** Enki Millet (team leader), Antonin Charron, Vivien Perrault, Baudouin Parent

The project follows the KDD process on a real multidimensional dataset: the 186,030 sea rescue operations coordinated by the French CROSS (rescue coordination centres) on the mainland and Corsican coast from January 2010 to December 2026. The results are gathered in a Dash dashboard.

**Decision question:** *where and when should rescue means be reinforced next summer, and for which activities?*

## Data

| | Source | Licence |
|---|---|---|
| Main dataset | [SECMAR - Opérations coordonnées par les CROSS](https://www.data.gouv.fr/datasets/operations-coordonnees-par-les-cross), French Ministry of the Sea ([field documentation](https://mtes-mct.github.io/secmar-documentation/)) | Licence Ouverte 2.0 |
| External dataset (bonus) | [Open-Meteo historical weather archive](https://open-meteo.com): daily max temperature, max wind and rain at one coastal city per CROSS | CC BY 4.0 |

The three dimensions of the dataset:
- **Temporal:** date and time of the alert and of the end of the operation, month, holidays, part of the day.
- **Spatial:** GPS position, CROSS in charge, department, zone (beach, port, territorial waters...), distance to the coast.
- **Analytical:** type of operation (SAR, MAS, DIV, SUR), event, crafts involved, wind, sea state, tide, people rescued, injured, dead or missing.

The raw files are larger than GitHub's 100 MB limit. `prepare_data.py` therefore:
- downloads the raw files;
- keeps the mainland and Corsica from 2010;
- joins the two tables (`operations` and `operations_stats`, one row per operation each);
- downloads the weather;
- writes dated snapshots in `data/`.

The notebook reads only these snapshots, so it runs without internet access.

## Repository content

| File | Content |
|---|---|
| `Millet_notebook.ipynb` | the notebook: exploration, cleaning, the four queries, the external dataset, the dashboard and the `main` block |
| `Millet_dashboard.html` | static export of the dashboard with all its figures (evidence that it works; open it in a browser) |
| `Millet_slides.pdf` | presentation slides |
| `prepare_data.py` | builds the data snapshots from the official sources |
| `data/secmar_metropole_2010_20261206.csv.gz` | SECMAR snapshot (186,030 operations, 50 columns, 7.5 MB) |
| `data/meteo_open-meteo_2010_20261206.csv` | weather snapshot (6 cities x 6,183 days) |
| `requirements.txt` | Python libraries |

## How to run

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux / macOS: source .venv/bin/activate)
pip install -r requirements.txt
jupyter notebook Millet_notebook.ipynb
```

Run all cells. The last cell calls `main()`, which reruns the whole process, writes `Millet_dashboard.html` and starts the dashboard on http://127.0.0.1:8050/. The whole notebook runs in less than a minute.

To rebuild the data snapshots from the official sources (optional, needs the internet, about 260 MB of downloads):

```bash
python prepare_data.py
```

## The queries

| # | Technique | Question | Main result (snapshot of 6 Dec 2026) |
|---|---|---|---|
| 1 | Grouping (`groupby`) | Which events keep the CROSS busiest, which are the deadliest, and when do the calls come? | Breakdowns are one third of the operations but almost never kill. A person in the water gives 18 dead or missing per 100 operations. Migrant crossings are 3.6 % of the operations but 41 % of the people helped. Peak: August, 5 pm. |
| 2 | Frequent pattern mining (Apriori, mlxtend) | Which circumstances are associated with deaths or injuries? | "Person in the water" leads every rule toward deaths. 17 % of these operations are fatal; 26 % off-season and 38 % off-season at night. Diving dominates the injuries. |
| 3 | Forecasting (Prophet) | How many operations per week until the end of summer 2027, nationally and per CROSS? | Backtest on 52 weeks: Prophet beats the seasonal naive model (MAE 30.3 against 32.6 operations per week). Expected peak: week ending 15 Aug 2027, about 676 operations (80 % interval: 629-723). |
| 4 | Spatial clustering (DBSCAN, haversine) | Where are the hotspots for nautical leisure, swimmers, fatal operations and all SAR operations? | Leisure hotspots: Var, Morbihan, Aude, Alpes-Maritimes. Swimmers: Basque coast first. Fatal operations: scattered (49 % noise). All SAR: the Strait of Dover dominates (migrant crossings). |
| + | External dataset (Open-Meteo) | Does heat bring more leisure operations? | Yes, in every CROSS area (r = 0.25 to 0.50). La Garde gets +1.2 operations per day per extra degree. The temperature also lowers the forecast error (MAE 26.8). |

Every indicator is defined in a markdown cell of the notebook: how it is calculated and how to read it.

## Dashboard

The Dash app shows:
- the team, the dataset and the headline figures;
- one tab per query, with a dropdown (indicator, outcome, CROSS or subset);
- a tab for the weather data.

`Millet_dashboard.html` is a static copy of every figure of the dashboard.

## Main choices and limits

- **Change of recording software in 2019-2021** (secmarweb → SEAMIS, column `systeme_source`), at the same time as the rise in operations. We tested Prophet trained since 2010 against Prophet trained on 2021+ only. The model trained since 2010 is not worse, so we kept it. Part of the rise may still come from the recording.
- **Event classes.** The 63 event types are grouped into 11 classes. False alerts, uncertain situations and the classes whose outcome is known in advance (medical, bodies found...) are removed before pattern mining.
- **Positions.** Positions outside the mainland and Corsican area (impossible values or operations far abroad) are set to missing: 86 % of the operations keep a usable position.
- **No exposure data.** SECMAR counts operations, not people at sea. A hotspot or a frequent rule may reflect a crowded place or a popular activity rather than a higher risk per person.
- **Correlation is not causation** for the association rules and the temperature effect.
