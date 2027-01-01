# Frontend integration handoff

The sibling frontend uses `src/services/client.ts` with Axios and a Vite proxy for `/api`. Keep `VITE_API_BASE_URL=http://127.0.0.1:8000` as an origin. Prefix each request path with `/api/v1` exactly once. Use [OpenAPI](openapi.v1.json) to generate types, and [API examples](api.md) for end-to-end payloads. The existing mock screens and legacy `src/api.ts` client remain unchanged. Switching the current website to its legacy API mode alone does not connect the booking UI.

## Session lifecycle

Create one session per visitor with an empty POST. Store both credentials in memory. Use the session credential for every private call. Keep the supplier header limited to supplier actions. On reset, replace both tokens, clear local orders, cached quotations and pending idempotency keys, and reload home. On a 401, prompt the visitor to start again. Never silently resubmit a booking across sessions.

The existing Axios client accepts all HTTP statuses. Check `status` before rendering a payload. A small adapter could look like this.

```ts
import { api } from "./services/client"

const root = "/api/v1"
async function request(method: string, path: string, data?: unknown,
                       headers: Record<string, string> = {}) {
  const res = await api.request({ method, url: root + path, headers, data })
  if (res.status >= 400) throw Object.assign(new Error("JalMitra request failed"), {
    status: res.status, detail: res.data.detail
  })
  return res.data
}

export async function startDemo() {
  const session = await request("POST", "/demo/session")
  const auth = { Authorization: "Bearer " + session.session_token }
  const dispatch = { ...auth, "X-Supplier-Token": session.supplier_token }
  return {
    home: () => request("GET", "/home", undefined, auth),
    quotes: () => request("POST", "/recommendations", undefined, auth),
    interpret: (text: string) => request("POST", "/nlp/interpret", { text }, auth),
    confirm: (quote_id: string, key: string) => request("POST", "/bookings",
      { quote_id, confirmed: true }, { ...auth, "Idempotency-Key": key }),
    accept: (id: string) => request("PATCH", "/bookings/" + id + "/status",
      { status: "accepted" }, dispatch),
    deliver: () => request("POST", "/simulator/update",
      { scenario: "tanker_delivery" }, dispatch)
  }
}
```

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
