# Database and transaction design

JalMitra uses one SQLAlchemy engine per FastAPI lifespan and one transaction per request. The default file is `data/jalmitra.sqlite3`. The app applies the [Alembic revision](../migrations/versions/c51b6257c4c6_initial.py) before accepting traffic. A new session is the unit of seeding, so the app never shares a default apartment between visitors.

```mermaid
erDiagram
    DEMO_SESSIONS ||--|| APARTMENTS : owns
    APARTMENTS ||--|{ USERS : roles
    APARTMENTS ||--|| WATER_TANKS : contains
    WATER_TANKS ||--|| IOT_DEVICES : monitors
    WATER_TANKS ||--|{ WATER_READINGS : records
    APARTMENTS ||--o{ WATER_CONSUMPTION : uses
    APARTMENTS ||--|{ TANKER_SUPPLIERS : lists
    TANKER_SUPPLIERS ||--|| TANKERS : operates
    TANKERS ||--o{ PRICE_QUOTES : offers
    PRICE_QUOTES ||--o| BOOKINGS : confirms
    BOOKINGS ||--|{ DELIVERY_HISTORY : progresses
    BOOKINGS ||--o| EXPENDITURES : costs
    APARTMENTS ||--o{ NOTIFICATIONS : receives
    APARTMENTS ||--o{ PREDICTIONS : forecasts
    APARTMENTS ||--o{ ANOMALIES : flags
```

## Scope and identity

Session creation generates two independent URL-safe random 32-byte tokens. The database stores SHA-256 digests. A bearer resolves the visitor's apartment. The API takes no caller-selected apartment ID. Quote and booking lookups use both apartment and resource IDs. Both credentials expire after 12 hours by default. Reset deletes the parent and automatically cascades to the managed records. Creating another session also purges expired sessions. Expiry checks apply even between purges.

The users table records three fictional personas. The caretaker and admin share the visitor's session rights. The supplier token is an additional permission to simulate acceptance, rejection, dispatch and delivery. Because the visitor receives both tokens, this is only role switching. A production system would need independently authenticated accounts, tenant membership and audited authorization.

## Invariants

- Schema checks constrain tank volume, reserve, prices, capacities, statuses and nonnegative consumption. Foreign keys cascade deletes. SQLite enables enforcement on every connection. Indexes support expiry, scoped queries, tank readings and event history.
- Writes acquire `BEGIN IMMEDIATE` on SQLite or a session row lock on PostgreSQL before checking the current state. A unique apartment and idempotency key pair prevents duplicate orders. Unique `quote_id` prevents quote reuse. A nullable active slot is 1 on open orders and null on terminal orders. A unique constraint permits one active order and many closed orders per apartment.
- The server rechecks current eligibility, price and real-time expiry. A single transaction records each transition. Delivery validates capacity, raises the balance, records a reading, creates exactly one expense per booking, appends history and queues a dashboard notification. Analytics reads the committed rows. An overflow rolls back even accelerated dispatch.
- Manual changes correct the level. Only simulated consumption advances usage totals. Municipal inflow creates no expense. Consumption is limited to available volume. Predictions are saved when simulation or reading changes occur. On-demand previews leave history intact.
- Timestamp columns store naive UTC consistently across the two databases. The API serializes UTC with an offset. Simulation time can advance independently of audit time.

## Schema changes

Modify `app/models/tables.py`, then run `python -m alembic revision --autogenerate -m description` against an up-to-date development database. Review the proposed migration, then run `python -m alembic upgrade head` and `python -m alembic check`. For PostgreSQL use a dedicated database with a `postgresql+psycopg://` URL in `JALMITRA_DATABASE_URL`. Existing NeeruCast migrations and tables remain independent.
