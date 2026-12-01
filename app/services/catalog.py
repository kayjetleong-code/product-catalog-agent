from __future__ import annotations

import re
import unicodedata
from typing import Any

from catalog import CatalogService, ProductNotFound

__all__ = ["CatalogClient", "ProductNotFound", "normalize", "compact"]

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")

CATEGORY_ALIASES = {"electricals": "Electrical"}


def normalize(text: str | None) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text).translate(_DASHES)
    return re.sub(r"\s+", " ", text).strip().lower()


def compact(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", normalize(text))


def canonical_category(category: str | None) -> str:
    raw = (category or "").strip()
    return CATEGORY_ALIASES.get(raw.lower(), raw)


class CatalogClient:
    """Defensive wrapper around the third-party CatalogService.

    The upstream service is used for id lookups and the full product list.
    Its search() ignores the category argument, so filtering happens here.
    Rows are cleaned on the way out; the upstream data is never modified.
    """

    def __init__(self, service: CatalogService | None = None):
        self._svc = service or CatalogService()
        self._rows = [self._clean(r) for r in self._svc.all_products()]
        self._by_id = {r["id"]: r for r in self._rows}

    @staticmethod
    def _clean(row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        out["code"] = unicodedata.normalize("NFKC", (row.get("code") or "")).translate(_DASHES).strip()
        out["category"] = canonical_category(row.get("category"))
        return out

    def all_products(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def categories(self) -> list[str]:
        return sorted({r["category"] for r in self._rows})

    def get_product(self, product_id: str) -> dict[str, Any]:
        pid = (product_id or "").strip()
        if pid in self._by_id:
            return self._by_id[pid]
        upper = pid.upper()
        for rid, row in self._by_id.items():
            if rid.upper() == upper:
                return row
        raise ProductNotFound(pid)

    async def keyword_search_async(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        rows = await self._svc.search_async(query, limit=limit)
        return [self._by_id[r["id"]] for r in rows if r["id"] in self._by_id]

    def keyword_search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._svc.search(query, limit=limit)
        return [self._by_id[r["id"]] for r in rows if r["id"] in self._by_id]
