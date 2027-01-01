"""Replay the same synthetic fortnight on every run. No database or external calls."""

from datetime import datetime

from app.accuracy import compare, replay
from app.demo import DEMO_SUMP, demo_events
from app.forecast import INDIA


def evaluate():
    events = demo_events(datetime(2026, 12, 14, 10, tzinfo=INDIA))
    forecasts = replay(events, DEMO_SUMP)
    return [compare(forecasts, events, DEMO_SUMP, hours) for hours in (24, 48)]


def main():
    print("SIMULATED building, 14 days. Mean absolute water-level error in litres.")
    print("Horizon   Matched   Excluded   Planner   Last-day baseline   Planner closer")
    for result in evaluate():
        print(f"{result.hours:>6}h {result.count:>9} {result.left_out:>10} {result.planner_error:>9,.0f}"
              f" {result.baseline_error:>19,.0f} {result.planner_closer:>16}")
    print("Both estimates include known inflows. These figures do not establish real-world accuracy.")


if __name__ == "__main__":
    main()
