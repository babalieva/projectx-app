"""Known trades for a disposable opening-demo database; never a shared database."""
import argparse
import os
from datetime import datetime, timedelta, timezone

import psycopg

ALLOWED_DATABASES = {"projectx_opening_demo", "projectx_opening_test"}
BASE_TIME = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)


def connection_settings(prefix="DB_"):
    settings = {
        "host": os.environ[prefix + "HOST"],
        "port": os.environ[prefix + "PORT"],
        "dbname": os.environ[prefix + "NAME"],
        "user": os.environ[prefix + "USER"],
        "password": os.environ[prefix + "PASSWORD"],
    }
    if settings["dbname"] not in ALLOWED_DATABASES:
        raise RuntimeError("Fixture reset is restricted to projectx_opening_demo or projectx_opening_test.")
    return settings


def rows_for(scenario):
    if scenario == "empty":
        return []
    if scenario == "sample":
        return [(side, price, BASE_TIME + timedelta(minutes=i))
                for i, (side, price) in enumerate([("buy", 100), ("sell", 110), ("buy", 120)])]
    if scenario == "many":
        return [("buy", 10 + i, BASE_TIME + timedelta(minutes=i)) for i in range(12)]
    if scenario == "ties":
        return [("buy", price, BASE_TIME) for price in [100, 101, 102]]
    raise ValueError("Unknown fixture scenario")


def reset(conn, rows):
    # This only runs after connection_settings has checked the explicit database name.
    conn.execute("TRUNCATE TABLE trades RESTART IDENTITY")
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO trades (side, price, created_at) VALUES (%s, %s, %s)", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=["empty", "sample", "many", "ties"])
    args = parser.parse_args()
    settings = connection_settings()
    with psycopg.connect(**settings) as conn:
        reset(conn, rows_for(args.scenario))
    print(f"Loaded {args.scenario} fixture into the isolated opening database.")


if __name__ == "__main__":
    main()
