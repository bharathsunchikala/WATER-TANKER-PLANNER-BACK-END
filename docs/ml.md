# Synthetic data and measured performance

## Reproduce the experiment

Run these from the backend directory in the installed virtual environment. Stop any running server before retraining and restart it afterward to load the new bundle.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m scripts.generate_dataset
& $python -m app.ml.train_model
& $python -m app.ml.evaluate_model
```

The [generator](../scripts/generate_dataset.py) writes `data/synthetic_hourly.csv` using NumPy seed 42. The [training entry point](../app/ml/train_model.py) produces [labelled intents](../data/synthetic_intents.csv), `data/models.joblib` and [metrics.json](../data/metrics.json). The evaluation command reloads the saved model and independently calculates the test metrics. Only load trusted, locally built Joblib files.

## Demand experiment

All 17,544 hourly records are synthetic. Dates span January 2024 through December 2025 in India time. Occupancy varies daily from 155 to 215. Synthetic temperature follows monthly and diurnal patterns. A 24-hour profile includes morning and evening peaks, later weekend demand, summer increases, random fluctuations, sustained extra loss and sparse spikes.

Municipal supply is attempted at 05:00 and capped at free space. A fictional 5,000 L delivery occurs below 3,500 L after municipal supply. Each row checks that storage after inflow stays within 20,000 L, that final volume is nonnegative, and that the next interval opens at the preceding closing volume.

```text
tank_litres = starting_litres + municipal_litres + tanker_litres - usage_litres
```

[Feature construction](../app/ml/preprocess.py) keeps calendar and cyclical hour features, weekend, season indicators, temperature and occupancy. It shifts consumption by 1 and 24 hours and uses six-hour and 24-hour means ending at the previous interval. Excluded fields include current usage, closing volume, inflows, spike and leak markers. After 24 warm-up rows the chronological split contains 12,264 training, 2,628 validation and 2,628 test rows. There is no shuffle. The historical baseline predicts the training mean.

| Candidate | Validation MAE, L | RMSE, L | R² |
| --- | ---: | ---: | ---: |
| Historical mean | 219.08 | 266.64 | −0.0016 |
| Linear regression | 87.28 | 124.29 | 0.7824 |
| Random forest | 54.62 | 90.30 | 0.8851 |
| Gradient boosting | 54.39 | 89.85 | 0.8863 |

Gradient boosting won by validation MAE. Only the selected model was evaluated on the test period. Measured one-hour test results were **MAE 54.35 L, RMSE 95.70 L, R² 0.8535**. The random forest was close on validation. This single split provides little evidence that the winning algorithm will generalize better.

Evaluation is rolling one step ahead with actual prior readings and synthetic temperature and occupancy assumed available for the target hour. The API uses a monthly temperature curve and current occupancy. Missing history starts at the occupancy-adjusted baseline. The next 24 steps recursively use earlier predictions. Scenario multipliers and simulated loss are applied explicitly. The reserve and depletion times interpolate within an hour, repeating the projected day when necessary and assuming no new supply. The fixed interview mode uses 500 L/h at 200 residents before scenario adjustments.

These scores do not measure recursive 24-hour error, real apartment accuracy, tanker arrival risk or financial savings. Real evaluation would need independent apartment histories, reliable timestamps and future covariates that were actually available at forecast time.

## Anomaly detection

Isolation Forest fits hour, usage and change from the prior hour on training rows only, with 64 trees and 2% assumed contamination. The API reports the negative of `score_samples`. Larger values indicate more unusual observations. This is a model score, not a probability of leakage. A device failure can trigger a warning even without a model score (returned as zero).

Additional checks detect an abrupt manual loss of 1,200 L, demand at least twice the occupancy-adjusted rate, three successive overnight intervals at or above 300 L between midnight and 06:00 IST, and usage above the mean plus three standard deviations of up to 24 prior intervals (minimum six observations and 50 L deviation floor). The `JALMITRA_` settings override these thresholds. A leakage profile or demand at least 1.8 times typical usage prompts inspection. The simulation cannot confirm a physical leak.

## Language experiment

[Utterances and training](../app/ml/language.py) cover nine water intents and an unknown class. NFKC normalization, decimal conversion, case folding and whitespace handling preserve Telugu and Hindi marks. Selected Romanized words help detect code mixing. Explicit `language` overrides the response language.

The training file includes 306 examples including polite variants. Thirty independently listed synthetic phrases are held out, three per class. Character-boundary TF-IDF n-grams of lengths 2–5 feed logistic regression. Predictions below 0.42 confidence or with less than 0.12 separation between the two best classes fall back to unknown. The classifier with fallback scored **25/30 (83.3%)** and the regex baseline **26/30 (86.7%)**. This tiny authored set favors familiar wording. No real voice recordings were evaluated.

The API further checks negation and entity bounds and handles percentage reports. `confidence` describes the top classifier output before these safeguards. It is uncalibrated. Text interpretation provides localized review instructions and never authorizes a booking.
