# AGENTS.md — guide for AI agents working on n-otario

This file orients an AI agent (or a new human) picking up the project. Read it
alongside `TODO.md` (current state + roadmap), `docs/architecture.md` (design), and
`README.md` (how to run).

## What this is

**n-otario** is a personal voice/text AI assistant, built by and for a single user
(the name is a pun on *notas* + the Cordobés *otario*). The user speaks or types
rumblings, ideas, and to-dos; an agentic LLM captures and acts on them using local
tools and (later) MCP servers — Notion, Google Calendar, Google Drive. It also aims
to combine information **across** past conversations.

Two kinds of agent behaviour are planned:
- **Conversational** ("assistant") — chats with the user live. _Built (M1)._
- **Processor** — ingests a finished conversation/meeting transcript, acts via tools,
  and may ask the user to clarify rather than replying directly. _Planned (M5)._

## Guiding principles (please preserve these)

1. **One hard boundary: the wire protocol.** Clients and server only ever exchange the
   JSON envelope defined in `packages/protocol`. Keep it the single source of truth.
   Add new modalities (audio, image) as **new message types**, not by reshaping the
   control channel. The protocol package must stay dependency-light (pydantic only).
2. **The server owns intelligence; clients are thin.** Agent, tools, memory, model
   choice all live server-side. Clients capture input and render output — nothing more.
3. **Everything routes through abstractions so milestones stay additive:**
   - `models/` — model provider. Local Ollama today; an API provider must be droppable
     here **without touching graph code**.
   - `tools/` — a tool registry. The graph consumes a `list[BaseTool]`; adding tools
     (including MCP-backed ones at M3) must not change graph wiring.
   - `graphs/` — LangGraph agents. A router + processor graph join at M5.
   - `memory/` — persistence. Checkpointer now; pgvector store at M2.
4. **Local-first, but swappable.** The user chose all-local models (Ollama) for now;
   keep API providers a config change away, never a rewrite.
5. **Tests run offline.** Use `NOTARIO_CHECKPOINTER=memory` + a fake chat model so the
   suite needs no DB or model server. Keep it that way; new features get offline tests.

## Hard constraints / gotchas

- **Python 3.12** (pinned in Docker and `.python-version`). The host runs 3.14, which is
  too new for parts of the ML stack — do not bump the server to 3.14.
- **8 GB VRAM** (RTX 3070 Ti). Fine for the text agent alone. At **M4 (voice)**, STT + TTS
  + LLM together will be tight — keep Whisper small / TTS light, or split STT/TTS into
  their own services. Re-check the budget there.
- **Pipecat ↔ LangGraph** has no official connector. Bridge with a thin custom
  `LangGraphProcessor(FrameProcessor)` that streams `LLMTextFrame`s wrapped in
  `LLMFullResponseStartFrame` / `LLMFullResponseEndFrame` (omitting the end frame causes
  the classic "only the first sentence is spoken" bug). Pipecat passes only the *last*
  user message to the agent and lets the agent own its memory — that matches our split:
  LangGraph owns conversation state, Pipecat owns audio I/O.

## Layout

```
packages/protocol         shared JSON envelope (pydantic). pure, dependency-light.
apps/server               FastAPI + LangGraph. The brain.
  src/notario_server/
    app.py                FastAPI app, lifespan builds the graph onto app.state.graph
    ws.py                 envelope <-> graph; streams tokens via astream(stream_mode="messages")
    settings.py           pydantic-settings, env prefix NOTARIO_
    db.py                 plain app tables (notes); NOT agent state (LangGraph owns that)
    graphs/assistant.py   the conversational graph (hand-built ReAct loop)
    models/provider.py    build_chat_model() — Ollama now
    tools/__init__.py     get_current_time, create_note + build_tools()
    memory/checkpointer.py  open_checkpointer() — Postgres or in-memory
  tests/                  offline: fake model + in-memory checkpointer
apps/console              console client (notario-console)
apps/desktop              Tauri app — empty, M6
apps/extension            browser extension — empty, M6
infra/                    docker-compose, server.Dockerfile, postgres/init.sql
docs/architecture.md      design + roadmap
```

## Conventions

- **Package manager:** `uv` (workspace at repo root). Add deps to the relevant member's
  `pyproject.toml`; cross-package deps use `[tool.uv.sources] ... { workspace = true }`.
- **Lint/format:** `ruff` (line length 100, rules E/F/I/UP/B). Run `uv run ruff check .`.
- **Tests:** `uv run pytest` (pytest-asyncio in auto mode). Keep them offline.
- **Config:** all server settings are env vars prefixed `NOTARIO_` (see `.env.example`).
  Inside Compose, hosts are `postgres` / `ollama`; locally they're `localhost`.
- **Commit messages** in this repo end with the Co-Authored-By trailer the user uses.

## Where to start

Read `TODO.md` for the current objective (M2 — memory & recall) and the full milestone
list with dates. The detailed plan is at `~/.claude/plans/joyful-forging-kurzweil.md`.
When adding a milestone, follow the existing seam (new module under `graphs/`/`tools/`/
`memory/`, new envelope types if a client needs them) and add offline tests.
