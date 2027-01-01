# NeeruCast engineering notes

## From a water reading to a booking deadline

```mermaid
flowchart TD
    A[React demo with browser storage] --> B[FastAPI demo routes]
    B --> C[Conversation and forecast rules]
    D[WhatsApp webhook] --> E[Verify signature, membership and message ID]
    E --> F[Text report]
    E --> G[Optional voice transcription]
    G --> H[Proposed reading]
    F --> H
    H --> I[Typed confirmation]
    I --> C
    I --> J[(PostgreSQL)]
    J --> K[Hourly alert worker]
    K --> L[Email and eligible WhatsApp replies]
    J --> M[Historical forecast evaluation]
    J --> N[Committee login and cost reports]
```

The demo and live building use the same Python forecast functions. Demo routes reconstruct a simulated history from the browser's copy on each request. A visitor can explore nine alternate scenarios without sending nine requests. The read-only committee preview uses the same monthly cost calculation as a real building. It receives no database connection.

A real building has a private resident link. The committee signs in separately to manage membership, tanker records and prices. The accuracy page exposes a public label and aggregate forecast errors. Keep names and addresses out of that label.

## Decisions worth testing

| Decision | Reason | Evidence |
|---|---|---|
| Calculate use by whole days | Morning and evening consumption can differ substantially | [Forecast tests](../tests/test_forecast.py) |
| Use the median of recent valid days | A single unusually busy day has limited effect | [Forecast engine](../app/forecast.py) |
| Ignore unmeasured incoming water | A rising level alone cannot distinguish inflow from consumption | [Accuracy tests](../tests/test_accuracy.py) |
| Keep the original forecast | Later readings must never improve a past prediction | [Replay tests](../tests/test_accuracy_page.py) |
| Lock the sender row and deduplicate message IDs | Two webhook deliveries should never record the same tanker twice | [Webhook tests](../tests/test_webhook.py) |
| Require typed confirmation for voice | A speech error could change a reading or the size of a delivery | [Voice tests](../tests/test_voice.py) |

## Interpreting the evaluation

Run `python -m tools.evaluate` to reproduce the README table. The fixed end time is 10 AM IST on 14 December 2026. At each eligible reading the test reconstructs the forecast using only events up to that time. For each horizon the evaluator takes the closest reading within three hours and adjusts both predictions to the actual elapsed time. It includes known deliveries and measured tap water in both. A comparison with unmeasured inflow is excluded.

Mean absolute error is the average distance in litres between predicted and measured water levels. An error of 450 litres does not mean a tanker arrived on time. The example uses a single synthetic building with a deliberately regular pattern. Record real measurements across different demand and delivery conditions before claiming predictive performance. The displayed run-out interval illustrates variation in consumption and has no calibrated probability guarantee.

## Pilot checklist

- Measure usable tank volume, full depth and the level where the pump stops. This version assumes one constant-cross-section sump per building, with municipal water and tankers as the sources.
- Set up HTTPS, database backups and a tested restore procedure. CSV export covers readings only. Account settings and saved forecasts need database backups.
- Review Telugu and Hindi messages with native speakers. Confirm a private test number can join, report a level, cancel, correct, and confirm. Check voice notes against the chosen language and test the text fallback.
- Get permission before sending recordings to a speech provider. Set a provider budget. The in-memory quota applies separately to each worker. Voice requests currently run inside the webhook transaction, so slow providers can delay a reply. Measure latency and move processing to a durable queue if traffic grows.
- Verify an urgent alert reaches a consenting committee member by email and test an eligible WhatsApp reply. Confirm repeated hourly checks do not send duplicates.
- Collect readings before and after tap supply. Record actual bookings and arrivals. Review the 24-hour and 48-hour errors, baseline errors and exclusion counts separately. Keep live and replayed data separate.
- Track emergency purchases and actual invoices for the pilot. Estimated cost differences alone cannot establish savings.
