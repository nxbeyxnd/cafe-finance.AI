"""Подключение к SQLite или PostgreSQL."""
import os
import sqlite3
from contextlib import contextmanager


@contextmanager
def database(write=False):
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg
        db = psycopg.connect(url)
    else:
        db = sqlite3.connect(os.getenv("COFFEE_FILE", "coffee.db"))
        if write:
            db.execute("BEGIN IMMEDIATE")

    def query(sql, *args):
        if url:
            sql = sql.replace("?", "%s")
        return db.execute(sql, args)

    try:
        if url and write:
            query("SELECT pg_advisory_xact_lock(202612)")
        yield query
        db.commit()
    finally:
        db.close()
