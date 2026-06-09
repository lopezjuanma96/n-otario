-- Runs once on first container start (mounted into /docker-entrypoint-initdb.d).
-- Enable pgvector now so the long-term memory store (M2) and LangGraph's
-- Postgres checkpointer have everything they need.
CREATE EXTENSION IF NOT EXISTS vector;

-- Starter table for the create_note tool (M1). The agent's conversation history
-- lives in LangGraph's own checkpointer tables, created automatically on setup().
CREATE TABLE IF NOT EXISTS notes (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    content     TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
