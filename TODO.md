# n-otario — TODO / status

_Last updated: Tuesday, August 4 2026._

## Current state

**M0 (scaffold) and M1 (text assistant + memory) are done and confirmed live.** The repo
is a `uv` workspace with a working text-only assistant: a console client talks to a
FastAPI server over a shared JSON envelope; the server runs a LangGraph agent (local
Ollama model) with two local tools and Postgres-backed conversation memory.

Verified on June 8:
- `uv run ruff check .` clean; `uv run pytest` → 10/10 (offline: fake model + in-memory
  checkpointer, no DB/model server needed).
- `docker build` of the server image succeeds; the container boots and serves `/health`.

Verified live on June 9:
- Full stack (Postgres + Ollama + server, GPU) running a real model. Local models run
  **fast** on the RTX 3070 Ti.
- Resuming the **same** session id recalls history; a **new** session id starts fresh —
  both behave as expected (Postgres checkpointer works end to end).

## Current main objective

**M2 — Memory & recall.** Give the agent long-term, cross-conversation memory: a
pgvector store with local embeddings, a background conversation summarizer, and a
`search_past_conversations` episodic tool. This is the "combine information across
conversations" capability the project is aiming for.

## Goals & subgoals

Dates: `(done: <date>)` for completed, `(target: ~<when>)` for estimates (loose —
solo personal project, adjust freely).

### ✅ M0 — Foundations / scaffolding (done: Jun 8 2026)
- [x] uv workspace, ruff/pyright/pytest/pre-commit, README, .env.example
- [x] docker-compose (postgres+pgvector, ollama), server.Dockerfile (Python 3.12), init.sql
- [x] Server boots, `/health` ok
- Comment: Python pinned to 3.12 in Docker because the host's 3.14 is too new for the ML stack.

### ✅ M1 — Text assistant MVP (done: Jun 8 2026)
- [x] `protocol` package: envelope (session.start/ready, user.message, assistant.delta/done, error)
- [x] Assistant LangGraph graph + AsyncPostgresSaver (thread = session), token streaming
- [x] FastAPI `/ws`: session create/resume, envelope ↔ graph
- [x] Local tools: `get_current_time`, `create_note` (→ Postgres `notes`)
- [x] Console client (`notario-console`)
- [x] Tests: protocol round-trip, tool units, graph persistence/isolation, ws e2e
- [x] Live stack confirmed (Jun 9): real LLM round-trip; same-session recall + new-session
  isolation both work.
- Comment: model id still to be settled — see Loose ends below.

### ⬜ M2 — Memory & recall (target: ~Aug 2026) — CURRENT
- [x] pgvector store + local embeddings via Ollama (`nomic-embed-text`) (done: Aug 4 2026)
- [x] Semantic long-term memory (user facts/prefs) read+write nodes (done: Aug 5 2026)
- [ ] Background conversation summarizer → summaries written to the store — NEXT
- [ ] `search_past_conversations` episodic tool
- [x] Tests for write/recall (foundation round-trip; recall/memorize units; cross-conversation
  recall integration test — all offline) (done: Aug 5 2026)
- Comment: LangGraph's store works alongside the checkpointer; namespace memories per user.
- Foundation (Aug 4): `build_embeddings` provider (`models/provider.py`) + `open_store`
  (`memory/store.py`) mirror the chat-model/checkpointer wiring — pgvector `AsyncPostgresStore`
  for real runs, `InMemoryStore` for the offline path (`NOTARIO_STORE=memory`), vector index
  over each item's `text` field. Opened in the app lifespan, stashed on `app.state.store`.
- Nodes (Aug 5): `graphs/memory_nodes.py` — `recall` (pre-agent) injects the user's relevant
  memories into the system prompt via `state["recalled"]`; `memorize` (post-agent) extracts
  durable facts with the model and writes them to the store. Wired into `build_assistant_graph`
  only when a `store` is passed (`store=None` = the plain M1 loop). `ws.py` now filters the
  token stream to the `agent` node so the memorize extraction call doesn't leak to the client.
  Single-user for now (`settings.user_id="default"`); multi-user namespacing is later.
- **Write-node cost (revisit).** `memorize` runs a second LLM generation every turn, and it's
  in-graph so `assistant.done` waits on it. Fine on the fast RTX 3070 Ti, but on the 8 GB
  budget consider: extract every N turns, use a smaller/faster extractor model, or move it
  off the hot path (ties into the M2.3 "background" summarizer work).

### ⬜ M3 — Tools & MCP (target: ~Jul 2026)
- [ ] `langchain-mcp-adapters`; config-driven MCP registry (yaml/env)
- [ ] Wire Notion, Google Calendar, Google Drive MCP servers (OAuth per MCP)
- [ ] Formalize local tool registry + schemas
- [ ] Tests against a mock MCP server

### ⬜ M4 — Voice (Pipecat) (target: ~Jul–Aug 2026)
- [ ] Local STT (faster-whisper) + light local TTS (Kokoro/Piper)
- [ ] Custom `LangGraphProcessor` (emit `LLMTextFrame` + `LLMFullResponseStart/EndFrame`)
- [ ] Audio message types in the protocol; image/multimodal input plumbed
- [ ] Tests: processor frame contract + pipeline smoke
- Comment: 8 GB VRAM — STT+TTS+LLM together is tight; keep Whisper small / TTS light, or split
  STT/TTS into their own services. **Re-check the VRAM budget here.**

### ⬜ M5 — Multi-agent + meeting processor (target: ~Aug 2026)
- [ ] `processor` graph: ingest full transcript, act via tools, **no direct reply**;
      can raise a clarification request surfaced as a task/notification
- [ ] Graph router by session type
- [ ] `/ingest` batch endpoint (transcripts/audio)
- [ ] Speaker-diarization passthrough (use whatever the source provides)

### ⬜ M6 — GUI clients (target: ~Sep 2026)
- [ ] Tauri desktop (mic, text, image, playback, session browser)
- [ ] Browser extension (capture Meet/Teams tab audio → `/ingest`)
- [ ] TS/`zod` mirror of the protocol

### ⬜ M7 — Hardening (target: TBD)
- [ ] Auth, preferences/config surface
- [ ] OpenTelemetry observability (Pipecat supports it)
- [ ] Packaging

## Loose ends / open decisions (no particular order)

Things to decide or tidy eventually — none block progress. Add to this list freely.

- **Model choice.** Only `qwen2.5:7b-instruct` tried so far — picked because it was first,
  not a preference; runs fast. Compare `llama3.1:8b` (and others) for tool-calling and
  reasoning quality on the 8 GB budget before settling on a default.
- **pre-commit hooks not active.** `.pre-commit-config.yaml` exists but the git hook isn't
  installed, and `pre-commit` isn't in the dev deps. To use it: add `pre-commit` to the dev
  group, then run `uv run pre-commit install` once (writes `.git/hooks/pre-commit`, so
  ruff etc. run on every commit). Or drop the config if we don't want it.
- **Test deprecation warning.** `StarletteDeprecationWarning: Using httpx with
  starlette.testclient is deprecated; install httpx2 instead` — from the test client, not
  our code. Cosmetic; tests pass. Revisit once httpx2/starlette settle. Low priority.
- **pyright not clean (pre-existing).** As of Aug 5, `uv run pyright` reports 4 errors, all in
  **test files untouched by M2**: `test_graph.py` and `test_ws_e2e.py` (`client.app.state` on
  Starlette's `TestClient`). The June "verified" loop only ran ruff + pytest, so pyright was
  never green. All M2 source + tests are pyright-clean, and `ws.py`'s old errors were fixed
  along the way. Clean up the two test files (or relax the rule for tests) before wiring
  pyright into CI at ~M7.
- **CI.** Not set up. The offline suite (ruff + pytest, no GPU/model/DB) is CI-friendly —
  a GitHub Actions workflow could run it (and optionally `docker build`) on push/PR. CI
  validates the *code*; it's independent of the app running locally. Deferred to ~M7.
- I found this new Memory thing: https://github.com/TencentCloud/TencentDB-Agent-Memory. It is apparently designed to work with coding assistants, I might try it out with an isolated Claude Code install to check how it works and if it's worth adding here.

## How to verify / run

```bash
uv sync
uv run ruff check . && uv run pytest      # offline, no services needed

# Full stack (needs Docker; ollama service wants the NVIDIA GPU — remove the
# deploy: block in infra/docker-compose.yml to run models on CPU):
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d postgres ollama
docker compose -f infra/docker-compose.yml exec ollama ollama pull qwen2.5:7b-instruct
docker compose -f infra/docker-compose.yml up --build server
uv run notario-console                     # resume with --session <id>
```

Full plan: `~/.claude/plans/joyful-forging-kurzweil.md`. Architecture: `docs/architecture.md`.
