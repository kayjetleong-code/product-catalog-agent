from __future__ import annotations

import logging
import os
import time
from typing import Callable

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langgraph.checkpoint.memory import InMemorySaver

from app.state import AgentState
from app.tools import TOOLS

logger = logging.getLogger("catalog_agent")

DEFAULT_MODEL = "anthropic:claude-sonnet-5-5"

SYSTEM_PROMPT = """You are a product catalog assistant for an industrial and electrical supplies distributor. You help the user find products and build a shortlist.

Tools and when to use them:
- search_products: whenever the user describes a product or gives a SKU code. The query is only the product part of what they said, in their own words: for "I need a cable gland pg16" send "cable gland pg16". Do not add words, and do not swap in what you think they meant (send "hard hat", not "safety helmet").
- get_product_details: when the user picks a product from choices you showed, gives a product id (like P-0001), or asks for price, stock or details of a known product.
- add_to_shortlist: when the user asks to add something. Only use product ids that a tool returned in this conversation. Put several products in one call when the user asks for several at once.
- get_shortlist: when the user asks what is on the shortlist or for a total.

Handling search results:
- status "selected": tell the user which product you selected (name, code, price) and carry on with what they asked.
- status "needs_clarification": the tool owns the question. Show its question and every choice it returned as a numbered list (name, code, price). Ask nothing else and add no follow-up questions of your own. When the user picks one, call get_product_details with that choice's id.
- status "no_results": relay the tool's message and suggestions. Do not guess a product.

Rules:
- Never invent product ids, prices or stock. Only state what a tool returned.
- If a quantity is missing when adding, use 1 and say so. If a tool returns errors or warnings, tell the user plainly.
- If a price is null, say the price is not available rather than giving a number.
- Do only what the user asked. Do not end replies with offers or questions such as "Do you want me to add it?"; the only questions you ask are the ones a tool returned, or asking for a missing or invalid quantity.
- Keep replies short.
"""


class ModelCallMiddleware(AgentMiddleware):
    """Wraps every model call: one tool call per step, trims history, logs latency.

    Parallel tool calls are turned off. With them on, the model asked for
    add_to_shortlist and get_shortlist in the same step; both tools read the
    state from before that step, so the shortlist came back empty. Batch adds
    still happen in one step through add_to_shortlist's list of items.

    Trimming keeps the newest messages within a budget so long sessions do not
    grow the prompt without bound. The cut never starts on a tool result,
    because a tool message without its preceding tool call is rejected by the
    model API. State (the shortlist) is unaffected; only what the model sees.
    """

    def __init__(self, max_messages: int = 30):
        super().__init__()
        self.max_messages = max_messages

    def _prepare(self, request: ModelRequest) -> ModelRequest:
        request = request.override(model_settings={**request.model_settings, "parallel_tool_calls": False})
        msgs = request.messages
        if len(msgs) <= self.max_messages:
            return request
        start = len(msgs) - self.max_messages
        while start < len(msgs) and msgs[start].type != "human":
            start += 1
        return request.override(messages=msgs[start:])

    def _log(self, request: ModelRequest, started: float) -> None:
        logger.info("model call: %d messages, %.2fs", len(request.messages), time.perf_counter() - started)

    def wrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]) -> ModelResponse:
        request = self._prepare(request)
        started = time.perf_counter()
        response = handler(request)
        self._log(request, started)
        return response

    async def awrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        request = self._prepare(request)
        started = time.perf_counter()
        response = await handler(request)
        self._log(request, started)
        return response


def build_agent(model: str | None = None, checkpointer=None):
    return create_agent(
        model=model or os.getenv("CATALOG_AGENT_MODEL", DEFAULT_MODEL),
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[ModelCallMiddleware()],
        state_schema=AgentState,
        checkpointer=checkpointer or InMemorySaver(),
    )
