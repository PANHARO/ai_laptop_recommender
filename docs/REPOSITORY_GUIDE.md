# Repository file guide

Use this guide to trace the app, reproduce the public experiment, or find the
evidence behind a result. The [project README](../README.md) has the run commands.

## Folder map

| Folder | Responsibility |
|---|---|
| [`laptop_finder/`](#streamlit-application) | User interface, search flow and optional public-model ranking |
| [`public_benchmark/`](#public-model-pipeline) | Public CSV preprocessing, feature extraction, model fitting, training and evaluation |
| [`laptop_pilot/`](#ranking-and-pilot-library) | Shared ranking rules and historical pilot analysis |
| [`scripts/`](#training-evaluation-and-validation-commands) | Training, evaluation, history and validation commands |
| [`data/`](#catalogue-data-and-model-artifacts) | Verified retailer facts, app snapshot, trained coefficients and empty pilot templates |
| [`config/`](#schema-and-historical-configuration) | Validation schema and pilot reproduction settings |
| [`docs/`](#documentation) | Methodology, data definitions and reproduction instructions |
| [`reports/` and `reports/pilot_integration/`](#results-and-evidence) | Final report, aggregate findings and pilot card-link audit |
| [`tests/`](#automated-tests) | Regression tests for the app, public benchmark and pilot analysis |
| [`.streamlit/` and `.githooks/`](#root-files-and-repository-settings) | App server defaults and the staged-data privacy hook |
| [`staging/`](#root-files-and-repository-settings) | Marker for retired local collection storage |

## Streamlit application

| File | What it does |
|---|---|
| [`recommender_app.py`](../recommender_app.py) | Streamlit entry point. Calls `laptop_finder.app.main()`. |
| [`laptop_finder/__init__.py`](../laptop_finder/__init__.py) | Defines the application package. |
| [`laptop_finder/app.py`](../laptop_finder/app.py) | Builds the search form and results tabs. Validates input, stores preferences for the session and shows up to five eligible offers. |
| [`laptop_finder/cards.py`](../laptop_finder/cards.py) | Formats price and recorded specs, links retailer listings and photos, and explains empty searches. |
| [`laptop_finder/search.py`](../laptop_finder/search.py) | `laptop_matches()` filters ineligible offers, computes weighted preference scores and returns the order and exclusion reasons. |
| [`laptop_finder/public_transfer.py`](../laptop_finder/public_transfer.py) | Loads and validates the fitted coefficients. `PublicTieBreaker.score()` sums coefficients for supported RAM, storage and processor-vendor levels. `break_content_ties()` sorts supported offers within tied slots. |
| [`laptop_finder/study.py`](../laptop_finder/study.py) | Displays the saved public benchmark, reduced-model accuracy and limitations in **Study results**. |
| [`laptop_finder/theme.css`](../laptop_finder/theme.css) | Styles the light and dark interface, responsive layout and result-card animations. |

The search starts with the verified catalogue snapshot. It applies the shopper's
hard constraints before computing weighted preference scores. The default order
breaks ties by price and configuration ID. The optional public-study mode can
reorder supported offers within an equal-score group. It keeps unsupported offers
in their original slots and uses the same eligibility rules.

## Training, evaluation and validation commands

| File | Method, input and output |
|---|---|
| [`scripts/train_public_model.py`](../scripts/train_public_model.py) | Reads the pinned public CSV and fits the three-attribute pairwise logistic model. Exports coefficients and evaluation metadata to `data/public_choice_tiebreaker.json` by default. |
| [`scripts/evaluate_public_models.py`](../scripts/evaluate_public_models.py) | Runs the price baseline, logistic regression, Random Forest and small MLP benchmark, including the secondary logistic model with contract terms. Prints aggregate JSON and can write a history with `--history`. |
| [`scripts/record_public_training_history.py`](../scripts/record_public_training_history.py) | Replays selected outer-fold fits from the benchmark settings. Verifies pooled accuracy and writes training, validation and test metrics plus MLP training loss by iteration. |
| [`scripts/validate_data.py`](../scripts/validate_data.py) | Validates catalogue and pilot table types, keys, relationships and policy checks. Prints structural results and source hashes. |
| [`scripts/check_validator.py`](../scripts/check_validator.py) | Runs catalogue integrity checks against fixtures and the current data snapshot. |

See [the public benchmark method](PUBLIC_CHOICE_BENCHMARK.md) for the model
settings and [the saved training history](../ITM%20360%20Public%20Model%20Training%20History.txt)
for the measured results.

## Public model pipeline

| File | What it does |
|---|---|
| [`public_benchmark/preprocessing.py`](../public_benchmark/preprocessing.py) | Reads the pinned IRW CSV, checks the SHA-256 checksum and validates two alternatives with exactly one selected laptop per task. |
| [`public_benchmark/features.py`](../public_benchmark/features.py) | Builds the difference between each pair's attribute indicators. Fits the encoder on training rows and uses it to transform held-out rows. |
| [`public_benchmark/models.py`](../public_benchmark/models.py) | Defines the logistic regression, Random Forest and small MLP estimators, fits them and predicts which laptop is chosen. |
| [`public_benchmark/training.py`](../public_benchmark/training.py) | Evaluates the reduced logistic tie-breaker on held-out respondents, then refits on all public pairs and exports coefficients for the app. |
| [`public_benchmark/evaluation.py`](../public_benchmark/evaluation.py) | Runs the cheaper-laptop baseline and nested respondent-grouped cross-validation. Reports held-out accuracy, log loss and confidence intervals. |

Execute the pipeline through the commands in [`scripts/`](#training-evaluation-and-validation-commands).
The saved benchmark report and coefficient JSON let the website run without retraining.

## Ranking and pilot library

| File | Method and role |
|---|---|
| [`laptop_pilot/__init__.py`](../laptop_pilot/__init__.py) | Defines the shared ranking and research package. |
| [`laptop_pilot/__main__.py`](../laptop_pilot/__main__.py) | Dispatches `python -m laptop_pilot` commands for public fitting and evaluation, historical pilot reproduction and privacy checks. |
| [`laptop_pilot/ranking.py`](../laptop_pilot/ranking.py) | Implements `eligibility()` for budget and hardware, `content_score()` for weighted preference matching and `rank()` for the deterministic order. Also computes pilot NDCG@5 and student weights. |
| [`laptop_pilot/public_choices.py`](../laptop_pilot/public_choices.py) | Keeps the original public benchmark import path available. The implementation lives in [`public_benchmark/`](#public-model-pipeline). |
| [`laptop_pilot/catalogue.py`](../laptop_pilot/catalogue.py) | Validates the app snapshot and reconstructs exact links between dated survey cards, retailer offers and hardware configurations from checked source exports. |
| [`laptop_pilot/importer.py`](../laptop_pilot/importer.py) | Reads the historical survey ZIP, maps genuine responses to exact cards, validates profiles and writes normalized records to private local storage. |
| [`laptop_pilot/baseline.py`](../laptop_pilot/baseline.py) | Reproduces the historical budget-only ascending-price baseline and its original student NDCG@5 rules. |
| [`laptop_pilot/features.py`](../laptop_pilot/features.py) | Defines the historical pilot's allowed features and fits imputation, scaling and categorical encoding inside its training folds. |
| [`laptop_pilot/evaluation.py`](../laptop_pilot/evaluation.py) | Runs the historical pilot's student-held-out comparison of price, weighted matching, Random Forest regression and a small TensorFlow MLP. Reports aggregate ranking metrics when data meet the chosen threshold. |
| [`laptop_pilot/privacy.py`](../laptop_pilot/privacy.py) | Checks staged Git files for private participant data and historical model artifacts. |

## Catalogue data and model artifacts

| File | What it contains or does |
|---|---|
| [`data/pilot_catalogue.json`](../data/pilot_catalogue.json) | Runtime input with 51 verified configurations and one recorded Cambodian retailer offer per configuration. |
| [`data/public_choice_tiebreaker.json`](../data/public_choice_tiebreaker.json) | Trained coefficients, pinned source checksum, model settings and held-out accuracy for the optional tie-breaker. |
| [`data/laptop_preview_images.json`](../data/laptop_preview_images.json) | Photo URLs keyed to configurations and their recorded offer IDs. |
| [`data/laptops.csv`](../data/laptops.csv) | Canonical laptop configuration records, hardware attributes and verification status. |
| [`data/offers.csv`](../data/offers.csv) | Dated retailer prices, possibly multiple offers per configuration, availability, operating systems and source references. |
| [`data/source_checks.csv`](../data/source_checks.csv) | Listing URLs, observation evidence and verification status. |
| [`data/issues.csv`](../data/issues.csv) | Catalogue and protocol discrepancies, quarantine decisions and their resolution. |
| [`data/students.csv`](../data/students.csv) | Header-only student profile schema for the historical pilot. |
| [`data/assignments.csv`](../data/assignments.csv) | Header-only schema for associating survey cards with participants and shown offers. |
| [`data/ratings.csv`](../data/ratings.csv) | Header-only schema for recording suitability ratings and response statuses. |

The benchmark downloads the public IRW release and verifies its SHA-256 checksum,
or reads the same CSV through `--input PATH_TO_CSV`. It builds the splits by
respondent when it runs. The local pilot's genuine participant records stay in
ignored storage. See the [data dictionary](DATA_DICTIONARY.md) for CSV fields.

## Schema and historical configuration

| File | What it controls |
|---|---|
| [`config/schema.json`](../config/schema.json) | Declares keys, required fields and types for the catalogue and pilot CSV files. |
| [`config/pilot_import.json`](../config/pilot_import.json) | Maps historical survey ZIP members, columns and response statuses to the import format. |
| [`config/pilot_policy.json`](../config/pilot_policy.json) | Records confirmed historical protocol decisions, including requirements, availability and OS handling. |
| [`config/proposal_lock.json`](../config/proposal_lock.json) | Records the original proposal checksum, evaluation settings, model parameters and documented protocol changes. |

## Documentation

| File | What to read it for |
|---|---|
| [`docs/REPOSITORY_GUIDE.md`](REPOSITORY_GUIDE.md) | Folder, file and method index. |
| [`docs/PUBLIC_CHOICE_BENCHMARK.md`](PUBLIC_CHOICE_BENCHMARK.md) | Public dataset, nested validation, model settings, benchmark scores and tie-breaker reproduction. |
| [`docs/DATA_DICTIONARY.md`](DATA_DICTIONARY.md) | Catalogue and pilot fields, units, keys and permitted values. |
| [`docs/PILOT.md`](PILOT.md) | Historical local pilot import, private data handling, evaluation commands and limitations. |

## Results and evidence

| File | What it records |
|---|---|
| [`reports/FINAL_REPORT.md`](../reports/FINAL_REPORT.md) | ITM 360 report covering the research scope, data, method, app verification and findings. |
| [`reports/public_choice_benchmark.json`](../reports/public_choice_benchmark.json) | Aggregate public model scores, held-out fold counts, selected settings and paired comparisons. |
| [`ITM 360 Public Model Training History.txt`](../ITM%20360%20Public%20Model%20Training%20History.txt) | Fold-level training and held-out metrics, inner validation accuracy and MLP training loss. |
| [`reports/validation_report.json`](../reports/validation_report.json) | Saved structural validation results for the catalogue and pilot CSV schemas. |
| [`reports/pilot_integration/RESULTS.md`](../reports/pilot_integration/RESULTS.md) | Historical recruitment and eligibility results, baseline reproduction and exploratory comparison. |
| [`reports/pilot_integration/card_offer_links.csv`](../reports/pilot_integration/card_offer_links.csv) | Exact survey-card links to configurations and dated offers. |
| [`reports/pilot_integration/recovery_provenance.json`](../reports/pilot_integration/recovery_provenance.json) | Source filenames and checksums used to verify the historical snapshot and link recovery. |

## Automated tests

| File | What it checks |
|---|---|
| [`tests/test_recommender_app.py`](../tests/test_recommender_app.py) | Streamlit budget and preference searches, tie-break order, listing OS, photo display, theme and study results. |
| [`tests/test_public_choices.py`](../tests/test_public_choices.py) | Public pair parsing, feature differences, grouped validation splits, prediction symmetry and tie scoring. |
| [`tests/test_pilot_integration.py`](../tests/test_pilot_integration.py) | Eligibility, pilot metrics, leakage prevention, exact catalogue and import integrity, and privacy checks using artificial fixtures. |

## Root files and repository settings

| File | What it does |
|---|---|
| [`README.md`](../README.md) | Front page with app setup, research commands, method summary and links to the report and file guide. |
| [`requirements.txt`](../requirements.txt) | Streamlit app dependency. |
| [`requirements-research.txt`](../requirements-research.txt) | Pinned NumPy and scikit-learn dependencies for public training and evaluation. |
| [`requirements-pilot.txt`](../requirements-pilot.txt) | Adds TensorFlow and Keras for reproducing the historical private pilot. |
| [`.streamlit/config.toml`](../.streamlit/config.toml) | Sets the local server address, browser defaults and base theme. |
| [`.githooks/pre-commit`](../.githooks/pre-commit) | Runs the staged-file privacy check before commits when the repository hook path is enabled. |
| [`.gitignore`](../.gitignore) | Excludes local environments, secrets, participant files and work artifacts. |
| [`.gitattributes`](../.gitattributes) | Defines line-ending rules and preserves canonical catalogue CSV bytes for checksum verification. |
| [`staging/README.md`](../staging/README.md) | Describes retired collection storage and points to the historical review tools. |
