# Water Tanker Planner: what we build and the rules

Water Tanker Planner tells an apartment when its water will finish and by when it must book a tanker.

Version 1, 30 December 2026. When a rule changes, change it here first, then in the tests, then in the code. Rules have numbers (F1, M1 and so on) so that tests and reviews can point to them.

## 1. The product

**The problem.** Hyderabad apartments notice too late that the sump (the underground water tank) is empty. Then they pay high private tanker rates.

**The one question it answers.** When will our water finish, and by when must we book?

| Person | What they do |
|---|---|
| Watchman | Sends WhatsApp messages about the water |
| Committee member | Checks the history, the tanker log and the cost, and gets the alerts |
| Resident | Opens the main screen |
| Visitor | Tries the demo on the home page, with no login |

### What makes it different (never cut these)

1. **The watchman needs no new app.** The watchman sends a WhatsApp message in Telugu, Hindi, English or a mix. The app replies with what it understood and saves only after "yes".
2. **It gives a book-by time, not only a run-out time.** It learns the real delivery delay from this apartment's own "booked" and "arrived" messages.
3. **It proves itself.** A public page compares the level it predicted 24 and 48 hours ahead with the real reading, against a simple baseline.
4. **Anyone can try it.** The home page has a chat box with a demo apartment. A visitor types a message and sees the level and the book-by time change. No login. A visitor with no technical background must understand the page in 10 seconds.

### What version 1 does not do

- No machine learning. The forecast is plain Python with tests.
- No borewells. It is for sumps filled by tankers and municipal tap water.
- One sump per building.
- It never books a tanker. People do that.

## 2. The two buildings

| | Demo building | Real building |
|---|---|---|
| Used for | The chat box on the home page | Real readings for the accuracy page |
| Sump | 20 x 12 x 8 ft, 54,368 litres | 10,000 litres, 6 ft deep until measured |
| Homes | 24 | 10 |
| Daily use | 12,000 litres (500 per home) | Learned from the readings |
| Tap water | Some days | Every day |
| Delivery delay | 30 hours, from 6 demo deliveries | 48 hours until 5 real deliveries |
| Public data area | Kondapur | Set when known |

The demo history covers the last 14 days and always ends at the present time, so it never looks old.

## 3. Messages

**M1. The five messages**

| Message | Meaning | What is saved |
|---|---|---|
| `sump lo 4 feet neellu unnayi` | 4 feet of water in the sump | Level: 4 ft |
| `tanker book chesanu` | Tanker booked | Booking |
| `tanker vachindi 10000 litres` | Tanker arrived | Arrival: 10,000 litres |
| `nalla neellu vachayi` | Municipal tap water came | Tap water |
| `neellu ayipoyayi` | Water finished | Level: where the pump stops |

- **M2. Languages.** Telugu, Hindi, English or a mix, in English letters or in the language's own script.
- **M3. Save only after "yes".** The reply says what the app understood. "yes", "ok", "avunu" and "haan" save it. "no", "kaadu" and "nahi" drop it. Only one message waits at a time, and a newer one replaces it. With no answer in 12 hours, it is dropped. The saved time is when the message was sent, not when "yes" came. "no, 5 feet" corrects the level that waits. Something that was denied is never saved. A message that arrives late, after a newer one, does not answer or replace the newer one.
- **M4. Levels.** Accept `4 feet`, `4.5 feet` and `4 feet 6 inches`. A level below 0 or above the full depth is not saved. The app asks again.
- **M5. Missing numbers.** "Tanker arrived" without litres: ask "5,000 or 10,000 litres?". If the litres can't fit in the sump, or tap water came and no level was sent, ask for the level now.
- **M6. Tap water needs two readings.** The watchman sends the level just before and just after. The difference is the tap water in litres. It is known only if the two readings are at most 4 hours apart. Otherwise the quantity is unknown.
- **M7. Strange jumps.** If the level rises and no tanker or tap water was reported, ask "Did tap water come?". "Tanker came" is an answer too. Both are saved just before that level, because the level already includes the new water.
- **M8. Simple rules first, AI second.** Simple rules read the message. They understand it only when they know every word in it, because one unknown word can turn the meaning around ("tanker nai aaya" means that it did not come). Only when they fail does the app ask Claude Haiku 5.5 (`claude-haiku-5-5`). The AI gets only the message text, never a name or number. It must answer with one of the five meanings or "don't know", and M3 still applies.
- **M9. The app works without AI.** With no key, no credit, an error or a reached limit, the reply shows the example messages instead.
- **M10. Optional voice notes.** After signature, membership and duplicate checks, accept short WhatsApp voice reports in Telugu, Hindi or English. Send only audio to the configured speech service. Never persist audio or transcripts. A voice report starts a new proposal and cannot confirm, join, or delete. Require a typed confirmation. If the note fails, ask for text and make clear what is still pending.

## 4. Forecast rules

Plain Python functions with tests. A *reading* is a confirmed level or "water finished" message. A *gap* is the time between two readings in a row.

- **F1. Litres.** `litres = length x width x water depth x 28.3168`, all in feet. If only the capacity is known, `litres per foot = capacity / full depth`.
- **F2. Usable water.** The pump can't reach the bottom 10% of the capacity (editable). `usable = litres - that 10%`, never below 0.
- **F3. Water used in a gap.** `used = litres at the start + tanker litres that arrived - litres at the end`.
- **F4. Skip a gap when** tap water came in it, it ends with "water finished" (we don't know the exact time), the result of F3 is below 0, or the tanker litres could not have fitted in the sump. To check that, work out how full the sump was when the tanker came, with steady use until then.
- **F5. Work in whole days.** Spread the litres of each good gap evenly over its hours. For each day, India time: `day use = litres in good hours / good hours x 24`. A day counts only with at least 18 good hours. A day with no water use at all does not count either: people always use some, so it means an old level was sent again. Reason for whole days: people use more water by day than at night, so a median of single gaps jumps up and down.
- **F6. Daily use.** Take the last 7 counted days, none older than 14 days. The typical use is the median. The low and high use are the lower and upper quartile, so they cover the middle half of the days.
- **F7. Not enough data.** With fewer than 5 readings or fewer than 3 counted days, say "not enough data" and show what is missing. With two readings a day, the first forecast comes on about day 5.
- **F8. Level now.** `last reading - typical use since then + tankers since then`, never above full and never below where the pump stops. Add a tanker to the water that is really there, also when the reading was below where the pump stops. If tap water came after the last reading, the level is unknown, so ask for it. If the last reading is over 48 hours old, ask for a new one. In both cases show no forecast.
- **F9. Run-out time.** Always a range, from `usable / high use` to `usable / low use`. Never one exact time. If both ends fall in the same half hour, show that half hour as the range.
- **F10. Delivery delay.** The hours from "booked" to "arrived". Use 48 hours until 5 real deliveries are recorded. After that, use the upper quartile of the last 10, which is the time within which 3 out of 4 tankers came. An arrival belongs to the oldest open booking. A booking with no arrival in 7 days is not counted.
- **F11. Book-by time.** `run-out at typical use - delivery delay - 12 hours`. If that time is now or has passed, the answer is "book now". Round shown times down to the half hour. Round first, then compare with now, so the screen never shows a time that has passed.
- **F12. Never promise tap water.** Book-by does not count on tap water that has not come. A second line shows "if tap water comes as usual": `usable / (typical use - usual tap water)`. Usual tap water is the measured tap litres of the last 7 days, divided by 7. Show the line only with 3 or more measured supplies in those days. Show it as a number of days, not as a time. If tap water covers the whole use, say so.
- **F13. Tanker on the way.** After "tanker booked", show the expected time (`booked time + delay`) instead of "book now", and warn if the water may finish first. Once the expected time has passed, warn if the water may finish in the next 12 hours. If the tanker is 12 hours late, ask if it came.
- **F14. Small sump.** If even a full sump can't last `delay + 12 hours`, the answer stays "book now" and the screen explains why.

**Checks that must be tests**

| Input | Right answer |
|---|---|
| 10 x 10 ft sump, 4 ft of water | 11,327 litres |
| 20 x 12 x 8 ft sump, full | 54,368 litres |
| 10,000 litre sump, 6 ft deep | 1,667 litres per foot |
| 30,000 usable litres, 12,000 a day, 48 hour delay | 60 hours left, "book now" |
| Demo building: 6 ft, 30 hour delay | 70.7 hours left, book by in 28.7 hours |
| Demo building: 4 ft | 43.5 hours left, book by in 1.5 hours |
| Demo building: 4 ft plus a 10,000 litre tanker | 63.5 hours left, book by in 21.5 hours |
| Full 10,000 litre sump, 5,000 a day, 48 hour delay | 43.2 hours left, "book now", with the F14 explanation |
| 12,000 a day, 70% of it between 8 am and 8 pm | Daily use 12,000, not 16,800 or 7,200 |
| Only 4 readings | "Not enough data" |
| One reading a day, tap water every day | "Not enough data" |
| Readings before and after tap water every day | A forecast on day 5 |
| 4 recorded deliveries | Delay stays 48 hours |
| Deliveries of 10, 12, 20, 40 and 44 hours | Delay is 40 hours |

## 5. What the screen says

Use the first line in this table that is true.

| Situation | Main line |
|---|---|
| Last reading over 48 hours old, or tap water came after it | "Please send a new level", and why |
| "Water finished" was the last news | "Water finished. Book now", or the expected time if a tanker is booked |
| Tanker booked and not yet arrived | "Tanker booked. Expected by 4:30 PM tomorrow" |
| Too few readings or days (F7) | "Not enough data yet", and what is missing |
| Book-by time is now or has passed | "Book now" |
| Anything else | "Book by 6:00 PM today" |

## 6. Design

- **D1.** Phone first. The main screen is a drawing of the sump filled to its real level. Big text.
- **D2.** The drawing has two marks. "Runs out" is where the pump stops. "Book by" is the level at which you must book: `pump limit + typical use x (delay + 12 hours)`. When the water touches "book by", the answer is "book now". If that mark would be above the top, draw it at the top and show the F14 explanation.
- **D3.** It must not look like a template dashboard: no sidebar, no grid of number cards.
- **D4.** It opens in English, with a switch to Telugu or Hindi. The choice is remembered. A native speaker checks the Telugu and Hindi before the link is shared.
- **D5.** Use 12-hour times and Indian number style (3,39,508). The drawing also has a text version for screen readers.

## 7. The "try it" box

- **T1.** Each visitor gets a private copy of the demo building, kept in the visitor's own browser. One visitor never changes what another one sees.
- **T2.** The server reads the message, works out the answer and forgets it. It does not save or log what visitors type.
- **T3.** Example messages and "yes" are also buttons, so a visitor can try it with two taps.
- **T4.** The demo starts at 6 ft. "4 feet" moves the book-by time from about 29 hours to about 1.5 hours away. A 10,000 litre tanker then moves it to about 21.5 hours. "Water finished" gives "book now".
- **T5. Limits, so strangers can't run up the AI bill.** 200 letters a message, 30 messages an hour for each visitor, 5 AI reads a day for each visitor, and 50 AI reads a day for all visitors together (at most about Rs 35 a month). WhatsApp has its own limit of 50 AI reads a day. Visitor counts stay in memory and are never saved.
- **T6.** AI credit is prepaid, with automatic top-up turned off.
- **T7. What-if analysis.** Visitors can change consumption and delivery delay for the current demo level. Scale all three daily-use estimates together. Use F9 and F11, show the safety allowance and the run-out range, and leave the chat and real records untouched. Hide this exercise when the level is unknown, water has run out or a booking is open.
- **T8. Committee preview.** Show the visitor's demo history and monthly costs for 24 flats with clearly labelled example prices. The preview has no access to stored buildings, people, logins or changes.

## 8. The accuracy page

- **A1.** Only real tanks, each labelled as what it is, for example "real building" or "real home tank". Demo data is never used here, and a test checks that.
- **A2.** When a real reading is saved, the app also saves its forecast for 24 and 48 hours later. A saved forecast is never changed.
- **A3.** The baseline says "people will use the same as on the last counted day".
- **A4.** Compare each forecast with the real reading closest to 24 or 48 hours later, if it is within 3 hours of that time. Work out the prediction for the exact time of that reading.
- **A5.** Add known water that came in between (tankers, measured tap water) to both predictions. If unknown water came in, leave that comparison out, and show how many were left out.
- **A6.** For 24 and 48 hours, show the number of comparisons, the average error in litres and as a share of the sump for both, and how often Water Tanker Planner was closer.
- **A7.** With fewer than 10 comparisons, say "too early to judge". If the baseline does better, say so.
- **A8.** Readings noted on paper before the app was live can be loaded later. The app replays them in order, and each forecast may use only readings from before its own time. The page labels these results "replayed". Only the readings from the file get a replayed forecast.

## 9. Cost

- **C1.** Water board prices, editable: Rs 500 for 5,000 litres and Rs 1,000 for 10,000 litres (domestic, reported in February 2026).
- **C2.** The committee types the private price. The real building gets no made-up default.
- **C3.** Show the month's tankers and total cost, the cost per flat (`total / flats`), and what the same litres would cost at the other price.
- **C4.** A tanker counts as a water board tanker unless the message says "private" or the committee changes it in the tanker log.

## 10. Public data page

- **P1. Source.** Telangana Open Data Portal, dataset `hyderabad-metropolitan-water-supply-and-sewerage-board-hmwssb-water-tankers-data` (ID `7f408a3a-7cdb-4d33-bfa3-1869f88c0e25`). Monthly files from January 2022 with year, month, division, section, noofbookings and delivered.
- **P2.** Show bookings and delivered share for the apartment's section, starting with Kondapur. Credit the source on the page.
- **P3.** December 2022 is empty. Show a gap and don't guess the numbers.
- **P4.** Sections were redrawn in February 2026. Never add or directly compare old and new ones. Newer files have separate rows such as `KONDAPUR`, `KONDAPUR (NEW)` and `KONDAPUR (DIV 15) (OLD)`. Show each under its own name.
- **P5.** The data has no delivery delay, price or cancellation reason. Never claim it does.
- **P6.** Open the real files first and check what is in them, before building the page.
- **P7. The dataset is missing.** On 30 December 2026 the portal answered "not found" for this ID, and none of its 365 listed datasets mentioned tankers. Check the portal again at stage 5. If it is still missing, use the public copy from the Neer Vazhvu project ([fixed version](https://github.com/SundareshPrasanna/neer-vazhvu/blob/a99a56d8cf093b5f9b6c50ba25163ce19151f536/public/data/hyderabad-tankers.json)) and credit both. It was made from the portal's files on 3 November 2026.
- **P8.** Neer Vazhvu reports that the portal refuses downloads from GitHub's servers. Download the files on a laptop, not in GitHub Actions.

**What that copy shows.** City totals by month, but section totals only for two periods. Kondapur had 339,508 bookings from January 2022 to January 2026, with 339,397 delivered. City-wide, the delivered share was 98% or more in every month until May 2026, then between 89% and 94% from June to October 2026. No reason is given, so the page gives none.

## 11. WhatsApp and alerts

- **W1.** Use the WhatsApp Cloud API with Meta's free test number (up to 5 verified people). Don't rely on Telegram: India blocked it for a week in June 2026.
- **W2.** Check Meta's signature on every incoming message. Ignore anyone who is not on the building's list.
- **W3.** Recognise people by Meta's user ID. The phone number can be missing when someone uses a WhatsApp username. So the app never reads or stores a phone number: the committee adds a person and gets a join code, and the person sends `join` and the code once.
- **W4.** Save each WhatsApp message ID once, so a message that arrives twice is not counted twice. The ID contains the sender's phone number in another writing, so save only a hash of it (a one-way code).
- **W5.** WhatsApp allows free-form replies only within 24 hours of the person's last message. So booking alerts also go by email.
- **W6.** Check once an hour. When the book-by time is 3 hours away or closer, send one alert. Send the next one only after a booking or a higher level, so nobody gets the same alert every hour. Also send one when a booked tanker is 12 hours late, because until then the booking keeps the alerts quiet.
- **W7.** The WhatsApp access key lasts 60 days. Send a reminder a week before it ends and again on the last day, and send an email if WhatsApp stops working, at most once a day.

## 12. Honesty, privacy and safety

- **S1.** This is not an official HMWSSB service. Every page says so. Don't use their logo, don't scrape their site, don't book tankers automatically.
- **S2.** Label demo data as demo. Never invent users, reviews or results.
- **S3.** Never show phone numbers publicly or in logs. Don't log message text either.
- **S4.** Delete data on request, by the message "delete my data" or through the committee. This removes the person's name, email address and WhatsApp ID, and a message that still waits for a "yes". The app never stores message text or phone numbers. Water levels stay, because they are about the building.
- **S5.** Secrets go in `.env`, which is never committed. `.env.example` lists their names without the values. The code must never print a secret, and GitHub Actions runs a secret scan.
- **S6.** The AI key is `WATER_TANKER_PLANNER_LLM_KEY`, never `ANTHROPIC_API_KEY`. The code passes it to the AI library by name.
- **S7.** Admin pages need a login. There is one login per building, made with a command. There is no public sign-up. Passwords are stored only as a hash (a one-way code).
- **S8.** Don't name the real building on the site without permission.

## 13. Tools and hosting

- **H1.** Use current stable versions, and check the official docs before using a feature. Don't add any other service or big library without a clear need.

| Part | Tool | Newest stable version on 30 December 2026 |
|---|---|---|
| Forecast, messages, API | Python, FastAPI with uvicorn | 3.14, 0.170, 0.58 |
| Database | PostgreSQL, plain SQL through psycopg | 18.7 (19.0 is brand new, so we wait), 3.3 |
| Website | React, TypeScript, Vite | 19.3, 7.1, 8.4 |
| Tests and web calls | pytest, httpx | 9.2, 0.29 |
| AI helper | `anthropic`, the official library | 2.25 |
| Running it | Docker, GitHub Actions, AWS | |

- **H2.** Keep the code small and plain. No database layer, chart library or design library. The sump is drawn with SVG, the browser's own drawing format.
- **H3.** Before creating anything on AWS, work out the monthly cost and set a budget alert.
- **H4.** Plan: one small AWS Lightsail server in Mumbai that runs the website, API and database with Docker. The list price is $7 (1 GB) or $12 (2 GB) a month, paid from free credits.
- **H5. Free credits only.** AWS's free plan ends after 6 months, or earlier if the credits run out. The account is then suspended, and erased 90 days later. So open the account as late as possible in stage 2, stay on the free plan, and decide one month before the end whether to pay, move or close.
- **H6.** The link may stop one day. So the README keeps screenshots and a short screen recording, and the real readings are copied off AWS every week.
- **H7.** Start with a free web address. It must use HTTPS, because WhatsApp needs that. Choose it at stage 2.
- **H8.** Alerts by email use Amazon SES, which is part of AWS. Checked on 31 December 2026: $0.10 for 1,000 emails. A new account can send 200 emails a day, only to addresses that were verified first. That is enough for the committee.

## 14. Stages

One stage at a time.

| Stage | What it delivers |
|---|---|
| 1 | Forecast engine with tests (sections 4 and 5), and GitHub Actions running the tests and a secret scan |
| 2 | API, database and home page with the "try it" box, on a live link (sections 3, 6, 7, 13) |
| 3 | WhatsApp messages from the watchman, and alerts (sections 3, 11). From here each real reading also saves its forecast (A2) |
| 4 | Admin pages: history, tanker log, cost per flat, accuracy page (sections 8, 9) |
| 5 | Public data page for the apartment's section (section 10) |
| 6 | Telugu and Hindi voice notes. Compare 2 or 3 speech services and their prices first |

## 15. A stage is done when

1. All tests pass.
2. The app was run and checked with phone-size screenshots. Stage 1 has no screen, so there the forecast for the demo building is run and checked.
3. The changes were checked against this file, and every gap that affects correctness was fixed.
4. `README.md` is updated and the work is in small, clear commits.

## 16. Still open

| Question | When |
|---|---|
| Real depth of the 10,000 litre sump, and the usual tap water time | Before its first readings are used |
| Free web address | Stage 2 |
| Is the tanker dataset back on the portal? | Stage 5 |
| Speech service | Optional Sarvam Saaras v4. See README for prices and limits. |

**Ideas for later, not in version 1:** more than one sump, a check that a tanker's water will fit when it arrives, and showing the evening before when the book-by time falls at night.

## 17. Sources, checked on 30 December 2026

- Tanker prices: [Telangana Today, 9 February 2026](https://telanganatoday.com/water-tanker-demand-surges-in-hyderabad-ahead-of-summer)
- Delivery within 24 hours, expected to rise to 48 or more: [Telangana Today, 15 October 2026](https://telanganatoday.com/unseasonal-surge-hmwssb-faces-summer-like-tanker-demand-in-october)
- WhatsApp: [24-hour window and prices](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing), [setup and access key](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started), [user IDs](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids)
- AWS: [free plan](https://aws.amazon.com/free/faqs/), [server prices](https://aws.amazon.com/lightsail/pricing/)
- AI: [Claude prices](https://platform.claude.com/docs/en/about-claude/pricing), [prepaid credits](https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage)
- Tanker data: [Telangana Open Data Portal](https://data.telangana.gov.in), [Neer Vazhvu's Hyderabad tanker page](https://www.neervazhvu.org/hyderabad/tanker)

Not confirmed in Meta's own documents: the limit of 5 people for the test number. Check it in Meta's dashboard at stage 3.
