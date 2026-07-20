# [Treasury] Botão "Especificar mais" no gráfico mensal corrompe o visual no segundo clique

## What to build

O botão "Especificar mais" (toggle detailed) no gráfico mensal do Treasury quebra ao ser clicado duas vezes.

**Comportamento atual:**
1. Primeiro clique em "Especificar mais" → gráfico detalhado renderiza corretamente ✅
2. Segundo clique em "Menos detalhes" → gráfico volta ao modo simples mas **corrompe** — datasets antigos do modo detalhado continuam visíveis, sobrepostos aos dados simples ❌
3. Qualquer clique subsequente agrava a corrupção

**Causa raiz** (`core/static/js/treasury.js:1563-1616`):

A função `updateMonthlyChart()` (modo simples) em `treasury.js:1608` tenta fazer **update in-place** do chart existente:

```javascript
if (monthlyChart) {
    monthlyChart.data.datasets[0].data = expenses;
    monthlyChart.data.datasets[1].data = incomes;
    monthlyChart.data.datasets[2].data = balance;
    monthlyChart.update();
    return;  // <-- retorna sem limpar datasets extras
}
```

Ela assume que o chart tem **exatamente 3 datasets** (Despesas, Receitas, Saldo). Mas quando vinha do modo detalhado, o `monthlyChart` foi criado por `updateMonthlyChartDetailed()` com **N datasets** (um por item de despesa/receita, ex.: "aluguel", "internet", "salário"). Os datasets extras (índices 3+) não são removidos — continuam sendo renderizados junto com os 3 atualizados, causando sobreposição e corrupção visual.

Em contraste, `updateMonthlyChartDetailed()` (`treasury.js:1563`) faz `destroy()` + `new Chart()` — por isso a primeira transição (simples → detalhado) funciona sempre.

## Acceptance criteria

- [ ] Clicar "Especificar mais" → mostra gráfico detalhado (stacked por item) corretamente ✅
- [ ] Clicar "Menos detalhes" → volta ao gráfico simples (3 barras: despesas/receitas/saldo) sem artefatos
- [ ] Alternar várias vezes entre os dois modos não acumula datasets fantasmas
- [ ] Nenhum erro no console do navegador durante as transições

## Suggested fix

Em `updateMonthlyChart()`, quando o `monthlyChart` já existe e veio do modo detalhado (datasets.length > 3), destruir e recriar o chart em vez de fazer update in-place:

```javascript
function updateMonthlyChart(labels, expenses, incomes, balance) {
  if (monthlyChart) {
    // Se veio do modo detalhado, datasets tem mais de 3 entradas — precisa recriar
    if (monthlyChart.data.datasets.length > 3) {
      monthlyChart.destroy();
      monthlyChart = null;
      // cai no bloco abaixo que cria o chart do zero
    } else {
      monthlyChart.data.labels = labels;
      monthlyChart.data.datasets[0].data = expenses;
      monthlyChart.data.datasets[1].data = incomes;
      monthlyChart.data.datasets[2].data = balance;
      monthlyChart.data.datasets[2].backgroundColor = balance.map(v => colorBalance(v));
      monthlyChart.data.datasets[2].borderColor = balance.map(v => colorBalance(v));
      monthlyChart.update();
      return;
    }
  }
  // ... criação do chart do zero (código existente)
}
```

Ou, mais simples: sempre destruir e recriar na transição detalhado → simples (como já é feito no sentido oposto).

## Blocked by

None — can start immediately
