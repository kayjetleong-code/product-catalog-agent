"""Terminal chat with the catalog agent.

    python -m app.cli                    # interactive
    python -m app.cli --script demo/x.txt --out demo/x.md   # replay user turns, save transcript
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import uuid
import warnings
from pathlib import Path

from dotenv import load_dotenv


def _tool_trace(messages) -> list[str]:
    lines = []
    for m in messages:
        if m.type == "ai":
            for call in getattr(m, "tool_calls", []) or []:
                lines.append(f"  [tool call] {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
        elif m.type == "tool":
            lines.append(f"  [tool result] {m.content}")
    return lines


def _text(message) -> str:
    content = message.content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content


async def chat(turns: list[str] | None, out: Path | None, show_tools: bool) -> None:
    from app.agent import build_agent

    agent = build_agent()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    transcript: list[str] = []

    async def one_turn(user: str) -> None:
        before = len((await agent.aget_state(config)).values.get("messages", []))
        result = await agent.ainvoke({"messages": [{"role": "user", "content": user}]}, config)
        new = result["messages"][before + 1:]
        reply = _text(result["messages"][-1])
        block = [f"**User:** {user}", ""]
        if show_tools:
            block += ["```", *_tool_trace(new), "```", ""]
        block += [f"**Agent:** {reply}", ""]
        transcript.extend(block)
        print("\n".join(block))

    if turns is not None:
        for user in turns:
            await one_turn(user)
    else:
        while True:
            try:
                user = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if user in {"exit", "quit"}:
                break
            if user:
                await one_turn(user)

    if out:
        state = (await agent.aget_state(config)).values
        transcript += ["---", "", "Final shortlist state:", "```json",
                       json.dumps(state.get("shortlist") or [], indent=2, ensure_ascii=False), "```"]
        out.write_text("\n".join(transcript) + "\n", encoding="utf-8")


def main() -> None:
    warnings.filterwarnings("ignore")
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", type=Path, help="file with one user message per line")
    ap.add_argument("--out", type=Path, help="write a markdown transcript here")
    ap.add_argument("--hide-tools", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)
    turns = None
    if args.script:
        turns = [line.strip() for line in args.script.read_text(encoding="utf-8").splitlines() if line.strip()]
    asyncio.run(chat(turns, args.out, not args.hide_tools))


if __name__ == "__main__":
    main()
