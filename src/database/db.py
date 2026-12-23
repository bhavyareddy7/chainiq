import os
from pathlib import Path
from functools import lru_cache

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@lru_cache(maxsize=1)
def get_engine():
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        database=os.getenv("DB_NAME"),
    )

    ssl_args = {}
    if os.getenv("DB_SSL", "").lower() == "true":
        import certifi
        ssl_args = {"ssl": {"ca": certifi.where()}}

    return create_engine(
        url,
        connect_args=ssl_args,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=10,
    )


if __name__ == "__main__":
    engine = get_engine()

    with engine.connect() as conn:
        print("Connected to:", conn.execute(
            text("SELECT DATABASE()")
        ).scalar())

    engine.dispose()