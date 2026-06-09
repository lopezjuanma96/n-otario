"""Small synchronous DB helpers for plain application data (not agent state).

LangGraph manages its own checkpoint tables; this module only handles auxiliary
tables like ``notes``. Kept deliberately tiny for M1.
"""

from __future__ import annotations

import psycopg


def insert_note(database_url: str, content: str) -> int:
    """Insert a note and return its new id."""
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO notes (content) VALUES (%s) RETURNING id",
            (content,),
        )
        row = cur.fetchone()
        conn.commit()
    assert row is not None
    return int(row[0])
