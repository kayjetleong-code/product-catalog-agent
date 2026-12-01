from __future__ import annotations

import json
import re
from typing import Annotated, Any, Dict, List, Optional

from langchain.tools import InjectedState, InjectedToolCallId, tool
from langchain_core.messages import ToolMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.services.catalog import CatalogClient, ProductNotFound
from app.services.search import HybridSearcher, Hit
from app.state import REPLACE

MAX_RESULT_CHARS = 2000
MAX_QUANTITY = 10_000
CHOICE_RELATIVE_CUTOFF = 0.5
_ID_PATTERN = re.compile(r"^\s*(P-\d{4}|\d{7})\s*$", re.IGNORECASE)

_client = CatalogClient()
_searcher = HybridSearcher(_client)


def _summary(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": p["id"],
        "code": p["code"],
        "name": p["name"],
        "category": p["category"],
        "price": p["price"],
        "currency": p["currency"],
        "uom": p["uom"],
        "stock": p["stock"],
    }


def _fit(payload: dict[str, Any], text_key: tuple[str, ...] | None = None) -> str:
    """Serialise payload within MAX_RESULT_CHARS.

    Structured fields (id, price, stock, uom...) are never dropped: they are
    what the agent acts on. Only free-text description is shortened, and the
    payload says so, so the agent can tell the user it is abridged.
    """
    out = json.dumps(payload, ensure_ascii=False)
    if len(out) <= MAX_RESULT_CHARS or not text_key:
        return out[:MAX_RESULT_CHARS]
    obj = payload
    for k in text_key[:-1]:
        obj = obj[k]
    text = obj[text_key[-1]]
    obj["description_truncated"] = True
    keep = len(text)
    while keep > 0:
        keep -= max(1, len(out) - MAX_RESULT_CHARS)
        obj[text_key[-1]] = text[: max(0, keep)].rstrip() + " ... [truncated]"
        out = json.dumps(payload, ensure_ascii=False)
        if len(out) <= MAX_RESULT_CHARS:
            return out
    return out[:MAX_RESULT_CHARS]


def _reply(tool_call_id: str, payload: dict[str, Any], update: dict[str, Any] | None = None,
           text_key: tuple[str, ...] | None = None) -> Command:
    msg = ToolMessage(_fit(payload, text_key), tool_call_id=tool_call_id)
    return Command(update={**(update or {}), "messages": [msg]})


def _looks_like_id(query: str) -> bool:
    return bool(_ID_PATTERN.match(query or ""))


def _hit_view(h: Hit) -> dict[str, Any]:
    return {**_summary(h.product), "score": h.score}


@tool
async def search_products(
    query: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
    category: Optional[str] = None,
) -> Command:
    """Search the product catalog by name, SKU code or description.

    Returns status "selected" (one confident match, already selected),
    "needs_clarification" (up to 5 choices plus the question to ask the user),
    or "no_results" (with suggestions).

    Args:
        query: what the user is looking for, in their words.
        category: optional exact category name to restrict the search.
    """
    if category and category.lower() not in {c.lower() for c in _client.categories()}:
        return _reply(tool_call_id, {
            "status": "error",
            "error": f"Unknown category '{category}'.",
            "valid_categories": _client.categories(),
        })

    if _looks_like_id(query):
        try:
            p = _client.get_product(query)
        except ProductNotFound:
            return _reply(tool_call_id, {
                "status": "no_results",
                "message": f"There is no product with id '{query.strip()}'. Check the id, or describe the product instead.",
            })
        return _reply(
            tool_call_id,
            {"status": "selected", "product": _summary(p), "confidence": "exact id"},
            update={"selected_product": _summary(p), "seen_product_ids": [p["id"]]},
        )

    hits = await _searcher.search_async(query, category=category, limit=5)
    status = _searcher.decide(hits)

    if status == "no_results":
        return _reply(tool_call_id, {
            "status": "no_results",
            "message": f"Nothing in the catalog matched '{query}'. Try a product type, "
                       "a size or rating, or a SKU code, or browse a category.",
            "categories": _client.categories(),
        })

    ids = [h.product["id"] for h in hits]
    if status == "selected":
        top = hits[0].product
        return _reply(
            tool_call_id,
            {"status": "selected", "product": _summary(top), "confidence": hits[0].score},
            update={"selected_product": _summary(top), "seen_product_ids": ids[:1]},
        )

    choices = [h for h in hits if h.score >= hits[0].score * CHOICE_RELATIVE_CUTOFF]
    ids = [h.product["id"] for h in choices]
    question = (
        f"I'm not sure this is what you meant by '{query}'. Is it this one?"
        if len(choices) == 1
        else f"I found {len(choices)} products that could match '{query}'. Which one do you mean?"
    )
    return _reply(
        tool_call_id,
        {
            "status": "needs_clarification",
            "question": question,
            "choices": [_hit_view(h) for h in choices],
        },
        update={"seen_product_ids": ids},
    )


@tool
def get_product_details(
    product_id: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Full details (price, stock, description) for one product id, and select it.

    Args:
        product_id: the catalog id, e.g. "P-0001", as returned by search_products.
    """
    try:
        p = _client.get_product(product_id)
    except ProductNotFound:
        return _reply(tool_call_id, {
            "status": "error",
            "error": f"No product with id '{product_id}'. Use search_products to find the right id.",
        })
    notes = []
    if p["price"] is None:
        notes.append("Price not available; confirm with sales before quoting.")
    if p["stock"] is None:
        notes.append("Stock level unknown.")
    payload = {"status": "ok", "product": {**_summary(p), "description": p["description"]}, "notes": notes}
    return _reply(
        tool_call_id, payload,
        update={"selected_product": _summary(p), "seen_product_ids": [p["id"]]},
        text_key=("product", "description"),
    )


class ShortlistRequest(BaseModel):
    product_id: str = Field(description="catalog id returned by search_products or get_product_details")
    quantity: int = Field(description="how many units to add, positive whole number")


@tool
def add_to_shortlist(
    items: List[ShortlistRequest],
    tool_call_id: Annotated[str, InjectedToolCallId],
    state: Annotated[dict, InjectedState],
    replace: bool = False,
) -> Command:
    """Add one or more products to the shortlist. Quantities for a product
    already on the shortlist are added together.

    Args:
        items: products and quantities, e.g. [{"product_id": "P-0001", "quantity": 5}].
        replace: true to clear the shortlist first and replace it with these items.
    """
    seen = set(state.get("seen_product_ids") or [])
    added, errors, warnings = [], [], []
    for req in items:
        req = req if isinstance(req, ShortlistRequest) else ShortlistRequest(**req)
        if req.quantity < 1 or req.quantity > MAX_QUANTITY:
            errors.append(f"{req.product_id}: quantity must be between 1 and {MAX_QUANTITY}, got {req.quantity}.")
            continue
        try:
            p = _client.get_product(req.product_id)
        except ProductNotFound:
            errors.append(f"{req.product_id}: no such product. Search for it first.")
            continue
        if p["id"] not in seen:
            errors.append(f"{req.product_id}: not shown to the user yet. Search for it or get its details first.")
            continue
        if p["price"] is None:
            warnings.append(f"{p['name']}: no price on record, excluded from the total.")
        if p["stock"] is not None and req.quantity > p["stock"]:
            warnings.append(f"{p['name']}: only {p['stock']} {p['uom']} in stock.")
        if "discontinued" in p["description"].lower():
            warnings.append(f"{p['name']}: marked as a discontinued line.")
        added.append({
            "id": p["id"], "code": p["code"], "name": p["name"],
            "unit_price": p["price"], "currency": p["currency"], "uom": p["uom"],
            "quantity": req.quantity,
        })

    payload: Dict[str, Any] = {
        "status": "ok" if added and not errors else "partial" if added else "error",
        "added": [{"id": a["id"], "name": a["name"], "quantity": a["quantity"]} for a in added],
    }
    if errors:
        payload["errors"] = errors
    if warnings:
        payload["warnings"] = warnings

    update: Dict[str, Any] = {}
    if replace:
        update["shortlist"] = {REPLACE: added}
    elif added:
        update["shortlist"] = added
    return _reply(tool_call_id, payload, update=update)


@tool
def get_shortlist(state: Annotated[dict, InjectedState]) -> Dict[str, Any]:
    """Show the current shortlist with quantities, line totals and running total."""
    lines = state.get("shortlist") or []
    if not lines:
        return {"status": "empty", "message": "The shortlist is empty."}
    out, total, unpriced = [], 0.0, []
    for item in lines:
        price = item.get("unit_price")
        line_total = round(price * item["quantity"], 2) if price is not None else None
        if line_total is None:
            unpriced.append(item["name"])
        else:
            total += line_total
        out.append({
            "id": item["id"], "name": item["name"], "quantity": item["quantity"], "uom": item["uom"],
            "unit_price": price, "line_total": line_total,
        })
    result: Dict[str, Any] = {
        "status": "ok",
        "items": out,
        "total": round(total, 2),
        "currency": lines[0].get("currency", "MYR"),
    }
    if unpriced:
        result["note"] = "Total excludes items with no price: " + ", ".join(unpriced)
    text = json.dumps(result, ensure_ascii=False)
    if len(text) > MAX_RESULT_CHARS:
        keep = []
        for line in out:
            keep.append(line)
            if len(json.dumps({**result, "items": keep})) > MAX_RESULT_CHARS - 80:
                keep.pop()
                break
        result["items"] = keep
        result["omitted_lines"] = len(out) - len(keep)
    return result


TOOLS = [search_products, get_product_details, add_to_shortlist, get_shortlist]
