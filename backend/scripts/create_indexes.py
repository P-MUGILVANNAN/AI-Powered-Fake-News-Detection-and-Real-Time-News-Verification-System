"""Create MongoDB indexes for verifiai_db.

Usage:
    python -m scripts.create_indexes
"""

from config import Config
from database import ensure_indexes, init_db


def main():
    db = init_db(Config.MONGO_URI, Config.MONGO_DB_NAME)
    ensure_indexes(db)
    print(f"[VerifiAI] Indexes verified for database '{Config.MONGO_DB_NAME}'.")


if __name__ == "__main__":
    main()
