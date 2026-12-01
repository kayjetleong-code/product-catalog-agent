from __future__ import annotations

from typing import Annotated, Any, Dict, List, Optional

from langchain.agents import AgentState as BaseAgentState

REPLACE = "__replace__"


def add_shortlist_items(
    current: Optional[List[Dict[str, Any]]],
    update: Optional[List[Dict[str, Any]]] | Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Merge shortlist updates by product id.

    - a list of items is appended; an item whose id is already present has its
      quantity added to the existing line instead of creating a duplicate.
    - ``{"__replace__": [...]}`` clears the list and resets it to the given
      items (an empty list clears it).
    """
    if isinstance(update, dict) and REPLACE in update:
        base: List[Dict[str, Any]] = []
        incoming = update[REPLACE] or []
    else:
        base = [dict(item) for item in (current or [])]
        incoming = update or []

    index = {item["id"]: item for item in base}
    for item in incoming:
        qty = int(item.get("quantity", 0))
        if item["id"] in index:
            index[item["id"]]["quantity"] = int(index[item["id"]].get("quantity", 0)) + qty
        else:
            new = dict(item, quantity=qty)
            base.append(new)
            index[new["id"]] = new
    return [item for item in base if item.get("quantity", 0) > 0]


def remember_ids(current: Optional[List[str]], update: Optional[List[str]]) -> List[str]:
    """Union of product ids that a search actually returned this conversation."""
    seen = list(current or [])
    for pid in update or []:
        if pid not in seen:
            seen.append(pid)
    return seen


class AgentState(BaseAgentState):
    selected_product: Optional[Dict[str, Any]]
    shortlist: Annotated[Optional[List[Dict]], add_shortlist_items]
    seen_product_ids: Annotated[Optional[List[str]], remember_ids]
