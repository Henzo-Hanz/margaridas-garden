## What's wrong

O sumário e o gráfico mensal ("Despesas vs Receitas") divergem no mesmo período. Itens com data exatamente igual ao `period_end` (primeiro dia do mês seguinte ao range) são contados pelo sumário mas descartados pelo gráfico.

**Raiz:** `_iter_installments` em `core/views.py` usa `>` (estrito) pra comparar com `period_end`:
```python
if period_end and installment_date > period_end:
    continue
```
Mas `_empty_months` (usado pelo gráfico via `_monthly_totals`) não inclui o mês de `period_end` — o intervalo é `[start, end)` com `end = start + N meses`. Itens na data `end` passam pelo generator (`>` não filtra igualdade) mas são descartados pelo `if month_key in monthly` no `_monthly_totals`. Já o `_sum_installments` (usado pelo sumário) soma todos os itens emitidos sem essa verificação.

Exemplo concreto para período de 12 meses encerrando em Julho/2026:
- `period_start = 2025-08-01`, `period_end = 2026-08-01`
- `_empty_months("12m")` = {"2025-08" ... "2026-07"} (12 meses)
- Uma receita de 700 no dia `2026-08-01` é incluída pelo `_iter_installments` (pois `2026-08-01 > 2026-08-01` é falso) → `_sum_installments` conta 700
- No `_monthly_totals`, `month_key = "2026-08"` que **não existe** em `_empty_months("12m")` → descartada
- **Resultado:** sumário mostra R$ 700 a mais que o gráfico

## What I expected

Sumário e gráfico devem mostrar os mesmos totais para o mesmo período. Itens com data estritamente após `period_end` (ex: 2026-08-02) devem ser excluídos de ambos. Itens com data exatamente em `period_end` (2026-08-01) também devem ser excluídos de ambos.

## Steps to reproduce

1. Criar uma despesa com `repeat_times=12`, valor=500, data=2025-08-01
2. Criar uma receita com `repeat_times=12`, valor=700, data=2025-08-01
3. Navegar para `/treasury/` com período "12 meses"
4. Observar que o sumário de balanço difere do saldo mostrado no mês de Julho/2026 no gráfico mensal
5. A diferença corresponde aos valores dos itens cuja parcela N cai exatamente no primeiro dia do mês seguinte ao período

## Additional context

O fix foi aplicado em `core/views.py:1023, 1039, 1046` trocando `>` por `>=` nas 3 branches do `_iter_installments` (órfãos, filhos materializados, virtuais). Também foi adicionado filtro de `period_start`/`period_end` para filhos materializados que antes não tinham nenhuma verificação de período.
