# n-otario — TODO / status

_Last updated: Wednesday, August 5 2026._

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
- [x] Conversation summarizer → summaries written to the store (done: Aug 5 2026; in-graph
  every N turns, on the utility model — see notes)
- [x] `search_past_conversations` episodic tool (done: Aug 5 2026; reads the `summaries` namespace)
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
- Utility model (Aug 5): `build_utility_model` + `NOTARIO_UTILITY_MODEL` — a small/fast model
  for the background text jobs (`memorize` extraction, summarization), no tool-calling needed.
  **Now defaults to `gemma3:1b`** — validated live against qwen on memorize + summaries (Aug 5),
  quality holds and it's much faster, which also shrinks the hot-path cost. Set the env var to
  the chat model to fall back.
- Summarizer (Aug 5): `make_summarize_node` (`graphs/memory_nodes.py`) — every
  `NOTARIO_SUMMARY_INTERVAL` user turns it summarizes the conversation and **upserts one summary
  per conversation** (keyed by `thread_id`) into a separate `("summaries", user_id)` namespace,
  which the M2.4 episodic tool will read. In-graph after `memorize` (off-interval turns are a
  no-op). Runs on the utility model. Validated offline; **live check on qwen still pending**.
- **Hot-path cost (revisit).** `memorize` runs every turn and `summarize` every N turns, both
  in-graph, so `assistant.done` waits on them. Fine on the fast RTX 3070 Ti; on the 8 GB budget
  the planned follow-up is to move *both* off the hot path (detached background task) — the node
  bodies stay as-is, only the trigger wiring changes. (Keep summarization every-N-turns even
  when backgrounded — it's for session restart / episodic search, not needed in real time.)
- Episodic tool (Aug 5): `search_past_conversations` (`tools/__init__.py`) — an agent-callable
  tool that semantic-searches the `("summaries", user_id)` namespace and returns the top-3
  relevant past-conversation summaries (empty → a clear "none found"). Added only when a store is
  available; the namespace constants moved to `memory/namespaces.py` as the writer/reader
  contract. Offline tests cover ranking + the empty case. **Live check (the agent actually
  choosing to invoke it) still pending.**
- **M2 is code-complete** — all four numbered subgoals + tests done (24 offline tests green).
  Remaining to call it fully live-verified: confirm the agent invokes `search_past_conversations`
  in a real session. Then M3 (Tools & MCP) is next.
- **M2 improvements — summarizer v2 (future, not blocking M2):**
  - *Incremental summaries.* Feed `summarize` the previous summary (via `store.aget`) alongside
    the conversation and have the utility model reply with a directive — `add: <text>` (append
    to the summary), `rewrite: <text>` (replace it), or `nothing:` (no change). Most turns then
    emit little or no text, cutting the latency summarization adds even in the background. Needs
    robust directive parsing (fall back to treating the whole reply as a rewrite).
  - *Context-overflow handling.* Long conversations may exceed the utility model's context. On
    overflow, retry dropping messages oldest→newest, and include an explicit "conversation is
    truncated / earlier turns omitted" marker in the prompt so the model does NOT delete existing
    summary content just because those messages fell out of context. Pairs with the incremental
    change above (the prior summary already carries the older content forward).

### ⬜ M2.5 — Dev inspection endpoint (do before M3)

A debugging aid promoted out of M2 live-testing: we need to *see* what the graph did per
turn without hand-querying Postgres/logs.

- [ ] Dev/debug HTTP endpoint that, for a given session, returns the full message history
  including **tool calls + tool results**, plus the memory context at each turn — what `recall`
  injected and what lives in the `memories` / `summaries` namespaces. So both of us can see
  *when* a tool fired and *whether the info was present* at each response. Guard behind a dev
  flag (e.g. `NOTARIO_DEV_ENDPOINTS`).
- [ ] **After it exists, re-check M2 behaviour with it.** During live testing `search_past_conversations`
  looked off: asked "te acordás de mi viaje?" the agent first said it had no record, leaked a
  malformed `CallCheck()` as *plain text*, and only surfaced the correct Bariloche details a couple
  of turns later. Unclear whether the tool misfired or the model just didn't act on its result.
  Ties into the **model-choice** loose end — qwen was picked only because it was first; its
  tool-calling may be weak. Once we can observe tool calls, compare `llama3.1:8b` / others.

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
- ~~**pre-commit hooks not active.**~~ Done (Aug 5): `pre-commit` is in the dev group and the
  hook is installed (`uv run pre-commit install`). Runs ruff + ruff-format + whitespace/eof/yaml/
  large-file checks on every commit. Fresh clones still need to run `uv run pre-commit install` once.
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
- I found this new Memory solution: https://github.com/TencentCloud/TencentDB-Agent-Memory. It is apparently designed to work with coding assistants, I might try it out with an isolated Claude Code install to check how it works and if it's worth adding here, or at least extracting some contents like how tasks are also memory related objects and memories are attached to tasks and sometimes subagents (we don't have subagents in this though)

## How to verify / run

```bash
uv sync
uv run ruff check . && uv run pytest      # offline, no services needed

# Full stack (needs Docker; ollama service wants the NVIDIA GPU — remove the
# deploy: block in infra/docker-compose.yml to run models on CPU):
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d postgres ollama
# Models: chat (qwen), embeddings (nomic), utility/background (gemma3:1b).
docker compose -f infra/docker-compose.yml exec ollama ollama pull qwen2.5:7b-instruct
docker compose -f infra/docker-compose.yml exec ollama ollama pull nomic-embed-text
docker compose -f infra/docker-compose.yml exec ollama ollama pull gemma3:1b
docker compose -f infra/docker-compose.yml up --build server
uv run notario-console                     # resume with --session <id>
```

Full plan: `~/.claude/plans/joyful-forging-kurzweil.md`. Architecture: `docs/architecture.md`.
