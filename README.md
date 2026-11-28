# Cambodia Laptop Finder

An ITM 360 project for Cambodian university students. The Streamlit app searches
51 verified laptop configurations using dated offers from Cambodian retailers.
The [final report](reports/FINAL_REPORT.md) explains the pilot, public benchmark,
optional ranking mode and limitations.

## Run the app

From the repository root, using Python 3.12 on Windows:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run recommender_app.py --server.port 8502
```

Open [Cambodia Laptop Finder](http://127.0.0.1:8502/). **Find a laptop** enforces
your budget and hardware requirements and ranks up to five offers by weighted
preference matching. The default breaks ties by price. Cards show recorded
prices, hardware, operating systems and listing photos where available.

Select **Use the public study as a tie-breaker** and click **Find matches** to
try the optional mode. A model trained on public U.S. choices can reorder
equally matched offers with supported RAM, storage and processor categories.
The app shows how many offers were supported and how many moved. **Study
results** explains what the public experiment measured.

## Reproduce the public analyses

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-research.txt
.\.venv\Scripts\python.exe -m laptop_pilot compare-public
.\.venv\Scripts\python.exe -m laptop_pilot fit-public-tiebreaker --output data/public_choice_tiebreaker.json
```

Both commands check the pinned source checksum. Pass `--input PATH_TO_CSV` to
use an offline copy of the original CSV. The app ships with the aggregate
benchmark and fitted coefficient JSON. See the
[benchmark method and results](docs/PUBLIC_CHOICE_BENCHMARK.md).

## Repository guide

| Location | Contents |
|---|---|
| `recommender_app.py` | Streamlit entry point |
| `laptop_finder/` | Search form, ranking orchestration, offer cards, study tab and theme |
| `laptop_pilot/` | Shared eligibility, catalogue validation and reproducible research commands |
| `data/` | Verified catalogue, recorded offers, image links and public model coefficients |
| `docs/` and `reports/` | Methodology, final report and aggregate results |
| `scripts/` and `tests/` | Data validation and automated checks |

The full catalogue has 51 verified configurations and 60 dated offers. The app
uses one recorded offer per configuration. See the
[data dictionary](docs/DATA_DICTIONARY.md) and
[exact survey-card links](reports/pilot_integration/card_offer_links.csv).

The archived [pilot reproduction guide](docs/PILOT.md) covers the historical
local analysis. Participant data stays in local private storage.

## Verify the submission

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/validate_data.py
.\.venv\Scripts\python.exe scripts/check_validator.py
```

Install `requirements-research.txt` before running the public model tests.
The [pilot guide](docs/PILOT.md) describes the optional TensorFlow setup and
the staged-data privacy check.
