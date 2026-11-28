# ITM 360 Laptop Recommender Final Report

The project delivered a constraint-based laptop finder for Cambodian university
students and an offline benchmark of supervised laptop-choice prediction. The
local app uses verified retailer listings and each shopper’s stated requirements.
An optional public-study tie-breaker ranks equally matched offers with supported specs.
The public experiment measures prediction of choices by U.S. adults. Local
recommendation suitability remains a separate evaluation question.

## Participants and usable observations

| Study or analysis | Participants | Observations and use |
| --- | ---: | --- |
| Original local plan | About 10 for the pilot and 50 complete for the main study, with up to about 60 recruited | About 15 ratings per complete student would yield about 750 with 50 students. The primary evaluation required at least 10 eligible ratings per student. |
| Completed Cambodian pilot | 26 submitted forms, 25 distinct codes after cleaning, 23 students with numeric ratings | 250 numeric ratings across 51 configurations. Budget and hardware checks plus complete profiles left 26 eligible ratings from eight students. Zero students reached the 10-rating threshold. |
| Exploratory local comparison | Seven students with at least two eligible ratings | Five development students contributed 18 ratings and two held-out students contributed seven. This sample supports a feasibility check. |
| Planned local main study | 0 recruited | 0 ratings. The revised study used the public benchmark for supervised evaluation. |
| Public benchmark | 2,238 U.S. adult respondents in the source release | 26,842 profiles yielded 13,421 valid paired choices. Every pair was evaluated once out of fold. |

At 50 complete students, 10–15 eligible ratings each would yield 500–750.
Reaching 1,000 at 15 each would require at least 67 complete students, beyond
the original recruitment target. Repeated ratings within one student provide
multiple observations from the same person. The public models use zero local
pilot ratings. The [pilot audit](pilot_integration/RESULTS.md) documents the
import, the separate budget-only reproduction and the exploratory split.

## Configurations, offers and student ratings

A configuration is a specific hardware combination, identified by model and
delivered CPU, GPU, RAM, storage, display and weight where known. Manufacturer
SKU is optional. When it is unavailable, exact listing evidence and normalized
delivered hardware fields establish configuration identity. A retailer offer
records the price, date, source URL, availability and delivered OS where stated.
The full catalogue contains 51 verified configurations and 60 dated offers.
The survey snapshot links each of its 51 cards to one exact historical offer.
Conflicting or insufficiently specified records remain in review or quarantine.
The pilot adjustment removed the OS question and eligibility filter. The app
displays the recorded OS, or “Not stated” if the listing leaves it blank.

The recovered inventory has three shared cards and four blocks of 12. The
shared cards plus one block account for 15 prompts in a group form. Students
judged each displayed configuration and its recorded price against their own
budget and needs. A score of 1 meant very unsuitable, 3 was the midpoint, and
5 meant very suitable. Skips (49), unable-to-judge responses (18) and self-reported
ineligibility (41) were kept as separate statuses with blank numeric labels.
Blank cells contributed no judgment. The cleaned export preserves responses
by card and lacks per-student assignment logs, so the reported totals come
from retained responses. See the [card-to-offer audit](pilot_integration/card_offer_links.csv).

## Data quality and expert review

Retailer listing evidence establishes what was offered. Students’ ratings
capture perceived affordability and fit. Limited familiarity with software or
hardware can make a suitability judgment unreliable or difficult to make.
Catalogue verification concerns the recorded product and offer facts. Technical
suitability for academic workloads remains unvalidated by an independent panel.

A follow-up should have two computer science instructors or IT professionals
independently judge the same cards for defined academic workloads using
published software requirements and a shared rubric. Record a suitability
judgment and its evidence, allow an insufficient-information outcome, measure
agreement before resolving disagreements, and retain student preferences as a
separate measure. Pilot the rubric and confirm that each proposed student
profile has enough eligible cards before setting recruitment targets.

## Model evaluation and results

The pilot’s primary local comparison was unavailable. The exploratory split
kept each student in one group and used training-only preprocessing. Its two
held-out students provide too little evidence to establish a recommendation
advantage for a learned model.

The public benchmark used five respondent-grouped outer folds. Per fold,
10,733–10,743 paired choices were available for training and 2,678–2,688 for
testing. Three grouped inner folds selected settings using training respondents
only. Encoding was fitted within the training folds and respondent IDs were
excluded as features. Price alone achieved 60.49% pairwise accuracy. Logistic
regression reached 65.23%, a gain of 4.74 percentage points (95% interval
4.02–5.48). Random Forest reached 64.98% and the small MLP 65.20%. The secondary
logistic model with contract terms reached 67.85%. These results estimate
accuracy on held-out respondents in the same U.S. experiment. See the
[method and aggregate report](../docs/PUBLIC_CHOICE_BENCHMARK.md) and the
[source dataset](https://itemresponsewarehouse.org/tables/kantorowicz_2026_rights_computers/).

## Application and verification

Find a laptop first filters the Cambodian catalogue by budget and required
hardware, then ranks eligible listings by weighted specification matching.
By default, cheaper offers appear first when scores tie. The optional public-study
mode uses a separate logistic model trained on RAM, storage and processor vendor.
Only offers with supported levels and tied local preference scores can trade
places. Unsupported offers keep their position. The reduced model scored **59.44%**
in five respondent-grouped folds on the U.S. experiment, below the 60.49%
cheaper-laptop baseline. It was then refit on all 13,421 pairs. Its local
suitability remains unvalidated.

Study results displays both public evaluations. With minimums of 16 GB RAM and
512 GB storage, a US$700 limit returned four offers in either mode. Three had
supported specs and two changed position with the tie-breaker. US$500 returned zero.
Those checks demonstrate constraint handling on the tested inputs. The app
shows dated prices and retailer availability as recorded.

The [repository instructions](../README.md#run-the-app) reproduce the
app and benchmark. Participant-level files and individual ratings remain in
private storage.
