**User:** I need a cable gland pg16

```
  [tool call] search_products({"query": "cable gland pg16"})
  [tool result] {"status": "needs_clarification", "question": "I found 2 products that could match 'cable gland pg16'. Which one do you mean?", "choices": [{"id": "P-0018", "code": "CBL-GLD-PG16-BR", "name": "Cable Gland PG16", "category": "Cables & Wiring", "price": 1.55, "currency": "MYR", "uom": "PCS", "stock": 350, "score": 1.581}, {"id": "P-0017", "code": "CBL-GLD-PG16", "name": "Cable Gland PG16", "category": "Cables & Wiring", "price": 1.3, "currency": "MYR", "uom": "PCS", "stock": 700, "score": 1.564}]}
```

**Agent:** I found 2 products that could match "cable gland pg16". Which one do you mean?

1. Cable Gland PG16 – CBL-GLD-PG16-BR – 1.55 MYR
2. Cable Gland PG16 – CBL-GLD-PG16 – 1.30 MYR

**User:** The brass one please

```
  [tool call] get_product_details({"product_id": "P-0018"})
  [tool result] {"status": "ok", "product": {"id": "P-0018", "code": "CBL-GLD-PG16-BR", "name": "Cable Gland PG16", "category": "Cables & Wiring", "price": 1.55, "currency": "MYR", "uom": "PCS", "stock": 350, "description": "Brass cable gland, PG16 thread, nickel plated, IP68."}, "notes": []}
```

**Agent:** You selected Cable Gland PG16 (CBL-GLD-PG16-BR). It's a brass, nickel-plated gland with a PG16 thread and IP68 rating.

- **Price:** 1.55 MYR per piece
- **Stock:** 350

**User:** Add 20 of those to my shortlist

```
  [tool call] add_to_shortlist({"items": [{"product_id": "P-0018", "quantity": 20}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0018", "name": "Cable Gland PG16", "quantity": 20}]}
```

**Agent:** I added 20 × Cable Gland PG16 (CBL-GLD-PG16-BR) to your shortlist.

---

Final shortlist state:
```json
[
  {
    "id": "P-0018",
    "code": "CBL-GLD-PG16-BR",
    "name": "Cable Gland PG16",
    "unit_price": 1.55,
    "currency": "MYR",
    "uom": "PCS",
    "quantity": 20
  }
]
```
