"""Picks what the public data page needs out of the Neer Vazhvu copy (SPEC.md, P7).

Run it on a laptop, after downloading the file named in SPEC.md, P7:
    python -m tools.prepare_tanker_data hyderabad-tankers.json KONDAPUR
"""

import json
import sys
from pathlib import Path

from app.settings import FRONTEND

RESULT = FRONTEND / "src" / "tankerData.json"


def prepare(copy, section):
    return {
        "copied_on": copy["_fetched"],
        "months": every_month(copy["monthly"]),
        "sections": [
            {
                "name": found["section"],
                "from": period["from"],
                "to": period["to"],
                "months": found["months_reporting"],
                "booked": found["bookings"],
                "delivered": found["delivered"],
            }
            for period in copy["eras"]
            for found in period["sections"]
            if found["section"].startswith(section)
        ],
    }


def every_month(monthly):
    """P3: a month that is missing in the data stays in the list, without numbers."""
    known = {row["month"]: row for row in monthly}
    months, (year, month) = [], map(int, min(known).split("-"))
    while (name := f"{year}-{month:02}") <= max(known):
        row = known.get(name, {})
        months.append({"month": name, "booked": row.get("bookings"), "delivered": row.get("delivered")})
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


if __name__ == "__main__":
    copy = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    RESULT.write_text(json.dumps(prepare(copy, sys.argv[2]), indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Saved {RESULT}")
