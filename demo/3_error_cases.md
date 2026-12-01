**User:** Add 3 of product P-9999 to my shortlist

```
  [tool call] get_product_details({"product_id": "P-9999"})
  [tool result] {"status": "error", "error": "No product with id 'P-9999'. Use search_products to find the right id."}
```

**Agent:** I couldn't find a product with the id P-9999, so I haven't added anything to your shortlist. If you describe the product or give me its SKU code, I can search for it.

**User:** OK then add -2 tape measure 5m

```
```

**Agent:** -2 isn't a valid quantity. How many 5m tape measures do you want to add? Please give a whole number of 1 or more.

**User:** Add 2 safety boots size 7 and show my shortlist

```
  [tool call] search_products({"query": "safety boots size 7"})
  [tool result] {"status": "selected", "product": {"id": "P-0053", "code": "SFT-BOT-S7", "name": "Safety Boots Size 7", "category": "Safety Equipment", "price": null, "currency": "MYR", "uom": "PRS", "stock": 75}, "confidence": 1.582}
  [tool call] add_to_shortlist({"items": [{"product_id": "P-0053", "quantity": 2}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0053", "name": "Safety Boots Size 7", "quantity": 2}], "warnings": ["Safety Boots Size 7: no price on record, excluded from the total."]}
  [tool call] get_shortlist({})
  [tool result] {"status": "ok", "items": [{"id": "P-0053", "name": "Safety Boots Size 7", "quantity": 2, "uom": "PRS", "unit_price": null, "line_total": null}], "total": 0.0, "currency": "MYR", "note": "Total excludes items with no price: Safety Boots Size 7"}
```

**Agent:** I selected Safety Boots Size 7 (SFT-BOT-S7). Its price is not available. I added 2 pairs to your shortlist.

Your shortlist:
- Safety Boots Size 7 (P-0053), quantity 2 PRS, price not available

The total is 0.00 MYR because the boots have no price on record, so they are left out of it.

---

Final shortlist state:
```json
[
  {
    "id": "P-0053",
    "code": "SFT-BOT-S7",
    "name": "Safety Boots Size 7",
    "unit_price": null,
    "currency": "MYR",
    "uom": "PRS",
    "quantity": 2
  }
]
```
