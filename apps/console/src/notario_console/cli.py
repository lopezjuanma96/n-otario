"""A minimal console client.

Connects to the server's /ws endpoint, opens (or resumes) a session, then loops:
read a line, send it, and print the streamed reply. Type /quit to exit.
"""

from __future__ import annotations

import argparse
import asyncio

import websockets

from notario_protocol import (
    AssistantDelta,
    AssistantDone,
    ErrorMessage,
    SessionReady,
    SessionStart,
    UserMessage,
    parse_server,
    to_json,
)


async def run(url: str, session_id: str | None) -> None:
    async with websockets.connect(url) as ws:
        await ws.send(to_json(SessionStart(session_id=session_id)))

        ready = parse_server(await ws.recv())
        if isinstance(ready, SessionReady):
            print(f"session: {ready.session_id}  (resume with --session {ready.session_id})\n")

        print("Type your message, or /quit to exit.")
        while True:
            try:
                text = await asyncio.to_thread(input, "you> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.strip() in {"/quit", "/exit"}:
                break
            if not text.strip():
                continue

            await ws.send(to_json(UserMessage(text=text)))
            print("n-otario> ", end="", flush=True)
            while True:
                reply = parse_server(await ws.recv())
                if isinstance(reply, AssistantDelta):
                    print(reply.text, end="", flush=True)
                elif isinstance(reply, AssistantDone):
                    print("\n")
                    break
                elif isinstance(reply, ErrorMessage):
                    print(f"\n[error] {reply.message}\n")
                    break


def main() -> None:
    parser = argparse.ArgumentParser(description="n-otario console client")
    parser.add_argument("--url", default="ws://localhost:8000/ws", help="server WebSocket URL")
    parser.add_argument("--session", default=None, help="session id to resume")
    args = parser.parse_args()
    try:
        asyncio.run(run(args.url, args.session))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
