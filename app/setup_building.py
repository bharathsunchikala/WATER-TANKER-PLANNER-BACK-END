"""Adds a building to the database and prints the residents' private link.

Example: python -m app.setup_building --name "Our house" --label "real building" --litres 10000 --depth 6 --flats 10
"""

import argparse
import os

from app import database


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Add a building and print its private link.")
    parser.add_argument("--name", required=True, help="only the committee sees it")
    parser.add_argument("--label", required=True, help='what the public accuracy page says, like "real building"')
    parser.add_argument("--litres", required=True, type=float, help="how much the full sump holds")
    parser.add_argument("--depth", required=True, type=float, help="the depth of the full sump in feet")
    parser.add_argument("--flats", required=True, type=int)
    given = parser.parse_args(arguments)

    with database.connect(os.environ["DATABASE_URL"]) as db:
        database.create_tables(db)
        building = database.add_building(db, given.name, given.label, given.litres, given.depth, given.flats)
    print("The building is saved. Residents open this page (put your web address in front):")
    print(f"/building/{building.code}")


if __name__ == "__main__":
    main()
