# Frontend integration handoff

The sibling React app uses `src/services/jalmitra.ts` and generated `src/types/v1.d.ts` contracts. Select `VITE_DATA_MODE=api` for JalMitra, `mock` for the standalone simulation or `legacy` for NeeruCast. Use [OpenAPI](openapi.v1.json) for types and [API examples](api.md) for payloads. During development run `npm run dev` with `VITE_API_BASE_URL=http://127.0.0.1:8000`. Vite proxies /api. See [deployment](deployment.md) for production.

## Session lifecycle

Create one session per visitor with an empty POST. The demo stores both credentials in tab-scoped sessionStorage to survive refresh, with a memory fallback when storage is unavailable. Use the session credential for every private call. Keep the supplier header limited to supplier actions. On reset, replace both tokens, clear local orders, cached quotations and pending idempotency keys, and reload home. On a 401, prompt the visitor to start again. Never silently resubmit a booking across sessions.

The Axios wrapper checks HTTP statuses. The store serializes writes, refreshes the home screen, booking history, quotes, analytics, anomalies and ML preview together and keeps mock data separate. After a lost simulation response, refresh status before advancing again.

Generate a fresh `crypto.randomUUID()` on the review screen for each confirmed order. Retry a failed network request with the same key and quote ID. Never call `confirm` from speech recognition, a classifier result, view initialization or a timer. Present the selected supplier, address, quantity, price and expiry before a click. On 409, refresh state before offering another action.

| Frontend concept | v1 source |
| --- | --- |
| Water, capacity, rate, reserve | `home.available_litres`, `capacity_litres`, `hourly_litres` and `reserve_litres`. Use `forecast.next_hour_litres` for adjusted demand |
| Budget, supplier price, outlay | Divide `budget_paise`, `price_paise` and `expenditure_paise` by 100 for INR display only |
| Delivery hours | Divide `delivery_minutes` by 60 |
| Vendor and order | Use `supplier_id` and `booking_id`. Supplier A/B/C replace mock names. Never post vendor prices |
| Submitted → accepted → in transit → arrived | `pending` → `accepted` → `en_route` → `delivered`. Show `rejected` and `cancelled` separately |
| Countdown | Use `hours_to_reserve` or subtract `simulated_at` from `reserve_at`. Format dates in Asia/Kolkata |
| Alerts and usage | `GET /anomalies`, `GET /analytics`, and `home.notifications` |

Render a wait or help message without a confirm button when `recommended_quote_id` is null. Show the exclusion reasons even for cheaper suppliers. Disable parallel simulation ticks and pause timers in inactive tabs. Advance consumption with `{"scenario":"consume","hours":1}`. Refresh `/home` and `/bookings` after each change. For full localization translate UI labels and machine values on the client. NLP templates are localized, while diagnostic and recommendation prose uses English.

## Refresh the contract

From the backend root in PowerShell

```powershell
.\.venv\Scripts\python.exe -m scripts.export_openapi
Copy-Item -LiteralPath .\docs\openapi.v1.json -Destination '..\water tanker planner #frontend\docs\openapi.v1.json'
```
