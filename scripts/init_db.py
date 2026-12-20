import os

from dhundh import db


def main():
    engine= db.init_db()
    print(f"database initialized: {engine.url}")


if __name__ == "__main__":
    main()
