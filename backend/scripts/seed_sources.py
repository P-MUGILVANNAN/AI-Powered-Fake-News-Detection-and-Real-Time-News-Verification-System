"""Seed approved reputable HTTPS news RSS verification sources.

Usage:
    python -m scripts.seed_sources
"""

from config import Config
from database import ensure_indexes, init_db
from utils.serializers import utc_now

DEFAULT_SOURCES = [
    {
        "name": "BBC News World",
        "sourceType": "RSS News",
        "websiteUrl": "https://www.bbc.com/news",
        "feedUrl": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "description": "BBC World News official RSS feed.",
        "isActive": True,
    },
    {
        "name": "NPR News",
        "sourceType": "RSS News",
        "websiteUrl": "https://www.npr.org",
        "feedUrl": "https://feeds.npr.org/1001/rss.xml",
        "description": "National Public Radio top news RSS feed.",
        "isActive": True,
    },
    {
        "name": "The Guardian World",
        "sourceType": "RSS News",
        "websiteUrl": "https://www.theguardian.com",
        "feedUrl": "https://www.theguardian.com/world/rss",
        "description": "The Guardian international news RSS feed.",
        "isActive": True,
    },
    {
        "name": "Al Jazeera English",
        "sourceType": "RSS News",
        "websiteUrl": "https://www.aljazeera.com",
        "feedUrl": "https://www.aljazeera.com/xml/rss/all.xml",
        "description": "Al Jazeera English global news RSS feed.",
        "isActive": True,
    },
]


def main():
    db = init_db(Config.MONGO_URI, Config.MONGO_DB_NAME)
    ensure_indexes(db)
    now = utc_now()
    inserted = 0
    for src in DEFAULT_SOURCES:
        res = db.verification_sources.update_one(
            {"name": src["name"]},
            {
                "$setOnInsert": {
                    **src,
                    "lastCheckedAt": None,
                    "lastStatus": "untested",
                    "createdAt": now,
                    "updatedAt": now,
                }
            },
            upsert=True,
        )
        if res.upserted_id is not None:
            inserted += 1
    print(f"[VerifiAI] Verification sources ready ({inserted} newly seeded).")


if __name__ == "__main__":
    main()
