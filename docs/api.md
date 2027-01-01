# JalMitra API v1

Use `http://127.0.0.1:8000/api/v1`. [Swagger](http://127.0.0.1:8000/docs) and [the exported schema](openapi.v1.json) describe request and response types. Supply JSON for request bodies. All times use ISO 8601 UTC, quantities use litres, delivery estimates use minutes and money uses integer paise. IDs are opaque strings.

| Method | Path | Input and result |
| --- | --- | --- |
| GET | `/health` | Public. Returns `{"ok":true}` after a database query |
| POST | `/demo/session` | Public. No body. Returns credentials and expiry with HTTP 201 |
| POST | `/demo/reset` | No body. Deletes this session and returns fresh credentials |
| GET | `/home` | Apartment, current level, planning forecast, active booking and ten latest notifications |
| POST | `/readings` | `{"available_litres":4500}` returns updated `home` and anomaly `assessment` |
| GET | `/predictions` | Optional `mode=ml` (default) or `mode=demo`. Returns 24 hourly values, totals and timings |
| GET | `/suppliers` | Fictional suppliers and trucks with price, reliability and availability |
| POST | `/recommendations` | No body. Returns ranked suppliers, exclusion reasons, quotes, forecast and decision |
| POST | `/bookings` | Requires confirmed quote and idempotency header. Returns an order |
| GET | `/bookings` | Orders newest first with history |
| GET | `/bookings/{booking_id}` | One order with history |
| PATCH | `/bookings/{booking_id}/status` | `{"status":"accepted"}` returns updated order |
| POST | `/simulator/update` | A scenario. Returns `home` and assessment of the last step |
| GET | `/analytics` | Session totals, last 168 consumption points, counts by status and number of alerts |
| GET | `/anomalies` | Latest 50 alerts with severity, model score, explanation and recommended action |
| POST | `/nlp/interpret` | Text and optional `language` of `en`, `te` or `hi`. Read-only suggestion |
| GET | `/ml/metrics` | Public. Measured validation, test and NLP results |

## Example sequence

Start with `POST /demo/session`. Example credential values below are placeholders.

```json
{"session_token":"<private token>","supplier_token":"<private supplier token>","expires_at":"2027-01-02T00:00:00Z"}
```

Send `Authorization: Bearer <session_token>` on all private requests. Never put tokens in the URL. `POST /nlp/interpret` accepts a transcript.

```json
{"text":"Book a water tanker","language":"en"}
```

Example response (confidence can vary after retraining)

```json
{
  "intent":"book_tanker",
  "confidence":0.9724,
  "entities":{"language":"en","quantity_litres":null,"water_percentage":null,"urgency":"normal"},
  "suggested_action":"review_quotes",
  "localized_response":"Review quotes and confirm a booking separately."
}
```

Call `POST /recommendations`. The server sorts eligible trucks by price and then travel time. Exclusions cover sensor failure, unavailability, unsuitable water, reliability below 90%, insufficient storage now, budget and arrival after reserve. An active booking, insufficient room or more than 12 hours to reserve leads to `wait` in normal operation. An offline sensor or no timely eligible truck under pressure yields `needs_help`. Only `offer` issues quotes. Example response excerpt follows.

```json
{
  "decision":"offer",
  "recommended_quote_id":"45ccbb614b54466988c706875d3c27d2",
  "forecast":{"mode":"demo","hours_to_reserve":8,"next_hour_litres":500,"next_24h_litres":12000},
  "suppliers":[{"name":"Supplier A","price_paise":150000,"litres":5000,"delivery_minutes":180,"reasons":[]}]
}
```

After explicit user confirmation, `POST /bookings` with `Idempotency-Key: demo-order-001` and the actual returned quote ID.

```json
{"quote_id":"45ccbb614b54466988c706875d3c27d2","confirmed":true}
```

Example response

```json
{
  "booking_id":"3097ef9f419b48f58c5d1689f9403159",
  "quote_id":"45ccbb614b54466988c706875d3c27d2",
  "supplier_id":"3e8f42db92ca4a6ab212452fc0275bc9",
  "litres":5000,"price_paise":150000,"status":"pending",
  "created_at":"2027-01-01T12:01:00Z",
  "history":[{"status":"pending","changed_at":"2027-01-01T12:01:00Z"}]
}
```

Use `PATCH /bookings/{booking_id}/status`. Include `X-Supplier-Token: <supplier_token>` in addition to the bearer except for cancellation. These are the legal transitions.

| Current | Allowed |
| --- | --- |
| pending | accepted, rejected, cancelled |
| accepted | en_route, cancelled |
| en_route | delivered |
| delivered, cancelled, rejected | terminal |

Rejecting a pending order takes its supplier offline in this session until reset. Accelerate an accepted or en-route order via `POST /simulator/update` with `{"scenario":"tanker_delivery"}` and both headers. An accepted order records the intermediate en-route status. Overflow aborts the whole change.

## Simulator inputs

| Scenario | Effect |
| --- | --- |
| `manual` | Requires integer `available_litres` from 0 to 20,000. Restores sensor |
| `normal` | Clears elevated demand and restores sensor while retaining current level |
| `consume` | Advances current profile automatically for `hours` (1–24, default 1) |
| `summer`, `high_demand`, `leakage` | Set persistent demand ×1.36, demand ×2 or +450 L/h respectively and advance `hours` |
| `low_water` | Sets 1,600 L and restores sensor |
| `municipal_supply` | Adds positive integer `supply_litres` subject to tank capacity |
| `sensor_failure` | Marks readings unreliable and prevents quotes until restored |
| `tanker_delivery` | Advances a previously accepted order with supplier authorization |

Except for delivery, a request can also set `residents` (1–500) and `mode` (`demo` or `ml`). The demand profile persists through manual and supply events. The simulation advances only on consumption steps. `simulated_at` anchors forecast dates. Quote and credential expiry and audit entries follow wall time. `book_by` is the latest simulated order time for the cheapest eligible option and is null without one. Forecasts assume no further inflow.

## Errors

HTTP 401 indicates missing or expired session, 403 missing supplier permission, 404 unknown or foreign resource and 409 a state conflict such as `{"detail":"Quote expired"}`. HTTP 422 includes an array of errors under `detail` with `loc`, `msg` and `type`. A fresh quote requires a fresh key. Reusing the same quote and key returns the existing order, including its latest status.
