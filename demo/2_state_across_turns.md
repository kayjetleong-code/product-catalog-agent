**User:** Add 10 hex bolt M12 x 50mm to my shortlist

```
  [tool call] search_products({"query": "hex bolt M12 x 50mm"})
  [tool result] {"status": "selected", "product": {"id": "P-0001", "code": "FST-HB-M12X50", "name": "Hex Bolt M12 x 50mm", "category": "Fasteners", "price": 1.85, "currency": "MYR", "uom": "PCS", "stock": 420}, "confidence": 1.568}
  [tool call] add_to_shortlist({"items": [{"product_id": "P-0001", "quantity": 10}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "quantity": 10}]}
```

**Agent:** I selected Hex Bolt M12 x 50mm (FST-HB-M12X50), priced at 1.85 MYR per piece. I added 10 to your shortlist.

**User:** Also add 10 hex nut M12

```
  [tool call] search_products({"query": "hex nut M12"})
  [tool result] {"status": "selected", "product": {"id": "P-0004", "code": "FST-HN-M12", "name": "Hex Nut M12", "category": "Fasteners", "price": 0.35, "currency": "MYR", "uom": "PCS", "stock": 2400}, "confidence": 1.558}
  [tool call] add_to_shortlist({"items": [{"product_id": "P-0004", "quantity": 10}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0004", "name": "Hex Nut M12", "quantity": 10}]}
```

**Agent:** I selected Hex Nut M12 (FST-HN-M12), priced at 0.35 MYR per piece. I added 10 to your shortlist.

**User:** Actually add 5 more of the hex bolts, and 3 of the 2.5mm pvc cable CBL-PVC-25

```
  [tool call] search_products({"query": "CBL-PVC-25"})
  [tool result] {"status": "selected", "product": {"id": "P-0011", "code": "CBL-PVC-25", "name": "PVC Cable 2.5mm", "category": "Cables & Wiring", "price": 1.75, "currency": "MYR", "uom": "MTR", "stock": 2600}, "confidence": 1.718}
  [tool call] add_to_shortlist({"items": [{"product_id": "P-0001", "quantity": 5}, {"product_id": "P-0011", "quantity": 3}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "quantity": 5}, {"id": "P-0011", "name": "PVC Cable 2.5mm", "quantity": 3}]}
```

**Agent:** I added 5 more Hex Bolt M12 x 50mm (FST-HB-M12X50), which makes 15 in total.

I also selected PVC Cable 2.5mm (CBL-PVC-25), priced at 1.75 MYR per metre, and added 3 to your shortlist.

**User:** Show me my shortlist

```
  [tool call] get_shortlist({})
  [tool result] {"status": "ok", "items": [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "quantity": 15, "uom": "PCS", "unit_price": 1.85, "line_total": 27.75}, {"id": "P-0004", "name": "Hex Nut M12", "quantity": 10, "uom": "PCS", "unit_price": 0.35, "line_total": 3.5}, {"id": "P-0011", "name": "PVC Cable 2.5mm", "quantity": 3, "uom": "MTR", "unit_price": 1.75, "line_total": 5.25}], "total": 36.5, "currency": "MYR"}
```

**Agent:** Your shortlist:

| Product | Code | Qty | Unit price | Line total |
|---|---|---|---|---|
| Hex Bolt M12 x 50mm | FST-HB-M12X50 | 15 PCS | 1.85 MYR | 27.75 MYR |
| Hex Nut M12 | FST-HN-M12 | 10 PCS | 0.35 MYR | 3.50 MYR |
| PVC Cable 2.5mm | CBL-PVC-25 | 3 MTR | 1.75 MYR | 5.25 MYR |

**Total: 36.50 MYR**

---

Final shortlist state:
```json
[
  {
    "id": "P-0001",
    "code": "FST-HB-M12X50",
    "name": "Hex Bolt M12 x 50mm",
    "unit_price": 1.85,
    "currency": "MYR",
    "uom": "PCS",
    "quantity": 15
  },
  {
    "id": "P-0004",
    "code": "FST-HN-M12",
    "name": "Hex Nut M12",
    "unit_price": 0.35,
    "currency": "MYR",
    "uom": "PCS",
    "quantity": 10
  },
  {
    "id": "P-0011",
    "code": "CBL-PVC-25",
    "name": "PVC Cable 2.5mm",
    "unit_price": 1.75,
    "currency": "MYR",
    "uom": "MTR",
    "quantity": 3
  }
]
```
