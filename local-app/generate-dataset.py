#!/usr/bin/env python3
"""
Generates the fixed dataset used by the local AG Grid harness.

The random number generator is seeded with a constant, so every run of this
script produces a byte-identical file. That determinism is the whole point:
a test that asserts "the first row after sorting by name ascending is X" can
only be trusted if the dataset never shifts underneath it.

Run from the repository root:
    python3 local-app/generate-dataset.py
"""

import json
import pathlib
import random

SEED = 20251208
ROW_COUNT = 1000
OUTPUT = pathlib.Path(__file__).parent / "public" / "data" / "employees.json"

FIRST_NAMES = [
    "Aarav", "Bianca", "Chen", "Diana", "Ethan", "Fatima", "Gustavo", "Hiroshi",
    "Imani", "Jonas", "Kavya", "Lucia", "Mateo", "Nadia", "Oskar", "Priya",
    "Quentin", "Rohan", "Sofia", "Takeshi", "Ulrich", "Valentina", "Wei",
    "Ximena", "Yusuf", "Zara",
]
LAST_NAMES = [
    "Almeida", "Bakker", "Costa", "Dubois", "Eriksen", "Fernandez", "Gupta",
    "Hoffmann", "Ibrahim", "Jensen", "Kowalski", "Laurent", "Mehta", "Nowak",
    "Okafor", "Petrov", "Quintero", "Rossi", "Silva", "Tanaka", "Ueda",
    "Vargas", "Wang", "Xavier", "Yilmaz", "Zhang",
]
COUNTRIES = [
    "Argentina", "Brazil", "Canada", "Denmark", "France", "Germany", "India",
    "Italy", "Japan", "Mexico", "Netherlands", "Norway", "Poland", "Portugal",
    "South Africa", "Spain", "Sweden", "United Kingdom", "United States", "Vietnam",
]
LANGUAGES = [
    "Dutch", "English", "French", "German", "Italian", "Japanese", "Norwegian",
    "Polish", "Portuguese", "Spanish", "Swedish", "Vietnamese",
]
GAMES = [
    "Chess", "Cricket", "Cycling", "Fencing", "Golf", "Judo", "Rowing",
    "Rugby", "Sailing", "Swimming", "Table Tennis", "Tennis",
]


def build_rows() -> list[dict]:
    rng = random.Random(SEED)
    rows = []
    for index in range(1, ROW_COUNT + 1):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        rows.append(
            {
                "id": index,
                "name": f"{first} {last}",
                "language": rng.choice(LANGUAGES),
                "country": rng.choice(COUNTRIES),
                "game": rng.choice(GAMES),
                # Kept as a plain integer so numeric filters and numeric sorting
                # are testable without parsing a currency-formatted string.
                "bankBalance": rng.randrange(1_000, 1_000_000),
                "score": rng.randrange(0, 101),
                "active": rng.random() < 0.6,
            }
        )
    return rows


def main() -> None:
    rows = build_rows()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    balances = [r["bankBalance"] for r in rows]
    print(f"Wrote {len(rows)} rows to {OUTPUT}")
    print(f"  distinct countries : {len({r['country'] for r in rows})}")
    print(f"  distinct languages : {len({r['language'] for r in rows})}")
    print(f"  bankBalance range  : {min(balances)} .. {max(balances)}")
    print(f"  file size          : {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
