---
name: conventional-commits
description: Use when writing or formatting a git commit message (or PR title) in the n-otario repo. Enforces Conventional Commits v1.0.0 plus this project's scopes, milestone footer, and required Co-Authored-By trailer.
---

# Conventional Commits — n-otario

Write every commit message to the [Conventional Commits v1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) spec, with the project rules below.

## Structure

```
<type>(<scope>)<!>: <description>

<body>

<footer(s)>
```

- **Subject**: imperative mood, no trailing period, ≤ ~72 chars. Lowercase description.
- **Body** (optional): what & why, wrapped ~72 cols. Blank line after the subject.
- **Footers** (optional): `Key: value` lines, e.g. `Refs: M2`, `BREAKING CHANGE: ...`.

## Types

| Type | Use for | SemVer |
|------|---------|--------|
| `feat` | a new capability | MINOR |
| `fix` | a bug fix | PATCH |
| `docs` | docs only (README, docstrings, TODO.md) | — |
| `refactor` | behavior-preserving code change | — |
| `perf` | performance improvement | — |
| `test` | adding/fixing tests only | — |
| `build` | build system, Docker, packaging | — |
| `ci` | CI config | — |
| `chore` | tooling, deps, housekeeping | — |
| `style` | formatting only (no code meaning) | — |
| `revert` | reverts a previous commit | — |

**Breaking change** → MAJOR. Mark with `!` after the type/scope **and/or** a `BREAKING CHANGE:` footer explaining the break. The footer wins if you only use one.

## Scopes (this repo)

n-otario is a `uv` workspace. Prefer a scope naming the area touched; omit it only when a change is genuinely repo-wide.

`server` · `console` · `desktop` · `extension` · `protocol` · `graph` · `agent` · `tools` · `memory` · `models` · `ws` · `db` · `infra` · `deps` · `docs`

(`memory` = long-term store/recall; `graph`/`agent` = the LangGraph assistant; `ws` = the WebSocket layer; `protocol` = the shared envelope package; `infra` = docker-compose / Dockerfile / init.sql.)

## Milestone footer

The roadmap runs M0–M7 (M2 = Memory & recall). When a commit advances a milestone, add an optional footer:

```
Refs: M2
```

## Required trailer (hard rule)

**Every** commit message must end with this as its final line:

```
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```

## Template

```
<type>(<scope>): <description>

<why this change; optional>

Refs: M<n>            # optional
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```

## Examples

```
feat(memory): add semantic recall + write nodes to the assistant graph

Recall injects the user's relevant long-term memories into the system
prompt before the agent runs; a memorize node extracts durable facts
from each turn and writes them to the pgvector store.

Refs: M2
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```

```
fix(ws): only stream tokens from the agent node to the client

Refs: M2
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```

```
test(protocol): cover envelope round-trip for error frames

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```

```
feat(protocol)!: rename user.message field `text` to `content`

BREAKING CHANGE: clients must send `content` instead of `text` on
user.message envelopes; older clients will fail to parse.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
```
