# n-otario architecture

## Principle

Build as a set of independent components that talk over **very defined paradigms**
— "microservice-style" boundaries without (yet) the operational cost of
microservices. The single most important contract is the client↔server **wire
protocol** (`packages/protocol`): a discriminated-union JSON envelope. Everything
else can change behind it.

## Components

- **protocol** (`packages/protocol`) — the envelope. New modalities (audio, image)
  are added as new message types; the control channel shape is stable.
- **server** (`apps/server`) — FastAPI. Owns:
  - **graphs/** — LangGraph agents. M1: a single conversational `assistant`. M5
    adds a `processor` graph (ingests finished transcripts, acts via tools, does
    not chat back) and a `router` that picks a graph by session type.
  - **tools/** — local tool registry. M3 adds MCP-backed tools (Notion, Google
    Calendar, Google Drive) via `langchain-mcp-adapters`. The graph consumes a
    list of tools, so adding tools never touches graph code.
  - **models/** — provider abstraction. Local Ollama now; API providers drop in
    here later without changing graph code.
  - **memory/** — persistence. M1: Postgres checkpointer (one `thread_id` per
    session). M2: pgvector store for semantic long-term memory + a background
    summarizer + a `search_past_conversations` episodic tool (this is the
    "combine info across conversations" feature).
  - **ws.py / app.py** — translate envelopes ↔ graph runs; stream tokens back.
- **clients** — console (now); Tauri desktop + browser extension (M6). They
  capture text/audio/image and render text/audio. The extension will record
  Meet/Teams tabs and POST to a batch `/ingest` endpoint (M5).

## Voice (M4)

A Pipecat pipeline handles the real-time audio: local STT (faster-whisper) →
a thin custom `LangGraphProcessor` that bridges the `assistant` graph → local TTS.
The processor must emit `LLMTextFrame`s wrapped in `LLMFullResponseStart/EndFrame`
(missing the end frame is the classic "only first sentence spoken" bug). Pipecat
passes only the *last* user message to the agent and lets the agent own its memory
— which is exactly our split: **LangGraph owns conversation state; Pipecat owns
the audio I/O.**

VRAM note: the dev GPU has 8 GB. The text agent gets the whole GPU, but once
STT+TTS run alongside the LLM it is tight — keep Whisper small and TTS light, or
split STT/TTS into their own services.

## Data stores

- **Postgres (+pgvector)** — LangGraph checkpoints (threads), the long-term memory
  store, and app tables (e.g. `notes`).
- **Ollama** — local LLM + embedding models.

## Roadmap

M0 scaffold · **M1 text assistant + memory** · M2 long-term recall · M3 tools+MCP ·
M4 voice (Pipecat) · M5 multi-agent + meeting processor · M6 GUI clients ·
M7 hardening (auth, config, observability, packaging).
