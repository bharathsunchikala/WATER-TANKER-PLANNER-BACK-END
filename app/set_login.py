"""Sets the login of one building (SPEC.md, S7). The code is the last part of the residents' private link.

Example: python -m app.set_login 5f3c0e9a1b7d4e2f8a6c0b9d3e1f7a42 our-house
"""

import argparse
import getpass
import os

from app import database
from app.passwords import hash_password

SHORTEST_PASSWORD = 12


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Set the committee's login for one building.")
    parser.add_argument("code", help="the last part of the residents' private link")
    parser.add_argument("login", help="the name that the committee types to log in")
    given = parser.parse_args(arguments)

    password = getpass.getpass(f"New password, at least {SHORTEST_PASSWORD} letters: ")
    if len(password) < SHORTEST_PASSWORD:
        parser.error("this password is too short")
    with database.connect(os.environ["DATABASE_URL"]) as db:
        database.create_tables(db)
        building = database.find_building(db, given.code)
        if not building:
            parser.error("there is no building with this code")
        database.set_login(db, building.id, given.login, hash_password(password))
    print("Saved. The committee can log in at /committee")


if __name__ == "__main__":
    main()
