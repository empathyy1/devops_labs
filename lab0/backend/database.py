import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)


def connect():
    # Psycopg читает PGPORT, PGDATABASE, PGUSER и PGPASSWORD из окружения.
    if not os.getenv("PGDATABASE") or not os.getenv("PGUSER"):
        raise psycopg.OperationalError("Укажите PGDATABASE и PGUSER для GameLog")

    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        connect_timeout=3,
        row_factory=dict_row,
    )


def init_db():
    with connect() as db:
        # При одновременном запуске серверы создают таблицу по очереди.
        db.execute("SELECT pg_advisory_xact_lock(hashtext('gamelog.init'))")
        db.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                title VARCHAR(150) NOT NULL CHECK (btrim(title) <> ''),
                status TEXT NOT NULL CHECK (
                    status IN ('planned', 'playing', 'completed', 'dropped')
                ),
                rating SMALLINT CHECK (rating BETWEEN 1 AND 10)
            )
        """)
