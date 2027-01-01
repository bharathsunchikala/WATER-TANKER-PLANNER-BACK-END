# NeeruCast · Water Tanker Planner backend

**When should our apartment book its next water tanker?** NeeruCast estimates how long the underground tank will last, then works backwards from delivery history and a 12-hour safety margin.

In the simulated Hyderabad apartment, a four-foot reading leaves about **43.5 hours of usable water**. A tanker takes 30 hours. Allowing 12 hours for delays leaves just **1.5 hours to book**. The final decision stays with the building committee.

[Forecast rules](SPEC.md) and [architecture and pilot checklist](docs/engineering.md)

This folder contains the FastAPI service, PostgreSQL schema, worker and Python tests. For the full demo, keep the React app in the sibling folder `water tanker planner #frontend`. Set `FRONTEND_DIR` to its absolute path if it lives elsewhere.

This independent project has no affiliation with HMWSSB. Demo readings and costs are simulated. Public deployment, live messaging, a language review and a real building pilot are still pending.

## Run the API

Use Python 3.14. In this folder on Windows, run

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.api:create_app --factory --no-access-log
```

Check [API health](http://127.0.0.1:8000/api/health). The API runs without the frontend. It also serves the built app when the frontend contains `dist/index.html`.

## Run the demo

After Python setup, install Node.js 24. Stop the API before running the demo on the same port.

```powershell
.venv\Scripts\python -m tools.run_demo
```

On macOS or Linux use `python3.14` and `.venv/bin/python`. The launcher installs missing frontend dependencies, builds the website and starts a loopback server with empty settings. It needs no database or API keys. Use `--skip-build` for subsequent runs with unchanged frontend code.

1. Open [the demo](http://127.0.0.1:8000). Tap **sump lo 4 feet neellu unnayi**, then **yes**. Watch the water level and booking deadline change.
2. Select **+12 h** in the delivery scenario. The forecast changes to **Book now** while the original reading stays intact.
3. Confirm **tanker vachindi 10000 litres**. Open [the committee preview](http://127.0.0.1:8000/demo/committee) to see the delivery and cost per flat.
4. Switch to Hindi or Telugu. Explore the [historical tanker data](http://127.0.0.1:8000/tankers) for Kondapur and Hyderabad. The [accuracy page](http://127.0.0.1:8000/accuracy) stays empty until a real building is configured.

## Reproduce the forecast comparison

Run `python -m tools.evaluate` in the virtual environment. It replays a fixed 14-day **synthetic** history. Each prediction uses only information available at the time. The baseline repeats the last qualifying day's consumption. Both forecasts receive the same known inflows before comparison.

| Horizon | Matched readings | Mean absolute error | Baseline error | Times closer |
|---|---:|---:|---:|---:|
| 24 hours | 25 | 450 L | 894 L | 18 |
| 48 hours | 23 | 458 L | 1,322 L | 18 |

These numbers illustrate the evaluation method on one designed example. Real-world accuracy and savings are unknown.

## Run the full stack

Use Docker Compose with support for additional build contexts. The default `compose.override.yml` builds the sibling frontend into the app image. For an API-only deployment use `docker compose -f compose.yml up --detach --build --wait` instead. When reusing an existing deployment, keep the original Compose project name with `-p` to reuse its database volume.

1. Copy `.env.example` to `.env` and set a random `POSTGRES_PASSWORD`.
2. Run `docker compose up --detach --build --wait`.
3. Open [the website](http://localhost) and [check database connectivity](http://localhost/api/health).

## Use it for a real building

These commands run on the server, in the project folder.

1. Add the building: `docker compose exec app python -m app.setup_building --name "Our house" --label "real building" --litres 10000 --depth 6 --flats 10`. The label is what the public accuracy page says. The command prints the residents' private link. The last part of the link is the building's code.
2. Set the committee's login: `docker compose exec app python -m app.set_login CODE our-house`. The committee then logs in at `/committee`.
3. Connect WhatsApp: fill in the `WHATSAPP_` settings in `.env`, restart with `docker compose up --detach`, and enter `https://YOUR-ADDRESS/api/whatsapp` as the webhook in Meta's developer pages.
4. On the committee's page, add the watchman. The page shows a join code. The watchman sends `join` and the code to the app's WhatsApp number once.
5. For alerts, fill in the `MAIL_` settings and give the committee members' email addresses.

### Optional WhatsApp voice reports

The integration uses [Meta media retrieval](https://www.postman.com/meta/whatsapp-business-platform/request/ptjyi84/retrieve-media-url) and [Sarvam Saaras v4](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe). Sarvam accepts Ogg Opus audio and supports Telugu, Hindi and English. The listed pay-as-you-go rate was [₹0.49 per minute](https://www.sarvam.ai/api-pricing) at review time. For comparison, [Google Cloud Speech-to-Text V2](https://cloud.google.com/speech-to-text/pricing) listed US$0.016 per minute at the first standard tier. Check prices and data handling before enabling either service.

Leave `SARVAM_API_KEY` empty to disable voice processing. Get permission from participants before setting it and restarting the app. A joined user sends a short voice note in their selected language, then types a confirmation. Use notes under 30 seconds and 512 KiB. The app sends the audio to Sarvam, keeps no audio or transcript on disk and never forwards the transcript to the text AI. Failed recognition asks for text. The app limits attempts to 10 per sender and 50 overall each India day per process. Restarting resets these counters. Use provider-side spending controls as well.

### Reading backup

Copy the readings to your own computer every week. Run this on your computer, with the address and folder of your server:

```
ssh USER@SERVER "cd water-tanker-planner && docker compose exec -T app python -m app.readings save CODE" > readings.csv
```

Readings that were first noted on paper can be loaded too. Write a file with the columns `time,kind,feet,litres,private`, for example `2026-12-13 08:00,level,4.5,,`. Copy it to the server and run this there:

```
docker compose exec -T app python -m app.readings load CODE < paper.csv
```

## See the forecast in the terminal

```
python -m app.demo
```

It prints the forecast for a made-up demo building with 6 feet of water, and what each message would change:

```
Message                      Water now   Time left  Book within   The screen says
6 feet (the start)            40,776 L      70.7 h       28.7 h   Book by 5:30 AM tomorrow
4 feet                        27,184 L      43.5 h        1.5 h   Book by 2:00 AM today
4 feet, then a tanker         37,176 L      63.5 h       21.5 h   Book by 10:00 PM today
Water finished                 5,437 L       0.0 h        0.0 h   Water finished. Book now
```

## How the forecast works

1. The watchman reports the water level, tanker bookings, tanker arrivals and tap water.
2. The water used between two levels is what was there, plus what tankers brought, minus what is left. If tap water came in between, that stretch is skipped, because nobody knows how much came.
3. The use is spread over whole days. The typical day is the median of the last 7 good days.
4. The run-out time is always a range, from a high-use day to a low-use day.
5. The delivery delay comes from this apartment's own bookings and arrivals. Until 5 are recorded, it is 48 hours.
6. Book-by time = run-out time - delivery delay - 12 hours to be safe.

There is no machine learning. Every rule has a number and a test. The rules are in [SPEC.md](SPEC.md), section 4.

## The code

| File | What it does |
|---|---|
| [app/forecast.py](app/forecast.py) | The forecast, in plain functions |
| [app/main_line.py](app/main_line.py) | Picks the one line the screen shows |
| [app/messages.py](app/messages.py) | Reads a message with simple rules, in Telugu, Hindi, English or a mix |
| [app/ai_reader.py](app/ai_reader.py) | Asks Claude Haiku when the simple rules can't read a message |
| [app/conversation.py](app/conversation.py) | Answers a message, and saves only after "yes" |
| [app/texts.py](app/texts.py) | Every sentence in 3 languages, and how times and numbers look |
| [app/screen.py](app/screen.py) | What the website draws |
| [app/limits.py](app/limits.py) | Limits for visitors |
| [app/api.py](app/api.py) | The web addresses |
| [app/database.py](app/database.py), [app/schema.sql](app/schema.sql) | The database, in plain SQL |
| [app/whatsapp.py](app/whatsapp.py), [app/watchman.py](app/watchman.py) | Receives, answers and sends WhatsApp messages |
| [app/voice.py](app/voice.py) | Transcribes short reports when enabled |
| [app/alerts.py](app/alerts.py), [app/hourly.py](app/hourly.py), [app/mail.py](app/mail.py) | Decides on alerts once an hour, and sends them |
| [app/accuracy.py](app/accuracy.py) | Compares old forecasts with real readings |
| [app/costs.py](app/costs.py) | What the tankers of a month cost |
| [app/admin.py](app/admin.py), [app/passwords.py](app/passwords.py) | The committee's login and pages |
| [app/settings.py](app/settings.py) | The settings from `.env` |
| [app/setup_building.py](app/setup_building.py), [app/set_login.py](app/set_login.py), [app/readings.py](app/readings.py) | Commands: add a building, set its login, copy its readings |
| [tools/prepare_tanker_data.py](tools/prepare_tanker_data.py) | Picks the public tanker data for the website |
| [app/demo.py](app/demo.py) | The made-up demo building |
| [compose.yml](compose.yml), [Dockerfile](Dockerfile), [Caddyfile](Caddyfile) | The server |
| [tests/](tests/) | The tests, named after the rules |

A message goes this way: `api.py` receives it, `conversation.py` answers it with `messages.py` and `forecast.py`, and `screen.py` turns the new forecast into the drawing.

## Run the tests

On Windows:

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

On Mac or Linux, use `python3.14 -m venv .venv` and `.venv/bin/python` instead.

The database tests are skipped unless `TEST_DATABASE_URL` points to a disposable PostgreSQL database whose name ends with "test". **The tests drop and recreate its public schema.** Never use a database with data you need.

Browser checks and screenshots live in the frontend. Its README explains how to run them. Backend CI runs Python tests with PostgreSQL, checks the API through Caddy and scans the Git history for secrets.

## Credits

- Tanker bookings: Hyderabad Metropolitan Water Supply and Sewerage Board, on the [Telangana Open Data Portal](https://data.telangana.gov.in). The numbers come from the copy that [Neer Vazhvu](https://www.neervazhvu.org/hyderabad/tanker) made on 3 November 2026.
- Font: [Anek](https://github.com/EkType/Anek), under the SIL Open Font License.
