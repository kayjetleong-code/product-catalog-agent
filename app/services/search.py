from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.services.catalog import CatalogClient, compact, normalize


@dataclass(frozen=True)
class ScoringConfig:
    semantic_backend: str = "embedding"
    sem_low: float = 0.5
    sem_high: float = 0.9
    w_semantic: float = 0.6
    w_keyword: float = 0.4
    exact_code_bonus: float = 1.0
    exact_name_bonus: float = 0.5
    both_bonus: float = 0.15
    semantic_floor: float = 0.12
    min_score: float = 0.15
    auto_select_score: float = 0.6
    auto_select_margin: float = 0.15


@dataclass
class Hit:
    product: dict[str, Any]
    score: float
    semantic: float
    keyword: float
    exact: str | None
    reasons: list[str] = field(default_factory=list)


_SPLIT = re.compile(r"[a-z]+|\d+(?:\.\d+)?")


FILLER = frozenset("""
a an the i i'm im we you your my me our us please pls can could would will do does did
have has got need needs want wants looking look for find show give get some any is are
there of with to in on and or it this that these those what which do you have hi hello thanks
""".split())


def strip_filler(text: str) -> str:
    """Drop conversational words before keyword matching, so filler like
    "do you have" does not dilute the share of matched words. Not applied to
    the semantic side: the embedding model reads whole sentences better.
    Keeps the original if nothing is left."""
    words = [w.strip("?!.,;:'\"") for w in text.split()]
    kept = [w for w in words if w and w not in FILLER]
    return " ".join(kept) if kept else text


def _stem(token: str) -> str:
    """Crude suffix stripping so vents / vented / venting all become "vent"."""
    if not token.isalpha() or len(token) <= 4:
        return token
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def _tokens(text: str) -> list[str]:
    return [_stem(t) for t in _SPLIT.findall(normalize(text))]


def _token_match(t: str, candidates: set[str]) -> bool:
    if t in candidates:
        return True
    if t[0].isdigit():
        value = float(t)
        return any(c[0].isdigit() and float(c) == value for c in candidates)
    return len(t) >= 2 and any(c.startswith(t) for c in candidates)


class TfidfBackend:
    """Character n-gram TF-IDF. Catches spelling variants, not meaning."""

    def __init__(self, rows: list[dict[str, Any]]):
        docs = [normalize(f'{r["name"]} {r["name"]} {r["code"]} {r["category"]} {r["description"]}') for r in rows]
        self._vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self._matrix = self._vec.fit_transform(docs)

    def scores(self, query: str) -> np.ndarray:
        return cosine_similarity(self._vec.transform([query]), self._matrix)[0]


class EmbeddingBackend:
    """Local sentence embeddings (bge-small via fastembed, ONNX, CPU).

    Raw cosine for this model sits in a narrow band (~0.45 unrelated, ~0.9
    near-identical), so it is rescaled linearly from [low, high] to [0, 1]
    to be comparable with the 0..1 keyword score.
    """

    MODEL = "BAAI/bge-small-en-v1.5"

    def __init__(self, rows: list[dict[str, Any]], low: float, high: float):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(self.MODEL)
        docs = [f'{r["name"]}. {r["category"]}. {r["description"][:500]}' for r in rows]
        self._matrix = np.array(list(self._model.embed(docs)))
        self._low, self._high = low, high

    def scores(self, query: str) -> np.ndarray:
        q = np.array(list(self._model.query_embed(query)))[0]
        raw = self._matrix @ q
        return np.clip((raw - self._low) / (self._high - self._low), 0.0, 1.0)


class HybridSearcher:
    def __init__(self, client: CatalogClient, config: ScoringConfig | None = None):
        self.client = client
        self.config = config or ScoringConfig()
        self._rows = client.all_products()
        if self.config.semantic_backend == "embedding":
            self._semantic = EmbeddingBackend(self._rows, self.config.sem_low, self.config.sem_high)
        else:
            self._semantic = TfidfBackend(self._rows)
        self._key_tokens = [set(_tokens(f'{r["name"]} {r["code"]}')) for r in self._rows]
        self._desc_tokens = [set(_tokens(f'{r["category"]} {r["description"]}')) for r in self._rows]
        self._codes = [compact(r["code"]) for r in self._rows]
        self._names = [compact(r["name"]) for r in self._rows]
        self._haystack = [compact(f'{r["name"]} {r["code"]}') for r in self._rows]

    def _keyword_score(self, i: int, q_tokens: list[str], q_compact: str) -> float:
        if not q_tokens:
            return 0.0
        key, desc = self._key_tokens[i], self._desc_tokens[i]
        total = 0.0
        for t in q_tokens:
            if _token_match(t, key):
                total += 1.0
            elif _token_match(t, desc):
                total += 0.5
        score = total / len(q_tokens)
        if len(q_compact) >= 3 and q_compact in self._haystack[i]:
            score = max(score, 0.9)
        return min(score, 1.0)

    def search(self, query: str, *, category: str | None = None, limit: int = 5) -> list[Hit]:
        cfg = self.config
        q_norm = normalize(query)
        if not q_norm:
            return []
        q_core = strip_filler(q_norm)
        q_tokens = _tokens(q_core)
        q_compact = compact(q_core)
        sem = self._semantic.scores(q_norm)
        hits: list[Hit] = []
        for i, row in enumerate(self._rows):
            if category and row["category"].lower() != category.lower():
                continue
            s = float(sem[i])
            kw = self._keyword_score(i, q_tokens, q_compact)
            exact = "code" if q_compact == self._codes[i] else "name" if q_compact == self._names[i] else None
            score = cfg.w_semantic * s + cfg.w_keyword * kw
            reasons = [f"semantic={s:.2f}", f"keyword={kw:.2f}"]
            if exact == "code":
                score += cfg.exact_code_bonus
                reasons.append("exact code")
            elif exact == "name":
                score += cfg.exact_name_bonus
                reasons.append("exact name")
            if kw > 0 and s >= cfg.semantic_floor:
                score += cfg.both_bonus
                reasons.append("both strategies agree")
            if score >= cfg.min_score:
                hits.append(Hit(row, round(score, 3), round(s, 3), round(kw, 3), exact, reasons))
        hits.sort(key=lambda h: (-h.score, h.product["id"]))
        return hits[:limit]

    async def search_async(self, query: str, *, category: str | None = None, limit: int = 5) -> list[Hit]:
        return await asyncio.to_thread(self.search, query, category=category, limit=limit)

    def decide(self, hits: list[Hit]) -> str:
        if not hits:
            return "no_results"
        top = hits[0]
        runner_up = hits[1].score if len(hits) > 1 else 0.0
        if any(h.exact for h in hits[1:]):
            return "needs_clarification"
        if top.exact == "code":
            return "selected"
        if top.score >= self.config.auto_select_score and top.score - runner_up >= self.config.auto_select_margin:
            return "selected"
        return "needs_clarification"
