# Product Catalog — starter kit

This repo gives you the data layer for the pre-task. You build the agent on top
of it.

**The task itself is on the brief you were sent.** This README covers only what
is in the box.

```
data/products.json     63 products, 10 categories
catalog/service.py     the catalog backend your agent calls
eval/queries.json      20 query -> expected product pairs, for section 5
```

## The catalog service

```python
from catalog import CatalogService, ProductNotFound

svc = CatalogService()

svc.search("hex bolt")                        # ranked rows
svc.search("cable", category="Cables & Wiring", limit=5, offset=0)
await svc.search_async("cable")               # same, for async callers
svc.get_product("P-0001")                     # one row, raises ProductNotFound
svc.list_categories()                         # every category in the data
svc.all_products()                            # the whole catalog
```

`search()` ranks on name, code and description with simple keyword overlap.
That is all it does. The hybrid scoring, confidence thresholds and
disambiguation the task asks for are yours to build on top — do not expect this
layer to do them for you.

## Product schema

| field | notes |
|---|---|
| `id` | string, stable, the primary key |
| `code` | the SKU as entered by the merchandising team |
| `name` | the display name |
| `category` | free text |
| `description` | free text, length varies a lot |
| `price` | number, or `null` |
| `currency` | ISO code |
| `uom` | unit of measure — `PCS`, `MTR`, `BOX`, `SET`, `ROL`, `PRS` |
| `stock` | number, or `null` |

## Before you build on it

This is a real catalog export and it is supplied as-is. **Treat
`CatalogService` the way you would treat a third-party API you did not write
and cannot patch:** verify that it does what its signature says before you build
a feature on top of it, and say in your write-up what you verified and how.

Do not edit `data/products.json` or `catalog/service.py`. If something in either
one looks wrong to you, that is a finding — put it in the write-up.

## Requirements

Python 3.10+. The data layer itself has no third-party dependencies; add
whatever your agent needs to your own `requirements.txt`.

---

# My solution

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env      # not committed
```

Python 3.10+. The first run downloads the local embedding model
(`BAAI/bge-small-en-v1.5`, about 130 MB) through fastembed. After that, search
runs offline on CPU. Only the agent's chat model needs the API key.
`CATALOG_AGENT_MODEL` overrides the model (default `anthropic:claude-sonnet-5-5`).

## Run

```bash
python -m app.cli                                   # chat in the terminal
python -m app.cli --script demo/1_ambiguous_search.txt --out demo/1_ambiguous_search.md
python -m eval.run_eval                             # hybrid search, top-1 on 20 queries
python -m eval.run_eval --baseline                  # upstream CatalogService keyword ranking
python -m eval.run_eval --set w_semantic=0.75 --set w_keyword=0.25   # try a tuning change
pytest -q                                           # reducer, tools, search (no API key needed)
```

## Layout

```
app/services/catalog.py   defensive wrapper over CatalogService (cleans codes/categories, real category filter)
app/services/search.py    hybrid search: embeddings + keyword/code matching, scoring, auto-select decision
app/state.py              AgentState and the add_shortlist_items reducer
app/tools.py              search_products (async), get_product_details, add_to_shortlist, get_shortlist
app/agent.py              create_agent, system prompt, model-call middleware
app/cli.py                terminal chat and transcript recorder
eval/run_eval.py          top-1 accuracy with failing query names
demo/                     the three demo transcripts (*.md) and their input scripts (*.txt)
WRITEUP.md                the write-up
```

`catalog/` and `data/` are unchanged from the starter kit.

## Pinned versions

`langgraph==1.0.3` allows `langgraph-prebuilt>=1.0.2,<1.1.0`, so pip installs
the newest 1.0.x (1.0.13 at the time of writing). That release imports `ExecutionInfo` from
`langgraph.runtime`, which does not exist in 1.0.3, and `from langchain.agents
import create_agent` fails. `requirements.txt` pins `langgraph-prebuilt==1.0.5`.
