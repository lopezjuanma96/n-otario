import os

# Ensure tests never touch a real Postgres or model server: select the in-memory
# checkpointer and store before the app (and its cached settings) are imported.
os.environ["NOTARIO_CHECKPOINTER"] = "memory"
os.environ["NOTARIO_STORE"] = "memory"
os.environ.setdefault("NOTARIO_DATABASE_URL", "postgresql://test:test@localhost:5432/test")
