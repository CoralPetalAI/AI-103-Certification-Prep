"""Lesson 1.5: a first look at Nexa Air's data, and the December 2026 storm in numbers.

Run it from the root of your fork, after `python generate_data.py` and `python validate_data.py`:

    python notebooks/lesson_1_5_first_look.py

Your turn (1.5.9): change the dates in STORM_FLIGHTS and STORM_WEEK_CONTACTS, and compare the storm with the week
before it. The labels in main() stay the same, so change those too.
"""
import sys

sys.path.insert(0, "Nexa-Air-Data-Scripts")
from nexa.db import connect  # noqa: E402

# Every time in the data is UTC (columns ending in _utc). connect() sets the session to UTC, so your numbers match
# everyone else's wherever your laptop is. (A DuckDB connection of your own would use your laptop's time zone.)

NETWORK = """
SELECT region, COUNT(*) AS airports, SUM(is_hub::INT) AS hubs, SUM(is_gateway::INT) AS gateways
FROM airports GROUP BY region ORDER BY airports DESC"""

FLEET = """
SELECT aircraft_type, COUNT(*) AS aircraft, MAX(seats) AS seats
FROM fleet GROUP BY aircraft_type ORDER BY aircraft DESC"""

STORM_FLIGHTS = """
SELECT flight_date, COUNT(*) AS departures,
       COUNT(*) FILTER (WHERE status = 'canceled') AS canceled
FROM flights
WHERE flight_date BETWEEN '2026-12-21' AND '2026-12-23'
GROUP BY flight_date ORDER BY flight_date"""

STORM_WEEK_CONTACTS = """
SELECT SUM(offered) FILTER (WHERE hour_utc >= '2026-12-21' AND hour_utc < '2026-12-28') AS storm_week,
       SUM(offered) / (365 / 7.0) AS average_week
FROM contact_volume_hourly
WHERE year(hour_utc) = 2026"""


def main():
    con = connect()
    print("Nexa Air's airports")
    con.sql(NETWORK).show()
    print("Its fleet")
    con.sql(FLEET).show()
    print("Departures on 21 to 23 December 2026")
    con.sql(STORM_FLIGHTS).show()
    storm_week, average_week = con.sql(STORM_WEEK_CONTACTS).fetchone()
    print(f"Contacts offered in the storm week: {storm_week:,.0f}")
    print(f"An average 2026 week:               {average_week:,.0f}")
    print(f"Storm week / average week:          {storm_week / average_week:.1f}x")


if __name__ == "__main__":
    main()
