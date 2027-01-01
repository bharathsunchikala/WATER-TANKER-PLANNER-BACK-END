"""The demo building. Its numbers are made up, and every page must say so (SPEC.md, section 2).

Run `python -m app.demo` to see its forecast.
"""

from dataclasses import replace
from datetime import datetime, time, timedelta

from app.forecast import INDIA, SAFETY_HOURS, DailyUse, Event, Sump, box_litres, find_run_out, make_forecast
from app.main_line import main_line
from app.texts import say_number

DEMO_SUMP = Sump(full_litres=box_litres(20, 12, 8), full_depth_ft=8)
HOMES = 24
FEET_NOW = 6
LITRES_PER_HOUR = 500  # 24 homes x 500 litres a day = 12,000 a day
TANKER_LITRES = 10_000

# One pair for each day, from today back to 14 days ago:
# (litres used on top of the usual 12,000, litres of tap water at 7 am)
DAYS = [
    (0, 0),
    (-600, 0),
    (600, 18_000),
    (0, 0),
    (-900, 18_000),
    (1_000, 0),
    (0, 15_000),
    (-500, 0),
    (400, 17_000),
    (-200, 0),
    (0, 15_000),
    (900, 0),
    (-400, 18_000),
    (200, 0),
    (0, 0),
]

# (hours since the tanker came, hours it took from booking to arrival)
TANKERS = [(12, 27), (38, 31), (62, 18), (100, 36), (166, 22), (210, 25)]


def scenarios(forecast, language):
    """T7: compute all nine alternatives at the same instant, with the same water."""
    if forecast.booking or not forecast.run_out or forecast.run_out.hours_left <= 0:
        return []
    use = forecast.use
    results = []
    for percent in (80, 100, 120):
        daily = DailyUse(*(amount * percent / 100 for amount in (use.low, use.typical, use.high)))
        for extra in (0, 12, 24):
            delay = forecast.delay_hours + extra
            run = find_run_out(forecast.litres, DEMO_SUMP, daily, delay, None, forecast.now)
            line = main_line(replace(forecast, use=daily, delay_hours=delay, run_out=run), language)
            results.append({
                "use_percent": percent, "extra_hours": extra, "daily_litres": round(daily.typical),
                "hours_left": round(run.hours_left, 1), "delivery": delay, "buffer": SAFETY_HOURS,
                "deadline": line.text, "range": line.details[0], "urgent": run.book_now,
            })
    return results


def demo_events(now):
    """The last 14 days, ending now with 6 feet of water.

    The end is fixed, so we walk back from reading to reading and undo what happened in between:
    add the water that was used, and take off the water that came.
    """
    events = [Event("level", now, feet=FEET_NOW), *tanker_events(now)]
    arrivals = [event.time for event in events if event.kind == "arrived"]
    litres, later = DEMO_SUMP.litres(FEET_NOW), now
    for moment, extra_use, tap_litres in readings_going_back(now):
        used = (later - moment) / timedelta(hours=1) * LITRES_PER_HOUR + extra_use
        tankers = sum(moment < arrival <= later for arrival in arrivals)
        litres += used - tap_litres - tankers * TANKER_LITRES
        events.append(Event("level", moment, feet=DEMO_SUMP.feet(litres)))
        if tap_litres:
            events.append(Event("tap", moment + timedelta(minutes=5)))
        later = moment
    return events


def tanker_events(now):
    events = []
    for hours_ago, delay in TANKERS:
        arrival = now - timedelta(hours=hours_ago)
        events.append(Event("booked", arrival - timedelta(hours=delay)))
        events.append(Event("arrived", arrival, litres=TANKER_LITRES))
    return events


def readings_going_back(now):
    """Each reading before now, newest first: (time, extra use after it, tap water after it)."""
    today = now.astimezone(INDIA).date()
    readings = []
    for days_ago, (extra_use, tap_litres) in enumerate(DAYS):
        day = today - timedelta(days=days_ago)
        readings.append((clock(day, 19), 0, 0))
        if tap_litres:  # one reading before the tap water, and one after it
            readings.append((clock(day, 9), extra_use, 0))
            readings.append((clock(day, 7), 0, tap_litres))
        else:
            readings.append((clock(day, 7), extra_use, 0))
    return [reading for reading in readings if now - timedelta(days=14) <= reading[0] < now]


def clock(day, hour):
    return datetime.combine(day, time(hour), INDIA)


def main():
    """Print the forecast for the demo building, and what each message would change."""
    now = datetime.now(INDIA)
    a_minute = timedelta(minutes=1)
    four_feet = Event("level", now + a_minute, feet=4)
    tanker = Event("arrived", now + 2 * a_minute, litres=TANKER_LITRES)
    finished = Event("finished", now + a_minute)
    messages = {
        "6 feet (the start)": [],
        "4 feet": [four_feet],
        "4 feet, then a tanker": [four_feet, tanker],
        "Water finished": [finished],
    }

    start = make_forecast(demo_events(now), DEMO_SUMP, now)
    print("DEMO BUILDING (made-up numbers, not a real building)")
    print(f"Sump: 20 x 12 x 8 feet, {say_number(DEMO_SUMP.full_litres)} litres, {HOMES} homes")
    print(f"Daily use: {say_number(start.use.typical)} litres", end=" ")
    print(f"(most days {say_number(start.use.low)} to {say_number(start.use.high)})")
    print(f"Tankers take: {start.delay_hours:.0f} hours, from {start.deliveries} deliveries\n")

    print(f"{'Message':24}{'Water now':>14}{'Time left':>12}{'Book within':>13}   The screen says")
    for name, extra in messages.items():
        moment = extra[-1].time if extra else now
        forecast = make_forecast(demo_events(now) + extra, DEMO_SUMP, moment)
        litres, run_out = say_number(forecast.litres), forecast.run_out
        hours_to_book = max(run_out.hours_to_book, 0)
        print(f"{name:24}{litres + ' L':>14}{run_out.hours_left:>10.1f} h{hours_to_book:>11.1f} h", end="   ")
        print(main_line(forecast).text)

    print("\nThe smaller lines at the start:")
    for line in main_line(start).details:
        print(f"- {line}")


if __name__ == "__main__":
    main()
