# n-otario

A personal voice/text AI assistant. Speak or type your rumblings, ideas, and
to-dos; the assistant uses an agentic LLM (LangGraph) with local tools and MCP
servers (Notion, Google Calendar, Google Drive) to capture and act on them.

> The name is a pun on *notas* + the Cordobés *otario*.

This repo is a monorepo built milestone by milestone. **Current state: M0 + M1** —
a text-only assistant with a console client, a LangGraph agent, and
Postgres-backed conversation memory. Voice, MCP, long-term recall, and GUI clients
come later (see the project plan / milestones).

## Architecture (one boundary that matters)

Clients and server only ever exchange a single JSON **envelope** defined once in
`packages/protocol`. That keeps every component independently testable. The server
owns the agent, tools, and memory; clients just capture input and render output.

```
console / desktop / extension  --JSON envelope over WebSocket-->  server
                                                                   |
                                            LangGraph agent + tools + memory
                                                  |                |
                                         Postgres (+pgvector)   Ollama (local models)
```

See `docs/architecture.md` for the full picture and roadmap.

## Layout

```
packages/protocol   shared wire protocol (pydantic)
apps/server         FastAPI + LangGraph agent  (Python)
apps/console        console client             (Python)
apps/desktop        Tauri app                  (later, M6)
apps/extension      browser extension          (later, M6)
infra/              docker-compose, Dockerfile, postgres init
```

## Quick start (local dev)

Requires [`uv`](https://docs.astral.sh/uv/). Python 3.12 is fetched automatically.

```bash
# Install the workspace (all packages + dev tools)
uv sync

# Lint + run the test suite (no DB or model server needed)
uv run ruff check .
uv run pytest
```

## Running the full stack

Needs Docker + Compose. The `ollama` service requests the NVIDIA GPU. To use it you
need the NVIDIA Container Toolkit — see [GPU setup (Arch)](#gpu-setup-arch) below. If
you don't want the GPU, remove the `deploy:` block under `ollama` in
`infra/docker-compose.yml` to run models on CPU.

```bash
cp .env.example .env                       # adjust if you like

docker compose -f infra/docker-compose.yml up -d postgres ollama
# Pull the local model the agent uses (first time only):
docker compose -f infra/docker-compose.yml exec ollama ollama pull qwen2.5:7b-instruct

docker compose -f infra/docker-compose.yml up --build server
```

Then talk to it from the console client:

```bash
uv run notario-console                      # add --session <id> to resume
```

Try: *"what time is it?"* or *"make a note: call the dentist tomorrow"*. Stop the
client and reconnect with the printed `--session <id>` — the agent remembers the
conversation (proof the Postgres checkpointer works).

## GPU setup (Arch)

To let the `ollama` container use the NVIDIA GPU you need the NVIDIA Container
Toolkit. With the NVIDIA driver already installed (check with `nvidia-smi`), on Arch
it's in the official `extra` repo:

```bash
# 1. Install
sudo pacman -S nvidia-container-toolkit

# 2. Wire it into Docker's runtime (writes /etc/docker/daemon.json)
sudo nvidia-ctk runtime configure --runtime=docker

# 3. Restart the daemon so it picks up the runtime
sudo systemctl restart docker
```

Verify passthrough (should print the same GPU table as the host's `nvidia-smi`):

```bash
docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
```

No reboot needed. If it's installed but the test fails, re-run steps 2–3 — the daemon
config is the easy part to miss. This is purely a Docker + driver concern and is
independent of the Omarchy/Hyprland desktop config.

