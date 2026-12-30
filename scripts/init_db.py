import os

from dhundh import db


def main():
    engine= db.init_db()
    print("database initialized")
    engine.dispose()


if __name__ == "__main__":
    main()
