import asyncio
import json

from app.state import REPLACE, add_shortlist_items
from app.tools import MAX_RESULT_CHARS, add_to_shortlist, get_product_details, get_shortlist, search_products


def _line(pid, qty, price=1.0):
    return {"id": pid, "name": pid, "unit_price": price, "currency": "MYR", "uom": "PCS", "quantity": qty}


def test_reducer_appends_and_merges_by_id():
    s = add_shortlist_items(None, [_line("P-1", 2)])
    s = add_shortlist_items(s, [_line("P-2", 1), _line("P-1", 3)])
    assert [(i["id"], i["quantity"]) for i in s] == [("P-1", 5), ("P-2", 1)]


def test_reducer_merges_duplicates_within_one_update():
    s = add_shortlist_items([], [_line("P-1", 5), _line("P-1", 3)])
    assert [(i["id"], i["quantity"]) for i in s] == [("P-1", 8)]


def test_reducer_replace_signal_resets():
    s = add_shortlist_items([_line("P-1", 2)], {REPLACE: [_line("P-9", 1)]})
    assert [(i["id"], i["quantity"]) for i in s] == [("P-9", 1)]
    assert add_shortlist_items(s, {REPLACE: []}) == []


def test_reducer_does_not_mutate_previous_state():
    before = [_line("P-1", 2)]
    add_shortlist_items(before, [_line("P-1", 3)])
    assert before[0]["quantity"] == 2


def _call(tool, args):
    return tool.invoke({"type": "tool_call", "id": "t1", "name": tool.name, "args": args})


def _payload(cmd):
    return json.loads(cmd.update["messages"][0].content)


def test_add_rejects_invalid_quantity_and_unknown_id():
    cmd = _call(add_to_shortlist, {"items": [
        {"product_id": "P-0001", "quantity": 0},
        {"product_id": "P-9999", "quantity": 2},
    ], "state": {"seen_product_ids": ["P-0001"]}})
    body = _payload(cmd)
    assert body["status"] == "error" and len(body["errors"]) == 2
    assert "shortlist" not in cmd.update


def test_add_batch_flows_through_reducer():
    cmd = _call(add_to_shortlist, {"items": [
        {"product_id": "P-0001", "quantity": 5},
        {"product_id": "P-0004", "quantity": 3},
    ], "state": {"seen_product_ids": ["P-0001", "P-0004"]}})
    merged = add_shortlist_items([_line("P-0001", 2)], cmd.update["shortlist"])
    assert {i["id"]: i["quantity"] for i in merged} == {"P-0001": 7, "P-0004": 3}


def test_get_shortlist_totals_and_null_price():
    state = {"shortlist": [_line("A", 2, 1.5), _line("B", 1, None)]}
    out = get_shortlist.func(state=state)
    assert out["total"] == 3.0 and "B" in out["note"]


def test_long_description_fits_limit():
    body = _call(get_product_details, {"product_id": "P-0061"}).update["messages"][0].content
    assert len(body) <= MAX_RESULT_CHARS
    assert json.loads(body)["product"]["description_truncated"] is True


def test_details_not_found_is_graceful():
    assert _payload(_call(get_product_details, {"product_id": "nope"}))["status"] == "error"


def test_search_exact_code_selects():
    cmd = asyncio.run(search_products.ainvoke(
        {"type": "tool_call", "id": "t1", "name": "search_products", "args": {"query": "CBL-PVC-25"}}))
    assert _payload(cmd)["status"] == "selected"
    assert cmd.update["selected_product"]["id"] == "P-0011"


def test_search_ambiguous_asks():
    cmd = asyncio.run(search_products.ainvoke(
        {"type": "tool_call", "id": "t1", "name": "search_products", "args": {"query": "cable gland pg16"}}))
    body = _payload(cmd)
    assert body["status"] == "needs_clarification" and 2 <= len(body["choices"]) <= 5


def test_search_category_filter_actually_filters():
    cmd = asyncio.run(search_products.ainvoke(
        {"type": "tool_call", "id": "t1", "name": "search_products",
         "args": {"query": "cable", "category": "Fasteners"}}))
    body = _payload(cmd)
    products = body.get("choices") or ([body["product"]] if "product" in body else [])
    assert all(p["category"] == "Fasteners" for p in products)


def test_search_by_unknown_id_says_so():
    cmd = asyncio.run(search_products.ainvoke(
        {"type": "tool_call", "id": "t1", "name": "search_products", "args": {"query": "P-9999"}}))
    assert _payload(cmd)["status"] == "no_results"


def test_clarification_drops_far_weaker_choices():
    cmd = asyncio.run(search_products.ainvoke(
        {"type": "tool_call", "id": "t1", "name": "search_products", "args": {"query": "cable gland pg16"}}))
    ids = {c["id"] for c in _payload(cmd)["choices"]}
    assert ids == {"P-0017", "P-0018"}


def test_filler_words_do_not_change_the_choices():
    def ids(q):
        cmd = asyncio.run(search_products.ainvoke(
            {"type": "tool_call", "id": "t1", "name": "search_products", "args": {"query": q}}))
        return {c["id"] for c in _payload(cmd)["choices"]}
    assert ids("I need a cable gland pg16") == ids("cable gland pg16") == {"P-0017", "P-0018"}


def test_word_forms_match():
    from app.services.search import _tokens
    assert _tokens("vents") == _tokens("vented") == ["vent"]


def test_add_refuses_real_id_that_no_tool_returned():
    cmd = _call(add_to_shortlist, {"items": [{"product_id": "P-0061", "quantity": 1}],
                                   "state": {"seen_product_ids": ["P-0001"]}})
    body = _payload(cmd)
    assert body["status"] == "error" and "not shown" in body["errors"][0]
    assert "shortlist" not in cmd.update
