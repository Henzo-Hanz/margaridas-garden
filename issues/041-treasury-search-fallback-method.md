# [Treasury] Search fallback: try name, then method

## What's wrong

The search bar in the Treasury expenses tab currently filters by `name OR notes OR method` (any match includes the item). The desired behavior is a fallback: first search by name, and if no results are found, fall back to searching by method.

## Current behavior

In `treasury.js` `renderExpenses()`:
```js
if (sq) filtered = filtered.filter(e =>
  e.name.toLowerCase().includes(sq) ||
  (e.notes || "").toLowerCase().includes(sq) ||
  e.method.toLowerCase().includes(sq)
);
```

This OR-based search means searching "dinheiro" returns all cash transactions immediately, but the user never knows whether the search matched by name or by method.

## Desired behavior

Two-phase search:
1. First, filter by `name` only
2. If the name-filtered result set is non-empty, show those results
3. If the name-filtered result set is empty, fall back to filtering by `method`

This makes the search feel more intuitive: "I searched for an item name; if nothing matches by name, maybe I meant the payment method."

## Suggested implementation

Modify the search filter in `renderExpenses()`:
```js
let nameFiltered = expanded.filter(e => e.name.toLowerCase().includes(sq));
if (nameFiltered.length > 0) {
  filtered = nameFiltered;
} else {
  filtered = expanded.filter(e => e.method.toLowerCase().includes(sq));
}
```

**Note:** Income items don't have a `method` field, so this fallback applies only to expenses. For incomes, keep the current OR-based search (name + notes).
