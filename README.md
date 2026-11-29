# Cambodia Laptop Finder

An ITM 360 project for Cambodian university students. The Streamlit app filters
51 verified laptop configurations by budget and required specs, then ranks the
eligible offers by weighted preference matching.

## Review the submission

| Task | Where to start |
|---|---|
| Run and demonstrate the recommender | [App setup and demo](#run-the-app) |
| Understand the methods and data | [Project methods](#project-methods) and [public benchmark method](docs/PUBLIC_CHOICE_BENCHMARK.md) |
| Trace the public model pipeline | [Preprocessing](public_benchmark/preprocessing.py), [feature extraction](public_benchmark/features.py), [model fitting](public_benchmark/models.py), [app-model training](public_benchmark/training.py), [evaluation](public_benchmark/evaluation.py), and [tests](tests/test_public_choices.py) |
| Review the experiment results | [Final report](reports/FINAL_REPORT.md), [training history](ITM%20360%20Public%20Model%20Training%20History.txt) and [benchmark JSON](reports/public_choice_benchmark.json) |
| Find any file or folder | [Repository file guide](docs/REPOSITORY_GUIDE.md) |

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

To reproduce the demo, use a **US$700** budget with **16 GB RAM** and
**512 GB storage**. Four offers qualify. Enable the tie-breaker and search again
to see the top two swap. A **US$500** budget with the same requirements returns
an empty shortlist and shows the lowest recorded offer meeting the hardware
requirements.

## Project methods

| Component | Data and method |
|---|---|
| Local recommender | [Verified retailer snapshot](data/pilot_catalogue.json). Hard budget and hardware filters, followed by a weighted preference score. The default order breaks ties by lower price and then configuration ID. |
| Public benchmark | [IRW laptop-choice experiment](https://itemresponsewarehouse.org/tables/kantorowicz_2026_rights_computers/), with 13,421 pairs from 2,238 U.S. adults. Compares the cheaper-laptop rule, logistic regression, Random Forest and a small MLP on respondent-grouped folds. |
| Optional tie-breaker | [Reduced logistic model](data/public_choice_tiebreaker.json) trained on public RAM, storage and processor-vendor levels. It can reorder eligible offers with equal local scores and supported specs. |

In the public benchmark, logistic regression achieved **65.23%** pairwise
accuracy and the cheaper-laptop rule achieved **60.49%**. The reduced model
scored **59.44%**, so the app keeps its tie-breaker optional. Local
recommendation suitability remains unvalidated.

## Reproduce the public analyses

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-research.txt
.\.venv\Scripts\python.exe -m scripts.evaluate_public_models
.\.venv\Scripts\python.exe -m scripts.train_public_model
.\.venv\Scripts\python.exe -m scripts.record_public_training_history --output "ITM 360 Public Model Training History.txt"
```

The [public choice dataset](https://itemresponsewarehouse.org/tables/kantorowicz_2026_rights_computers/)
is downloaded from its pinned release and checked by checksum. Pass
`--input PATH_TO_CSV` to use an offline copy of the original CSV. The benchmark
forms training, validation and test splits by respondent at run time using five
outer and three inner folds. The app ships with the aggregate benchmark and
fitted coefficient JSON. See the
[benchmark method and results](docs/PUBLIC_CHOICE_BENCHMARK.md).

The evaluation script prints aggregate JSON. The training script writes
`data/public_choice_tiebreaker.json` by default. The
[history script](scripts/record_public_training_history.py) replays the selected
folds and writes metrics and MLP loss by iteration to the file named by
`--output`. See the [file guide](docs/REPOSITORY_GUIDE.md) for the full map and
the [pilot guide](docs/PILOT.md) for historical local reproduction.

## Verify the submission

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/validate_data.py
.\.venv\Scripts\python.exe scripts/check_validator.py
```

Install `requirements-research.txt` before running the public model tests.
The [pilot guide](docs/PILOT.md) describes the optional TensorFlow setup and
the staged-data privacy check.
