# Write-up

## a. How the scoring works

Each product gets one score from two signals and three bonuses:

```
score = 0.6 × semantic + 0.4 × keyword
      + 1.0 if the query equals the product's SKU code
      + 0.5 if the query equals the product's name
      + 0.15 if both signals found the product
```

**Semantic** is a local embedding model (bge-small through fastembed). It understands what the user wants even when they use different words: "hard hat" finds "Safety Helmet", "elcb" finds the RCCB. Raw cosine for this model sits in a narrow band (about 0.45 for unrelated text, 0.9 for near-identical), so I rescale 0.5–0.9 to 0–1 to make it comparable with the keyword score.

**Keyword** is the share of query words that appear in the product's name or code (a match in the description counts half). Before matching I drop filler words ("I need", "do you have") and reduce simple word forms (vents / vented → vent), and numbers match by value (6 = 6.0). This signal is precise about sizes and codes, where embeddings are vague. For "hex bolt m12", the M16 bolt scores 0.73 on semantic against 0.80 for the M12 bolt, but 0.75 against 1.0 on keyword.

Either signal alone misses products or picks the wrong spec. Semantic gets more weight because most of the upstream ranking's failures were about wording, not specs.

**Why the SKU bonus is the largest.** A SKU is the product's identity number. Names can be similar or even identical: two products are both called "Cable Gland PG16". "TORQMAX" is the *name* of P-0042, a brand placeholder with no specification, and the *code* of P-0043, the actual torque wrench. With equal bonuses the agent auto-selected the placeholder, which is worse than asking.

**Auto-select vs ask.** The agent picks the product itself only when the top score is at least 0.6 *and* at least 0.15 ahead of the runner-up, or when the query is an exact SKU. If another result is also an exact name or code match, it always asks. Otherwise it returns up to 5 choices, dropping any that score under half of the top one.

**Trade-off and when auto-select goes wrong.** I tuned for zero wrong auto-selects rather than for fewer questions: 9 of 20 eval queries auto-select, all correctly, and the rest ask. It still goes wrong when two products are nearly the same, one scores clearly higher, and the user meant the other: "hex bolt m12 x 50" when they want the heavy-duty version.

**Found while testing by hand.** The same question asked twice gave 2 choices, then 5. The model sometimes sent the whole sentence ("I need a cable gland pg16") as the query, and the filler words diluted the keyword score. The prompt now asks for the product part only, and search drops filler words. This also showed that "hard hat with vents" had been passing by luck: "with" matched the helmet's description. It now passes on "vents".

## b. What I verified about CatalogService

I probed each method with a short script before building on it.

- **`search(category=...)` ignores the category.** It filters the rows and then searches the whole catalog anyway. `search("cable", category="Fasteners")` returns cables. Found by checking the category of every returned row. My wrapper filters by category itself.
- **`search_async` is not really async.** It awaits `sleep(0)` once and then runs the synchronous search on the event loop, blocking it. Found by reading the method. My `search_products` tool runs the search in a worker thread with `asyncio.to_thread`.
- **`page_mode="legacy"` never runs out of pages.** An offset past the end keeps returning the last page, so a "next page" loop never stops. Found by requesting offset 100 on a 3-result query. I do not page.
- **The data is messy.** I found these by scanning `products.json` for duplicates, whitespace, nulls and odd formats:
  - `CBL-PVC-25 ` has a trailing space, and P-0024's code uses en-dashes (`MCB–63A–C`).
  - P-0055's code holds the product's name.
  - `SW-2G-13A` and `sw-2g-13a` are two different products whose codes differ only by case.
  - `Electrical` and `Electricals` are one category under two spellings.
  - Ids `0090012` and `0090013` use a different format from the rest.
  - Two products have a null price and one has null stock.
  - P-0061's description is 3,635 characters.

  My wrapper cleans codes and merges the two category spellings without editing the data. A null price is shown as "not available" and left out of totals.

## c. Eval results

From `python -m eval.run_eval` (the full output is in `eval/results.txt`):

| Version | Top-1 | Failing queries |
|---|---|---|
| Upstream keyword baseline | 10/20 | armoured cable 6mm, TORQMAX, wd40, elcb, hard hat with vents, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt |
| My hybrid, TF-IDF as the semantic side (first version) | 14/20 | elcb, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt |
| **Before tuning:** hybrid with embeddings | **17/20** | rust loosener can, disposable hand protection, dynabolt |
| **After tuning:** semantic weight 0.6 → 0.75, keyword 0.4 → 0.25 | **16/20** | **TORQMAX**, rust loosener can, disposable hand protection, dynabolt |

The tuning change lost TORQMAX: a heavier semantic weight let the placeholder's name outrank the real SKU match. I kept 0.6 / 0.4. A second experiment shows why totals are not enough: lowering the auto-select margin from 0.15 to 0.08 also scores 17/20 with the same failures, but auto-selects 12 queries instead of 9.

The biggest gain came from switching the semantic side from TF-IDF to embeddings (14 → 17), because those failures were synonyms such as elcb and spike arrestor. The three still failing need trade knowledge: "dynabolt" is a brand name for a sleeve anchor, and "rust loosener" means a penetrating oil like WD-40. I did not add a synonym table, because that would be hand-coding the test answers.

## d. What stops the agent adding an invented product_id?

At first, only the system prompt and a check that the id exists. Nothing stopped the model from adding a **real** id it had never shown the user.

I closed that part. Every time `search_products` or `get_product_details` returns a product, its id goes into a `seen_product_ids` list in state. `add_to_shortlist` refuses any id that is not on that list. The model cannot write to state directly, only tools can, so it cannot add ids to the list itself.

Still open: the agent can pick the **wrong** id among ones it has shown, such as choice 2 when the user said "the first one", and an id seen ten turns ago is still allowed. Closing that needs the clarification step to record which choice the user confirmed.

## e. One thing I would improve

How the agent behaves when it is unsure. For "dynabolt" it lists five ordinary hex bolts as if they were reasonable matches. For "hex bolt m12" it lists M10 and M16 bolts next to the two real M12 candidates. When the top score is low, the tool should say plainly that nothing matched closely. Choices that contradict a spec the user stated, such as M12, should be dropped.

## Other decisions

- **2,000-character limit.** Structured fields (id, code, price, stock, unit) are never cut, because the agent acts on them. Search results leave out descriptions. In product details, only the description is shortened, and the result says `description_truncated: true` so the agent can tell the user. Only P-0061 hits this limit.
- **Middleware** wraps every model call. It turns off parallel tool calls, trims old history and logs latency. Parallel calls are off because of a real bug: the model called `add_to_shortlist` and `get_shortlist` in the same step, and both read the state from before it, so the shortlist came back empty. Batch adds still work through the `items` list.
