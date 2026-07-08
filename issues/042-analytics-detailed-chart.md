# [Treasury] Add installment-level detail to analytics charts

## What's wrong

Both analytics charts (method doughnut and monthly expenses × incomes bars) show aggregated totals only. Users cannot see which specific items make up each slice/bar.

## Current behavior

- **Method chart (doughnut):** Shows one slice per payment method (Débito, Crédito, Dinheiro, etc.) with the total value. No way to see individual items within a method.
- **Monthly chart (bar):** Shows one bar per month with total despesas, receitas, and saldo. No way to see individual items within a month.

## Desired behavior

Add a toggle button "Especificar mais" (or similar) that, when clicked, re-renders the active chart in **detailed mode**:

### Method chart (doughnut) detailed mode
Each method slice subdivides into segments for each individual item within that method:
- "Dinheiro" (R$ 150) → sub-segments: "picolé" (R$ 50), "pipoca" (R$ 30), "sorvete" (R$ 70)
- Each sub-segment uses a variant of the parent method's color (lighter/darker shades)
- Toggling again returns to the aggregated view

### Monthly chart (bar) detailed mode
Each monthly bar becomes a stacked bar where each stack segment is an individual item:
- "Jan/26" despesas bar splits into individual expense items stacked
- "Jan/26" receitas bar splits into individual income items stacked
- Same color-variant approach per item category

## Backend changes needed

Both endpoints need a `?detailed=true` mode:

### `GET /api/treasury/analytics/by-method?detailed=true`
Current response:
```json
{ "Débito": 300, "Dinheiro": 150 }
```
Detailed response:
```json
{
  "Débito": { "total": 300, "items": [{ "name": "aluguel", "value": 200 }, { "name": "internet", "value": 100 }] },
  "Dinheiro": { "total": 150, "items": [{ "name": "picolé", "value": 50 }, { "name": "pipoca", "value": 30 }, { "name": "sorvete", "value": 70 }] }
}
```

### `GET /api/treasury/analytics/monthly?detailed=true`
Current response:
```json
{ "2026-01": { "expenses": 500, "incomes": 800, "balance": 300 } }
```
Detailed response:
```json
{
  "2026-01": {
    "expenses": { "total": 500, "items": [{ "name": "aluguel", "value": 200 }, ...] },
    "incomes": { "total": 800, "items": [{ "name": "salário", "value": 800 }, ...] },
    "balance": 300
  }
}
```

The same `?detailed` parameter should work for the future projection endpoints as well.

## Frontend changes needed

- Add a toggle button (e.g., "Especificar mais") near the chart section headers
- When toggled ON: re-fetch data with `?detailed=true`, rebuild the Chart.js config to show sub-segments
- When toggled OFF: re-fetch without `?detailed`, restore the aggregated view
- Color generation: derive sub-segment colors by adjusting lightness/saturation of the parent color
- Ensure the toggle state is clear and responsive
