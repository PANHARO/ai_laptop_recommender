# Public laptop choice benchmark

This experiment predicts which of two hypothetical laptops a respondent chose. The [Item Response Warehouse export](https://itemresponsewarehouse.org/tables/kantorowicz_2026_rights_computers/) of [Kantorowicz-Reznichenko et al.](https://doi.org/10.1177/2755323X261438858) supplies 13,421 choices from 2,238 U.S. adults. The dataset is CC0 1.0. It does not record Cambodian retailer offers, student budget ceilings, or person-by-laptop suitability ratings.

## Run the benchmark

Install `requirements-pilot.txt` in the Python 3.12 pilot environment as described in the README, then run from the repository root.

```powershell
.\.venv-pilot\Scripts\python.exe -m laptop_pilot compare-public
```

The command downloads the original IRW conjoint v5.0 CSV into memory and prints aggregate JSON. For an offline run, follow the dataset page’s **Download CSV** link and pass the original file with `--input path/to/download.csv`. The checksum verifies the exact CSV version before training. The run uses no student files, saves no respondent-level output and leaves the catalog and pilot untouched.

## Method

Each task has two alternatives and one observed choice. The primary learned models use differences in category indicators for displayed price, brand, processor, RAM and storage. The price baseline picks the cheaper option and gets half credit for an equal-price task. A secondary logistic model adds warranty, dispute resolution, liability and privacy terms. That comparison measures how the additional fields change predictive accuracy in this experiment.

The benchmark uses five respondent-grouped outer folds. Three grouped inner folds select regularization or depth by pairwise accuracy within each outer training set. The encoder fits on the relevant training fold. IDs and alternative position are excluded from the predictors. Logistic regression has no intercept. The forest uses 100 trees with a minimum of eight samples per leaf and searches maximum depths of four and eight. The MLP has 32 and 16 hidden units and searches two L2 penalties. The forest and MLP train on both pair orientations and average complementary predictions in both directions. The random seed is 42.

Pairwise accuracy gives one point for the correct choice and half a point for a prediction tie. The report includes accuracy on equal- and unequal-price pairs and log loss for the learned models. It estimates 95% intervals for paired accuracy differences with 2,000 respondent-cluster bootstrap draws over the out-of-fold predictions. The intervals capture variation across respondents for these predictions. The data were used for a feasibility check before this run, so this is a retrospective benchmark.

## Results

| Method | All pairs | Unequal price | Equal price | Log loss |
|---|---:|---:|---:|---:|
| Choose the cheaper laptop | 60.49% | 65.88% | 50.00% | — |
| Logistic regression | 65.23% | 66.24% | 63.28% | 0.6292 |
| Random Forest | 64.98% | 66.28% | 62.45% | 0.6409 |
| Small MLP | 65.20% | 66.34% | 62.99% | 0.6287 |
| Logistic regression with contract terms (secondary) | 67.85% | 68.06% | 67.43% | 0.6061 |

Logistic regression improved on choosing the cheaper laptop by **4.74 percentage points** (95% interval 4.02 to 5.48). Much of that gain came from the 4,553 equal-price pairs. The intervals for the forest and MLP versus logistic regression both include zero. Adding contract terms improved logistic regression by 2.62 points (95% interval 1.88 to 3.37). The [aggregate run report](../reports/public_choice_benchmark.json) includes fold-specific settings and the remaining comparisons.

The app’s **Study results** tab reads the aggregate JSON above. The **Find a laptop** tab loads the verified Cambodian catalog and uses local offer prices, the shopper’s budget and hardware requirements, and weighted specification matching. Ties are broken by price and then configuration ID. The benchmark measures choice prediction in the U.S. experiment. Cambodian student preference validation remains a separate research question.
