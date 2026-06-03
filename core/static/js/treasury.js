    function closeProfileMenu() {
      const menu = document.querySelector(".profile-menu");
      const trigger = document.querySelector(".profile-photo");
      if (!menu) return;

      menu.classList.add("hidden");
      if (trigger) {
        trigger.setAttribute("aria-expanded", "false");
      }
    }

    function mostrar_menu(event) {
      if (event) {
        event.stopPropagation();
      }

      const menu = document.querySelector(".profile-menu");
      const trigger = document.querySelector(".profile-photo");
      if (!menu) return;

      const isOpen = menu.classList.toggle("hidden") === false;
      if (trigger) {
        trigger.setAttribute("aria-expanded", String(isOpen));
      }
    }

    function initProfileMenu() {
      document.addEventListener("click", (event) => {
        if (!(event.target instanceof Element) || !event.target.closest(".profile-actions")) {
          closeProfileMenu();
        }
      });

      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
          closeProfileMenu();
        }
      });

      document.querySelectorAll(".profile-menu-item[role='menuitem']").forEach((item) => {
        item.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            event.currentTarget.click();
          }
        });
      });
    }
    
    
    // Gerenciar state dos modais de gráficos
    let chartModalState = {
      methodChart: { clonedCanvas: null },
      monthlyChart: { clonedCanvas: null },
      patrimonyChart: { clonedCanvas: null }
    };
    //função que abre o modal e clona o gráfico
    function openChartModal(chartId) {
      const chartElement = document.getElementById(chartId);
      if (!chartElement) return;

      // Obter informações do modal correspondente para não pegar o id do original e fazer ele "sumir"
      let modalId = '';
      if (chartId === 'methodChart') modalId = 'methodChartModal';
      else if (chartId === 'monthlyChart') modalId = 'monthlyChartModal';
      else if (chartId === 'patrimonyChart') modalId = 'patrimonyChartModal';

      const modal = document.getElementById(modalId);
      if (!modal) return;

      // O canvas original permanece SEMPRE em seu lugar, nunca é movido
      
      // Remover clone anterior se existir
      if (chartModalState[chartId].clonedCanvas) {
        chartModalState[chartId].clonedCanvas.remove();
      }

      // Criar novo canvas para clonar no modal
      const clonedCanvas = document.createElement('canvas');
      const cloneId = `${chartId}-modal-clone`;
      clonedCanvas.id = cloneId;
      clonedCanvas.className = 'chart-modal-clone';
      
      // Copiar dimensões exatas do original
      clonedCanvas.width = chartElement.width;
      clonedCanvas.height = chartElement.height;
      
      // Copiar a renderização visual do canvas original para o clonado
      const ctx = clonedCanvas.getContext('2d');
      ctx.drawImage(chartElement, 0, 0);
      
      // Aplicar dimensões responsivas para o modal
      const maxWidth = window.innerWidth - 40; // Subtrair padding
      const maxHeight = window.innerHeight - 80; // Subtrair espaço topo/bottom
      const aspectRatio = chartElement.width / chartElement.height;
      
      let finalWidth = Math.min(maxWidth, 1000);
      let finalHeight = finalWidth / aspectRatio;
      
      if (finalHeight > maxHeight) {
        finalHeight = maxHeight;
        finalWidth = finalHeight * aspectRatio;
      }
      
      clonedCanvas.style.maxWidth = 'calc(100vw - 40px)';
      clonedCanvas.style.maxHeight = '70vh';
      clonedCanvas.style.width = finalWidth + 'px';
      clonedCanvas.style.height = finalHeight + 'px';
      clonedCanvas.style.display = 'block';
      clonedCanvas.style.margin = '0 auto';
      
      // Limpar modal e adicionar canvas clonado
      const modalContent = modal.querySelector('.modal-overlay-content') || modal;
      modalContent.innerHTML = '';
      modalContent.appendChild(clonedCanvas);
      
      // Guardar referência do canvas clonado
      chartModalState[chartId].clonedCanvas = clonedCanvas;

      // Mostra o modal
      modal.classList.remove('hidden');
      modal.style.display = 'flex';

      // Desabilitar scroll da página
      document.body.style.overflow = 'hidden';
    }
    //função que fecha o modal e remove o canvas clonado
    function closeModal(modalId, event) {
      if (event) {
        event.stopPropagation();
      }

      const modal = document.getElementById(modalId);
      if (!modal) return;

      // Descobrir qual chart está neste modal
      let chartId = '';
      if (modalId === 'methodChartModal') chartId = 'methodChart';
      else if (modalId === 'monthlyChartModal') chartId = 'monthlyChart';
      else if (modalId === 'patrimonyChartModal') chartId = 'patrimonyChart';

      // Remover APENAS o canvas clonado (o original nunca foi tocado)
      if (chartModalState[chartId].clonedCanvas) {
        chartModalState[chartId].clonedCanvas.remove();
        chartModalState[chartId].clonedCanvas = null;
      }

      // Esconder modal
      modal.classList.add('hidden');
      modal.style.display = 'none';

      // Reabilitar scroll
      document.body.style.overflow = 'auto';
    }
    let expenses = [];
    let incomes = [];
    let methodChart = null;
    let monthlyChart = null;
    let patrimonyChart = null;
    let currentPeriod = "12m"; // Default period for analytics
    let futurePeriod = "6m"; // Default period for future projections
    let listPeriod = "all"; // Default period for expenses/incomes lists

    // ============================================================
    // PERIOD MANAGER - Única fonte de verdade para mapeamento de
    // períodos. Os três sistemas (analytics, projeção futura, lista)
    // consomem este módulo. Mudanças em períodos/rótulos acontecem
    // aqui e propagam para todos.
    // ============================================================

    const PeriodManager = (() => {
      // Mapeamento de código -> nº de meses (passado OU futuro, sinal indica direção)
      const MONTHS_BACK = { "1m": 0, "3m": 2, "6m": 5, "12m": 11 };
      const MONTHS_FWD  = { "1m": 0, "3m": 2, "6m": 5, "12m": 11 };
      const LABELS = {
        "all":  "Todos",
        "1m":   "Mês atual",
        "3m":   "3 meses",
        "6m":   "6 meses",
        "12m":  "12 meses",
        "1m+":  "Próximo mês",
        "3m+":  "Próximos 3 meses",
        "6m+":  "Próximos 6 meses",
        "12m+": "Próximos 12 meses",
      };

      const isFuture = (p) => typeof p === "string" && p.endsWith("+");
      const stripFuture = (p) => (isFuture(p) ? p.slice(0, -1) : p);

      return {
        /**
         * Rótulo legível para o código de período.
         * @param {string} period
         * @returns {string}
         */
        label(period) {
          return LABELS[period] || "Período";
        },

        /**
         * Janela [start, end) em UTC para um código de período de ANÁLISE
         * (sempre olha para trás a partir do mês atual, terminando no
         * início do mês seguinte).
         * @param {string} period - "1m", "3m", "6m", "12m"
         * @returns {{start: Date|null, end: Date|null}}
         */
        analyticsRange(period) {
          if (period === "all" || !MONTHS_BACK.hasOwnProperty(period)) {
            return { start: null, end: null };
          }
          const now = new Date();
          const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - MONTHS_BACK[period], 1));
          const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1));
          return { start, end };
        },

        /**
         * Janela [start, end] em UTC para um código de período FUTURO
         * (sempre olha para frente a partir do próximo mês).
         * @param {string} period - "1m+", "3m+", "6m+", "12m+"
         * @returns {{start: Date, end: Date}}
         */
        futureRange(period) {
          const code = stripFuture(period);
          const months = MONTHS_FWD[code] !== undefined ? MONTHS_FWD[code] : 5;
          const now = new Date();
          const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1));
          const end = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + months + 1, 0));
          return { start, end };
        },

        /**
         * Janela [start, end) em UTC para um código de período de LISTA
         * (mesma semântica do analytics, mas aceita "all").
         * @param {string} period - "1m", "3m", "6m", "12m", "all"
         * @returns {{start: Date|null, end: Date|null}}
         */
        listRange(period) {
          if (period === "all") return { start: null, end: null };
          return this.analyticsRange(period);
        },
      };
    })();

    // ============================================================
    // PROJEÇÕES FUTURAS - Cálculo de valores futuros
    // ============================================================

    /**
     * Atualiza o estado visual dos botões de período futuro
     */
    function updateFutureButtonStyles() {
      const buttonIds = ["btn-future-1m", "btn-future-3m", "btn-future-6m", "btn-future-12m"];
      buttonIds.forEach((id) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        const btnPeriod = id.replace("btn-future-", "");
        const isActive = btnPeriod === futurePeriod;
        btn.classList.toggle("is-active", isActive);
        btn.setAttribute("aria-pressed", String(isActive));
      });
    }

    /**
     * Atualiza os cards de projeções futuras com os cálculos do período.
     * Delega para o backend (api_analytics_future) - fonte única de verdade
     * para expansão de parcelas.
     */
    async function renderFutureCards() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/future?period=${futurePeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar projeções");
        }
        const data = await res.json();

        // Preencher os cards de resumo existentes com dados futuros
        const expensesEl = document.getElementById("expenses-total");
        const incomesEl = document.getElementById("incomes-total");
        const balanceEl = document.getElementById("balance-total");

        if (expensesEl) expensesEl.textContent = formatCurrency(data.expenses_total);
        if (incomesEl) incomesEl.textContent = formatCurrency(data.incomes_total);
        if (balanceEl) {
          balanceEl.textContent = formatCurrency(data.balance);
          balanceEl.style.color = colorBalance(data.balance);
        }
      } catch (err) {
        console.error("Erro ao renderizar projeções futuras:", err);
      }
    }

    /**
     * Atualiza o estilo visual dos summary-cards (futuro vs passado)
     * @param {boolean} isFuture - ativa modo projeção quando true
     */
    function updateSummaryCardStyle(isFuture) {
      const container = document.getElementById("summary-cards-container");
      if (container) {
        container.classList.toggle("future-mode", isFuture);
      }
    }

    /**
     * Define o período de análise de projeções futuras e atualiza a UI.
     * Agora os dados futuros são exibidos nos próprios cards de resumo
     * do topo, com estilo visual alterado para indicar projeção.
     * @param {string} period - "1m", "3m", "6m", "12m"
     */
    function setFuturePeriod(period) {
      futurePeriod = period;
      updateSummaryCardStyle(true);
      clearAnalyticsButtonStyles();
      updateFutureButtonStyles();
      updateFuturePeriodLabels();
      renderFutureCards();
      loadMonthlyChartFuture(period);
      loadMethodChartFuture(period);
    }

    /**
     * Define o período de análise para os gráficos e atualiza a UI.
     * Atualiza currentPeriod, reestiliza os botões, atualiza os labels do header
     * e recarrega o resumo + gráficos (método, mensal).
     * @param {string} period - "1m", "3m", "6m", "12m"
     */
    function setPeriod(period) {
      currentPeriod = period;
      updateSummaryCardStyle(false);
      clearFutureButtonStyles();
      updateAnalyticsButtonStyles();
      updateAnalyticsPeriodLabels();
      loadAnalytics();
    }

    /**
     * Atualiza o estado visual (active) dos botões do seletor de período de análise
     * e dos labels de cabeçalho dos cards de resumo.
     */
    function updateAnalyticsButtonStyles() {
      const buttonIds = ["btn-1m", "btn-3m", "btn-6m", "btn-12m"];
      buttonIds.forEach((id) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        const btnPeriod = id.replace("btn-", "");
        const isActive = btnPeriod === currentPeriod;
        btn.classList.toggle("is-active", isActive);
        btn.setAttribute("aria-pressed", String(isActive));
      });
    }

    /**
     * Remove o estado ativo de todos os botões de período futuro.
     */
    function clearFutureButtonStyles() {
      const buttonIds = ["btn-future-1m", "btn-future-3m", "btn-future-6m", "btn-future-12m"];
      buttonIds.forEach((id) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        btn.classList.remove("is-active");
        btn.setAttribute("aria-pressed", "false");
      });
    }

    /**
     * Remove o estado ativo de todos os botões de período passado.
     */
    function clearAnalyticsButtonStyles() {
      const buttonIds = ["btn-1m", "btn-3m", "btn-6m", "btn-12m"];
      buttonIds.forEach((id) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        btn.classList.remove("is-active");
        btn.setAttribute("aria-pressed", "false");
      });
    }

    /**
     * Atualiza o texto do label de período nos cards de resumo e no título do
     * gráfico mensal para refletir o currentPeriod ativo.
     */
    function updateAnalyticsPeriodLabels() {
      const label = periodLabelsMap[currentPeriod] || "período selecionado";
      const headerLabels = [
        document.getElementById("header-period-label"),
        document.getElementById("header-period-label-2"),
        document.getElementById("header-period-label-3"),
      ];
      headerLabels.forEach((el) => {
        if (el) el.textContent = `(${label.toLowerCase()})`;
      });
      const monthlyLabel = document.getElementById("monthly-period-label");
      if (monthlyLabel) {
        monthlyLabel.textContent = label.toLowerCase();
      }
    }

    function updateFuturePeriodLabels() {
      const labelMap = { "1m": "próximo mês", "3m": "próximos 3 meses", "6m": "próximos 6 meses", "12m": "próximos 12 meses" };
      const label = labelMap[futurePeriod] || "período futuro";
      const headerLabels = [
        document.getElementById("header-period-label"),
        document.getElementById("header-period-label-2"),
        document.getElementById("header-period-label-3"),
      ];
      headerLabels.forEach((el) => {
        if (el) el.textContent = `(${label})`;
      });
      const monthlyLabel = document.getElementById("monthly-period-label");
      if (monthlyLabel) {
        monthlyLabel.textContent = label;
      }
    }

    /**
     * Recarrega o conjunto completo de analytics: cards de resumo, gráfico de
     * métodos e gráfico mensal, em paralelo.
     */
    async function loadAnalytics() {
      await Promise.all([
        loadSummary(),
        loadMethodChart(),
        loadMonthlyChart(),
      ]);
    }

    /**
     * Carrega o resumo (despesas, receitas, balanço) do período ativo e atualiza
     * os cards do topo da página.
     */
    async function loadSummary() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/summary?period=${currentPeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar resumo");
        }
        const data = await res.json();
        const expensesEl = document.getElementById("expenses-total");
        const incomesEl = document.getElementById("incomes-total");
        const balanceEl = document.getElementById("balance-total");
        if (expensesEl) expensesEl.textContent = formatCurrency(data.expenses_total);
        if (incomesEl) incomesEl.textContent = formatCurrency(data.incomes_total);
        if (balanceEl) {
          balanceEl.textContent = formatCurrency(data.balance);
          balanceEl.style.color = colorBalance(data.balance);
        }
      } catch (err) {
        console.error("Erro ao carregar resumo:", err);
      }
    }

    // Fechar dropdowns ao clicar fora
    let editingExpenseId = null;
    let editingIncomeId = null;

    // Função para normalizar data
    function normalizeDate(date) {
      if (typeof date === "string") {
        const [year, month, day] = date.slice(0, 10).split("-").map(Number);
        return new Date(Date.UTC(year, month - 1, day));
      }
      const d = new Date(date);
      return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
    }

    function getTodayDate() {
      const today = new Date();
      const year = today.getFullYear();
      const month = String(today.getMonth() + 1).padStart(2, "0");
      const day = String(today.getDate()).padStart(2, "0");
      return `${year}-${month}-${day}`;
    }

    function getTodayAsDate() {
      return normalizeDate(getTodayDate());
    }

    function formatDate(date) {
      const normalizedDate = normalizeDate(date);
      return normalizedDate.toLocaleDateString("pt-BR", {
        timeZone: "UTC",
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      });
    }

    function formatCurrency(value) {
      const numericValue = Number(value) || 0;
      return numericValue.toLocaleString("pt-BR", {
        style: "currency",
        currency: "BRL",
      });
    }

    function resolveCSSVar(name) {
      return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || null;
    }

    function colorBalance(value) {
      const numericValue = Number(value) || 0;
      if (numericValue < 0) return "#ff6b6b";
      if (numericValue === 0) return "#999999";
      return resolveCSSVar("--grass-green") || "#5FDD4D";
    }

    function resetCanvas(canvasId) {
      const canvas = document.getElementById(canvasId);
      if (!canvas) return null;

      if (window.Chart && typeof Chart.getChart === "function") {
        const existingChart = Chart.getChart(canvas);
        if (existingChart) existingChart.destroy();
      }

      if (canvasId === "methodChart" && methodChart) {
        methodChart.destroy();
        methodChart = null;
      } else if (canvasId === "monthlyChart" && monthlyChart) {
        monthlyChart.destroy();
        monthlyChart = null;
      } else if (canvasId === "patrimonyChart" && patrimonyChart) {
        patrimonyChart.destroy();
        patrimonyChart = null;
      }

      return canvas.getContext("2d");
    }

    // ============================================================
    // FILTRO DE PERÍODO PARA LISTAS (Expenses / Incomes)
    // ============================================================

    /**
     * Filtra itens por período com base na data (evitando shift de timezone)
     * Delega para PeriodManager para obter a janela.
     * @param {Array} items - array de itens (expanded com is_projection)
     * @param {string} period - "1m", "3m", "6m", "12m", "all"
     * @returns {Array} itens filtrados
     */
    function filterByPeriod(items, period) {
      if (period === "all") return items;
      const { start, end } = PeriodManager.listRange(period);
      if (!start) return items;
      return items.filter(item => {
        const d = normalizeDate(item.date);
        return d >= start && (end === null || d < end);
      });
    }

    /**
     * Rótulo legível para o período das listas. Mantido como alias local
     * para preservar a leitura do código existente.
     */
    const periodLabelsMap = new Proxy({}, {
      get: (_, key) => PeriodManager.label(key),
    });

    function togglePeriodDropdown(section) {
      const menu = document.getElementById(`${section}-period-menu`);
      const btn = document.getElementById(`${section}-period-dropdown-btn`);
      if (!menu || !btn) return;
      const isOpen = !menu.classList.contains("hidden");
      // Fechar todos os dropdowns antes
      ["expenses", "incomes"].forEach(s => {
        const m = document.getElementById(`${s}-period-menu`);
        const b = document.getElementById(`${s}-period-dropdown-btn`);
        if (m) m.classList.add("hidden");
        if (b) b.setAttribute("aria-expanded", "false");
      });
      if (!isOpen) {
        menu.classList.remove("hidden");
        btn.setAttribute("aria-expanded", "true");
      }
    }

    function setListPeriod(period, section) {
      listPeriod = period;
      const label = periodLabelsMap[period] || "Todos";

      // Atualizar ambos os dropdowns (expenses e incomes compartilham o mesmo período)
      ["expenses", "incomes"].forEach(s => {
        const labelEl = document.getElementById(`${s}-period-label`);
        const btn = document.getElementById(`${s}-period-dropdown-btn`);
        const menu = document.getElementById(`${s}-period-menu`);

        if (labelEl) labelEl.textContent = label;

        // Marcar item ativo no menu
        if (menu) {
          menu.querySelectorAll(".period-dropdown-item").forEach(item => {
            item.classList.toggle("active", item.dataset.period === period);
          });
          // Fechar menu
          menu.classList.add("hidden");
        }

        // Atualizar estado do botão
        if (btn) {
          btn.setAttribute("aria-expanded", "false");
          btn.classList.toggle("active", period !== "all");
        }
      });

      // Re-renderizar as listas
      renderExpenses();
      renderIncomes();
    }

    // Fechar dropdowns ao clicar fora
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".period-dropdown-wrapper")) {
        ["expenses", "incomes"].forEach(s => {
          const m = document.getElementById(`${s}-period-menu`);
          const b = document.getElementById(`${s}-period-dropdown-btn`);
          if (m) m.classList.add("hidden");
          if (b) b.setAttribute("aria-expanded", "false");
        });
      }
    });

    // Carregar dados ao iniciar
    async function init() {
      initProfileMenu();
      document.getElementById("expense-date").value = getTodayDate();
      document.getElementById("income-date").value = getTodayDate();
      await loadExpenses();
      await loadIncomes();
      await loadPatrimonyChart();
      await renderFutureCards();
      setPeriod("12m"); // Define período padrão e carrega análises

      // Listener para recalcular canvas ao redimensionar janela
      window.addEventListener('resize', function() {
        Object.keys(chartModalState).forEach(chartId => {
          if (chartModalState[chartId].clonedCanvas) {
            const clonedCanvas = chartModalState[chartId].clonedCanvas;
            const originalCanvas = document.getElementById(chartId);
            if (originalCanvas && clonedCanvas.parentElement) {
              const maxWidth = window.innerWidth - 40;
              const maxHeight = window.innerHeight - 80;
              const aspectRatio = originalCanvas.width / originalCanvas.height;
              
              let finalWidth = Math.min(maxWidth, 1000);
              let finalHeight = finalWidth / aspectRatio;
              
              if (finalHeight > maxHeight) {
                finalHeight = maxHeight;
                finalWidth = finalHeight * aspectRatio;
              }
              
              clonedCanvas.style.width = finalWidth + 'px';
              clonedCanvas.style.height = finalHeight + 'px';
            }
          }
        });
      });
    }

    // Mudar abas
    function switchTab(tabName, event) {
      document
        .querySelectorAll(".tab-content")
        .forEach((el) => el.classList.remove("active"));
      document
        .querySelectorAll(".tab-btn")
        .forEach((el) => el.classList.remove("active"));
      document.getElementById(tabName + "-tab").classList.add("active");

      const tabButton = Array.from(document.querySelectorAll(".tab-buttons .tab-btn")).find((button) => {
        const action = button.getAttribute("onclick") || "";
        return action.includes(`'${tabName}'`) || action.includes(`"${tabName}"`);
      });

      if (tabButton) {
        tabButton.classList.add("active");
      } else if (event && event.target.classList.contains("tab-btn")) {
        event.target.classList.add("active");
      }

      if (tabName === "analytics") {
        setTimeout(() => {
          if (methodChart) methodChart.resize();
          if (monthlyChart) monthlyChart.resize();
          if (patrimonyChart) patrimonyChart.resize();
        }, 100);
      }
    }

    // Despesas
    async function loadExpenses() {
      try {
        const res = await apiRequest("/treasury/expenses");
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar despesas");
        }
        const data = await res.json();
        if (Array.isArray(data)) {
          expenses = data;
        } else if (data && data.data) {
          expenses = data.data;
        }
        renderExpenses();
      } catch (err) {
        console.error("Erro ao carregar despesas:", err);
      }
    }

    function renderExpenses() {
      const list = document.getElementById("expenses-list");
      if (expenses.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><div class="empty-state-icon">📭</div><p>Nenhuma despesa registrada</p></div>';
        return;
      }

      // Expandir todas as parcelas (reais + projeções)
      const expanded = expenses;
      
      // Aplicar filtro de período da lista
      const filtered = filterByPeriod(expanded, listPeriod);
      
      if (filtered.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><div class="empty-state-icon">📭</div><p>Nenhuma despesa encontrada no período selecionado</p></div>';
        return;
      }
      
      // Ordenar por data desc
      filtered.sort((a, b) => new Date(b.date) - new Date(a.date));

      list.innerHTML = filtered
        .map(
          (exp) => {
            const isProjection = exp.is_projection;
            const isVirtual = exp.is_virtual;
            const projectionClass = isProjection ? 'installment-projection' : '';
            const projectionBadge = isProjection ? ' <span class="projection-badge">(projeção)</span>' : '';
            
            return `
      <div class="item-card expense-card ${projectionClass}">
        <div class="item-info">
          <h4>${exp.name}${exp.repeat_times > 1 ? ` <span class="installment-badge">${exp.installment_number}/${exp.repeat_times}</span>` : ""}${projectionBadge}</h4>
          <p class="item-detail">📅 ${formatDate(exp.date)}${isProjection ? ' <span style="color: #999; font-style: italic;">(futuro)</span>' : ''}</p>
          <p class="item-detail">💳 ${getMethodLabel(exp.method)}</p>
          ${exp.notes ? `<p class="item-detail item-notes">📝 ${exp.notes}</p>` : ""}
        </div>
        <div class="item-controls">
          <div class="item-value">${formatCurrency(exp.value)}</div>
          <div class="item-actions">
            ${!isVirtual ? `<button class="btn-icon" onclick="editExpense(${exp.real_id})">✏️</button>` : ''}
            ${!isVirtual ? `<button class="btn-icon delete" onclick="deleteExpense(${exp.real_id})">🗑️</button>` : ''}
          </div>
        </div>
      </div>
    `;
          }
        )
        .join("");
    }

    function clearExpenseForm() {
      document.getElementById("expense-name").value = "";
      document.getElementById("expense-value").value = "";
      document.getElementById("expense-date").value = getTodayDate();
      document.getElementById("expense-method").value = "debit";
      document.getElementById("expense-notes").value = "";
      document.getElementById("expense-repeat-times").value = "1";
      editingExpenseId = null;
      document.querySelector("#expenses-tab .btn-primary").textContent =
        "Registrar Despesa";
    }

    async function saveExpense() {
      const name = document.getElementById("expense-name").value.trim();
      const value = parseFloat(document.getElementById("expense-value").value);
      const date = document.getElementById("expense-date").value;
      const method = document.getElementById("expense-method").value;
      const notes = document.getElementById("expense-notes").value.trim();
      const repeatTimes = parseInt(document.getElementById("expense-repeat-times").value) || 1;

      if (!name || !value || !date || value <= 0) {
        alert("Preencha todos os campos obrigatórios");
        return;
      }

      try {
        if (editingExpenseId !== null) {
          await apiRequest(`/treasury/expenses/${editingExpenseId}`, {
            method: "PUT",
            body: JSON.stringify({
              name,
              value,
              date,
              method,
              notes: notes || null,
              repeat_times: repeatTimes,
            }),
          });
          editingExpenseId = null;
          document.querySelector("#expenses-tab .btn-primary").textContent =
            "Registrar Despesa";
        } else {
          await apiRequest("/treasury/expenses", {
            method: "POST",
            body: JSON.stringify({
              name,
              value,
              date,
              method,
              notes: notes || null,
              repeat_times: repeatTimes,
            }),
          });
        }
        clearExpenseForm();
        await loadExpenses();
        await refreshAllData();
      } catch (err) {
        alert("Erro ao salvar despesa: " + err.message);
      }
    }

    async function deleteExpense(id) {
      if (!confirm("Tem certeza que deseja deletar esta despesa?")) return;
      try {
        await apiRequest(`/treasury/expenses/${id}`, { method: "DELETE" });
        await loadExpenses();
        await refreshAllData();
      } catch (err) {
        alert("Erro ao deletar despesa: " + err.message);
      }
    }

    // Receitas
    async function loadIncomes() {
      try {
        const res = await apiRequest("/treasury/incomes");
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar receitas");
        }
        const data = await res.json();
        if (Array.isArray(data)) {
          incomes = data;
        } else if (data && data.data) {
          incomes = data.data;
        }
        renderIncomes();
      } catch (err) {
        console.error("Erro ao carregar receitas:", err);
      }
    }

    function renderIncomes() {
      const list = document.getElementById("incomes-list");
      if (incomes.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><div class="empty-state-icon">📭</div><p>Nenhuma receita registrada</p></div>';
        return;
      }

      // Expandir todas as parcelas (reais + projeções)
      const expanded = incomes;
      
      // Aplicar filtro de período da lista
      const filtered = filterByPeriod(expanded, listPeriod);
      
      if (filtered.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><div class="empty-state-icon">📭</div><p>Nenhuma receita encontrada no período selecionado</p></div>';
        return;
      }
      
      // Ordenar por data desc
      filtered.sort((a, b) => new Date(b.date) - new Date(a.date));

      list.innerHTML = filtered
        .map(
          (inc) => {
            const isProjection = inc.is_projection;
            const isVirtual = inc.is_virtual;
            const projectionBadge = isProjection ? ' <span class="projection-badge">(projeção)</span>' : '';
            
            return `
      <div class="item-card income-card ${isProjection ? 'installment-projection' : ''}">
        <div class="item-info">
          <h4>${inc.name}${inc.repeat_times > 1 ? ` <span class="installment-badge">${inc.installment_number}/${inc.repeat_times}</span>` : ""}${projectionBadge}</h4>
          <p class="item-detail">📅 ${formatDate(inc.date)}${isProjection ? ' <span style="color: #999; font-style: italic;">(futuro)</span>' : ''}</p>
          ${inc.notes ? `<p class="item-detail item-notes">📝 ${inc.notes}</p>` : ""}
        </div>
        <div class="item-controls">
          <div class="item-value income-value">${formatCurrency(inc.value)}</div>
          <div class="item-actions">
            ${!isVirtual ? `<button class="btn-icon" onclick="editIncome(${inc.real_id})">✏️</button>` : ''}
            ${!isVirtual ? `<button class="btn-icon delete" onclick="deleteIncome(${inc.real_id})">🗑️</button>` : ''}
          </div>
        </div>
      </div>
    `;
          }
        )
        .join("");
    }

    function clearIncomeForm() {
      document.getElementById("income-name").value = "";
      document.getElementById("income-value").value = "";
      document.getElementById("income-date").value = getTodayDate();
      document.getElementById("income-notes").value = "";
      document.getElementById("income-repeat-times").value = "1";
      editingIncomeId = null;
      document.querySelector("#incomes-tab .btn-primary").textContent =
        "Registrar Receita";
    }

    async function saveIncome() {
      const name = document.getElementById("income-name").value.trim();
      const value = parseFloat(document.getElementById("income-value").value);
      const date = document.getElementById("income-date").value;
      const notes = document.getElementById("income-notes").value.trim();
      const repeatTimes = parseInt(document.getElementById("income-repeat-times").value) || 1;

      if (!name || !value || !date || value <= 0) {
        alert("Preencha todos os campos obrigatórios");
        return;
      }

      try {
        if (editingIncomeId !== null) {
          await apiRequest(`/treasury/incomes/${editingIncomeId}`, {
            method: "PUT",
            body: JSON.stringify({
              name,
              value,
              date,
              notes: notes || null,
              repeat_times: repeatTimes,
            }),
          });
          editingIncomeId = null;
          document.querySelector("#incomes-tab .btn-primary").textContent =
            "Registrar Receita";
        } else {
          await apiRequest("/treasury/incomes", {
            method: "POST",
            body: JSON.stringify({
              name,
              value,
              date,
              notes: notes || null,
              repeat_times: repeatTimes,
            }),
          });
        }
        clearIncomeForm();
        await loadIncomes();
        await refreshAllData();
        await renderFutureCards();
      } catch (err) {
        alert("Erro ao salvar receita: " + err.message);
      }
    }

    async function deleteIncome(id) {
      if (!confirm("Tem certeza que deseja deletar esta receita?")) return;
      try {
        await apiRequest(`/treasury/incomes/${id}`, { method: "DELETE" });
        await loadIncomes();
        await refreshAllData();
        await renderFutureCards();
      } catch (err) {
        alert("Erro ao deletar receita: " + err.message);
      }
    }

    async function loadMethodChart() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/by-method?period=${currentPeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico");
        }
        const data = await res.json();
        if (data && Object.keys(data).length > 0) {
          const labels = Object.keys(data).map(getMethodLabel);
          const values = Object.values(data);

          const ctx = resetCanvas("methodChart");
          if (!ctx) return;

          // Plugin para exibir valores nas fatias
          const dataLabelsPlugin = {
            id: "dataLabels",
            afterDatasetsDraw(chart) {
              const canvasContext = chart.ctx;
              const positions = []; // Array para rastrear posições dos textos

              chart.data.datasets.forEach((dataset, datasetIndex) => {
                const meta = chart.getDatasetMeta(datasetIndex);

                // Verificar se o dataset inteiro está oculto
                if (meta.hidden) {
                  return;
                }

                meta.data.forEach((datapoint, index) => {
                  // Chart.js 3.x: getDataVisibility(index) é a API correta para
                  // checar se um item do doughnut foi ocultado pela legenda.
                  // datapoint.hidden NÃO é atualizado pelo click handler da legenda.
                  if (!chart.getDataVisibility(index)) {
                    return;
                  }

                  const { x, y } = datapoint.tooltipPosition();
                  const value = dataset.data[index];
                  const label = formatCurrency(value);

                  // Medir tamanho do texto para detecção de colisão
                  canvasContext.font = "bold 11px Arial";
                  const metrics = canvasContext.measureText(label);
                  const textWidth = metrics.width;
                  const textHeight = 14; // Aproximado para 11px

                  // Verificar colisão com textos anteriores
                  let finalY = y;
                  let collisionDetected = false;

                  for (let pos of positions) {
                    const distance = Math.abs(finalY - pos.y);
                    if (
                      distance < textHeight + 5 &&
                      Math.abs(x - pos.x) < textWidth + 10
                    ) {
                      collisionDetected = true;
                      // Mover para cima ou para baixo
                      finalY =
                        pos.y < y
                          ? pos.y - (textHeight + 5)
                          : pos.y + (textHeight + 5);
                      break;
                    }
                  }

                  // Registrar posição do texto
                  positions.push({
                    x,
                    y: finalY,
                    width: textWidth,
                    height: textHeight,
                  });

                  // Desenhar com contorno preto para melhor visibilidade
                  canvasContext.fillStyle = "black";
                  canvasContext.font = "bold 11px Arial";
                  canvasContext.textAlign = "center";
                  canvasContext.textBaseline = "middle";

                  // Desenhar contorno (shadow effect)
                  for (let i = -2; i <= 2; i++) {
                    for (let j = -2; j <= 2; j++) {
                      if (i !== 0 || j !== 0) {
                        canvasContext.fillText(label, x + i, finalY + j);
                      }
                    }
                  }

                  // Desenhar texto branco por cima
                  canvasContext.fillStyle = "white";
                  canvasContext.fillText(label, x, finalY);
                });
              });
            },
          };

          methodChart = new Chart(ctx, {
            type: "doughnut",
            data: {
              labels: labels,
              datasets: [
                {
                  data: values,
                  backgroundColor: [
                    "#ff54a9",
                    "#FFD700",
                    "#9966CC",
                    "#fd6b36",
                    "#5FDD4D",
                    "#fd0389",
                  ],
                  borderColor: "#fff",
                  borderWidth: 2,
                  hoverOffset: 45,
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: {
                  position: "left",
                  labels: {
                    font: {
                      size: 16,
                      weight: "bold",
                    },
                    padding: 20,
                    usePointStyle: true,
                    pointStyle: "circle",
                  },
                },
                tooltip: {
                  callbacks: {
                    label: function (context) {
                      return (
                        context.label + ": " + formatCurrency(context.parsed)
                      );
                    },
                  },
                },
              },
            },
            plugins: [dataLabelsPlugin],
          });
        }
      } catch (err) {
        console.error("Erro ao carregar gráfico de métodos:", err);
      }
    }

    async function loadMethodChartFuture() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/by-method-future?period=${futurePeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar projeção por método");
        }
        const data = await res.json();
        if (data && Object.keys(data).length > 0) {
          const labels = Object.keys(data).map(getMethodLabel);
          const values = Object.values(data);

          const ctx = resetCanvas("methodChart");
          if (!ctx) return;

          const dataLabelsPlugin = {
            id: "dataLabels",
            afterDatasetsDraw(chart) {
              const canvasContext = chart.ctx;
              const positions = [];

              chart.data.datasets.forEach((dataset, datasetIndex) => {
                const meta = chart.getDatasetMeta(datasetIndex);

                if (meta.hidden) {
                  return;
                }

                meta.data.forEach((datapoint, index) => {
                  if (!chart.getDataVisibility(index)) {
                    return;
                  }

                  const { x, y } = datapoint.tooltipPosition();
                  const value = dataset.data[index];
                  const label = formatCurrency(value);

                  canvasContext.font = "bold 11px Arial";
                  const metrics = canvasContext.measureText(label);
                  const textWidth = metrics.width;
                  const textHeight = 14;

                  let finalY = y;
                  let collisionDetected = false;

                  for (let pos of positions) {
                    const distance = Math.abs(finalY - pos.y);
                    if (
                      distance < textHeight + 5 &&
                      Math.abs(x - pos.x) < textWidth + 10
                    ) {
                      collisionDetected = true;
                      finalY =
                        pos.y < y
                          ? pos.y - (textHeight + 5)
                          : pos.y + (textHeight + 5);
                      break;
                    }
                  }

                  positions.push({
                    x,
                    y: finalY,
                    width: textWidth,
                    height: textHeight,
                  });

                  canvasContext.fillStyle = "black";
                  canvasContext.font = "bold 11px Arial";
                  canvasContext.textAlign = "center";
                  canvasContext.textBaseline = "middle";

                  for (let i = -2; i <= 2; i++) {
                    for (let j = -2; j <= 2; j++) {
                      if (i !== 0 || j !== 0) {
                        canvasContext.fillText(label, x + i, finalY + j);
                      }
                    }
                  }

                  canvasContext.fillStyle = "white";
                  canvasContext.fillText(label, x, finalY);
                });
              });
            },
          };

          methodChart = new Chart(ctx, {
            type: "doughnut",
            data: {
              labels: labels,
              datasets: [
                {
                  data: values,
                  backgroundColor: [
                    "#ff54a9",
                    "#FFD700",
                    "#9966CC",
                    "#fd6b36",
                    "#5FDD4D",
                    "#fd0389",
                  ],
                  borderColor: "#fff",
                  borderWidth: 2,
                  hoverOffset: 45,
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: {
                  position: "left",
                  labels: {
                    font: {
                      size: 16,
                      weight: "bold",
                    },
                    padding: 20,
                    usePointStyle: true,
                    pointStyle: "circle",
                  },
                },
                tooltip: {
                  callbacks: {
                    label: function (context) {
                      return (
                        context.label + ": " + formatCurrency(context.parsed)
                      );
                    },
                  },
                },
              },
            },
            plugins: [dataLabelsPlugin],
          });
        }
      } catch (err) {
        console.error("Erro ao carregar projeção por método:", err);
      }
    }
    
    async function downloadChart(chart_to_download) {
      // Exporta o gráfico como data URL
      const chartDataUrl = chart_to_download.toBase64Image();

      // Cria uma Image a partir do data URL do chart
      const chartImg = new Image();
      chartImg.src = chartDataUrl;
      await new Promise(resolve => { chartImg.onload = resolve; });

      // Cria canvas offscreen com fundo branco
      const offscreen = document.createElement('canvas');
      offscreen.width = chartImg.width;
      offscreen.height = chartImg.height;
      const ctx = offscreen.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, offscreen.width, offscreen.height);
      ctx.drawImage(chartImg, 0, 0);

      // Converte para base64 com fundo branco
      const img = offscreen.toDataURL('image/png');

      try {
        const res = await fetch("/api/treasury/analytics/download", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken(),
          },
          credentials: "same-origin",
          body: JSON.stringify({ image: img }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao baixar gráfico");
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        const disposition = res.headers.get("Content-Disposition");
        let filename = "grafico.png";
        if (disposition) {
          const match = disposition.match(/filename="?([^"]+)"?/);
          if (match) filename = match[1];
        }
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } catch (err) {
        console.error("Erro ao baixar gráfico:", err);
        alert("Erro ao baixar gráfico: " + err.message);
      }
    }
    async function loadMonthlyChart() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/monthly?period=${currentPeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico mensal");
        }
        const data = await res.json();
        if (data && Object.keys(data).length > 0) {
          const months = Object.keys(data).sort();
          const expenses = months.map((m) => data[m].expenses);
          const incomes = months.map((m) => data[m].incomes);
          const balance = months.map((m) => data[m].balance);

          const ctx = resetCanvas("monthlyChart");
          if (!ctx) return;
          monthlyChart = new Chart(ctx, {
            type: "bar",
            data: {
              labels: months.map((m) => {
                const [year, month] = m.split("-");
                return new Date(year, parseInt(month) - 1).toLocaleDateString(
                  "pt-BR",
                  { month: "short", year: "2-digit" },
                );
              }),
              datasets: [
                {
                  label: "Despesas",
                  data: expenses,
                  backgroundColor: "#ff54a9",
                  borderColor: "#ff54a9",
                  borderWidth: 1,
                },
                {
                  label: "Receitas",
                  data: incomes,
                  backgroundColor: "#FFD700",
                  borderColor: "#FFD700",
                  borderWidth: 1,
                },
                {
                  label: "Saldo",
                  data: balance,
                  backgroundColor: balance.map((v) => colorBalance(v)),
                  borderColor: balance.map((v) => colorBalance(v)),
                  borderWidth: 1,
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                customCanvasBackgroundColor: {
                  color: "#f0f0f0",
                },
                legend: {
                  display: true,
                  labels: {
                    font: { size: 12 },
                  },
                },
              },
              scales: {
                y: {
                  beginAtZero: true,
                  ticks: {
                    callback: function (value) {
                      return "R$ " + value.toLocaleString("pt-BR");
                    },
                  },
                },
              },
            },
          });
        }
      } catch (err) {
        console.error("Erro ao carregar gráfico mensal:", err);
      }
    }

    async function loadMonthlyChartFuture() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/monthly-future?period=${futurePeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar projeção mensal");
        }
        const data = await res.json();
        const monthsData = data.months;

        if (monthsData && Object.keys(monthsData).length > 0) {
          const months = Object.keys(monthsData).sort();
          const expenses = months.map((m) => monthsData[m].expenses);
          const incomes = months.map((m) => monthsData[m].incomes);
          const balance = months.map((m) => monthsData[m].balance);
          const isProjection = months.map((m) => monthsData[m].is_projection);

          const labels = months.map((m) => {
            const [year, month] = m.split("-");
            return new Date(year, parseInt(month) - 1).toLocaleDateString(
              "pt-BR",
              { month: "short", year: "2-digit" },
            );
          });

          // Separar dados: real future (repeat_times) vs pure projection (media)
          const realExpenses = expenses.map((v, i) => isProjection[i] ? null : v);
          const projExpenses = expenses.map((v, i) => isProjection[i] ? v : null);
          const realIncomes = incomes.map((v, i) => isProjection[i] ? null : v);
          const projIncomes = incomes.map((v, i) => isProjection[i] ? v : null);
          const realBalance = balance.map((v, i) => isProjection[i] ? null : v);
          const projBalance = balance.map((v, i) => isProjection[i] ? v : null);

          // Conectar ultimo ponto real com primeiro projetado
          const lastRealIdx = isProjection.indexOf(true) - 1;
          if (lastRealIdx >= 0 && lastRealIdx < months.length - 1) {
            projExpenses[lastRealIdx] = realExpenses[lastRealIdx];
            projIncomes[lastRealIdx] = realIncomes[lastRealIdx];
            projBalance[lastRealIdx] = realBalance[lastRealIdx];
          }

          const ctx = resetCanvas("monthlyChart");
          if (!ctx) return;

          monthlyChart = new Chart(ctx, {
            type: "bar",
            data: {
              labels: labels,
              datasets: [
                {
                  label: "Despesas",
                  data: realExpenses,
                  backgroundColor: "#ff54a9",
                  borderColor: "#ff54a9",
                  borderWidth: 1,
                },
                {
                  label: "Despesas (projetado)",
                  data: projExpenses,
                  backgroundColor: "rgba(255, 84, 169, 0.4)",
                  borderColor: "#ff54a9",
                  borderWidth: 2,
                  borderDash: [5, 5],
                },
                {
                  label: "Receitas",
                  data: realIncomes,
                  backgroundColor: "#FFD700",
                  borderColor: "#FFD700",
                  borderWidth: 1,
                },
                {
                  label: "Receitas (projetado)",
                  data: projIncomes,
                  backgroundColor: "rgba(255, 215, 0, 0.4)",
                  borderColor: "#FFD700",
                  borderWidth: 2,
                  borderDash: [5, 5],
                },
                {
                  label: "Saldo",
                  data: realBalance,
                  backgroundColor: realBalance.map((v) => {
                    if (v === null) return "transparent";
                    return colorBalance(v);
                  }),
                  borderColor: realBalance.map((v) => {
                    if (v === null) return "transparent";
                    return colorBalance(v);
                  }),
                  borderWidth: 1,
                },
                {
                  label: "Saldo (projetado)",
                  data: projBalance,
                  backgroundColor: projBalance.map((v) => {
                    if (v === null) return "transparent";
                    if (v < 0) return "rgba(255, 107, 107, 0.3)";
                    if (v === 0) return "rgba(153, 153, 153, 0.3)";
                    return "rgba(255, 105, 180, 0.3)";
                  }),
                  borderColor: projBalance.map((v) => {
                    if (v === null) return "transparent";
                    return colorBalance(v);
                  }),
                  borderWidth: 2,
                  borderDash: [5, 5],
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: {
                  display: true,
                  labels: {
                    font: { size: 12 },
                  },
                },
              },
              scales: {
                y: {
                  beginAtZero: true,
                  ticks: {
                    callback: function (value) {
                      return "R$ " + value.toLocaleString("pt-BR");
                    },
                  },
                },
              },
            },
          });
        }
      } catch (err) {
        console.error("Erro ao carregar projeção mensal:", err);
      }
    }

    function getMethodLabel(method) {
      const labels = {
        credit: "Crédito",
        debit: "Débito",
        cash: "Dinheiro",
        transfer: "Transferência",
        pix: "Pix",
        bill: "Boleto",
      };
      return labels[method] || method;
    }

    async function refreshAllData() {
      await loadAnalytics();
      await loadPatrimonyChart();
    }

    function editExpense(id) {
      const exp = expenses.find((e) => e.real_id === id && !e.is_virtual);
      if (exp) {
        editingExpenseId = id;
        document.getElementById("expense-name").value = exp.name;
        document.getElementById("expense-value").value = exp.value;
        document.getElementById("expense-date").value = exp.date.split("T")[0];
        document.getElementById("expense-method").value = exp.method;
        document.getElementById("expense-notes").value = exp.notes || "";
        document.getElementById("expense-repeat-times").value = exp.repeat_times || 1;
        document.querySelector("#expenses-tab .btn-primary").textContent =
          "Atualizar Despesa";
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    }

    function editIncome(id) {
      const inc = incomes.find((i) => i.real_id === id && !i.is_virtual);
      if (inc) {
        editingIncomeId = id;
        document.getElementById("income-name").value = inc.name;
        document.getElementById("income-value").value = inc.value;
        document.getElementById("income-date").value = inc.date.split("T")[0];
        document.getElementById("income-notes").value = inc.notes || "";
        document.getElementById("income-repeat-times").value = inc.repeat_times || 1;
        document.querySelector("#incomes-tab .btn-primary").textContent =
          "Atualizar Receita";
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    }

      async function loadPatrimonyChart() {
      // patrimony sempre mostra 12 meses a partir do mês atual

      try {
        const res = await apiRequest(
          `/treasury/analytics/patrimony`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico de patrimônio");
        }
        const data = await res.json();
        const monthsData = data.months;

        if (monthsData && Object.keys(monthsData).length > 0) {
          const months = Object.keys(monthsData).sort();
          const expenses = months.map((m) => monthsData[m].expenses);
          const incomes = months.map((m) => monthsData[m].incomes);
          const balance = months.map((m) => monthsData[m].balance);
          const accumulated_balance = months.map((m) => monthsData[m].accumulated_balance);
          const isProjection = months.map((m) => monthsData[m].is_projection);

          // Gerar labels dos meses (ex: "mar. 26", "abr. 26")
          const labels = months.map((m) => {
            const [year, month] = m.split("-");
            return new Date(year, parseInt(month) - 1).toLocaleDateString(
              "pt-BR",
              { month: "short", year: "2-digit" },
            );
          });

          // Definir estilos de borda: tracejado para projeção
          const solidBorder = [];
          const dashedBorder = [];
          isProjection.forEach((proj) => {
            if (proj) {
              dashedBorder.push(5, 5);
            } else {
              solidBorder.push(0);
            }
          });

          const ctx = resetCanvas("patrimonyChart");
          if (!ctx) return;

          // Separar dados reais e projetados para datasets distintos
          const realExpenses = expenses.map((v, i) => isProjection[i] ? null : v);
          const projExpenses = expenses.map((v, i) => isProjection[i] ? v : null);
          const realIncomes = incomes.map((v, i) => isProjection[i] ? null : v);
          const projIncomes = incomes.map((v, i) => isProjection[i] ? v : null);
          const realBalance = balance.map((v, i) => isProjection[i] ? null : v);
          const projBalance = balance.map((v, i) => isProjection[i] ? v : null);
          const realAccum = accumulated_balance.map((v, i) => isProjection[i] ? null : v);
          const projAccum = accumulated_balance.map((v, i) => isProjection[i] ? v : null);

          // Conectar o último ponto real com o primeiro projetado
          const lastRealIdx = isProjection.indexOf(true) - 1;
          if (lastRealIdx >= 0 && lastRealIdx < months.length - 1) {
            projExpenses[lastRealIdx] = realExpenses[lastRealIdx];
            projIncomes[lastRealIdx] = realIncomes[lastRealIdx];
            projBalance[lastRealIdx] = realBalance[lastRealIdx];
            projAccum[lastRealIdx] = realAccum[lastRealIdx];
          }

          patrimonyChart = new Chart(ctx, {
            type: "line",
            data: {
              labels: labels,
              datasets: [
                {
                  label: "Saldo acumulado projetado",
                  data: projAccum,
                  borderCapStyle: "square",
                  backgroundColor: "#00d9ffff",
                  borderColor: "#00c3ffff",
                  pointStyle: "rectRot",
                  borderWidth: 2,
                  borderDash: [5, 5],
                  tension: 0.4,
                  fill: false,
                  spanGaps: false,
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: {
                  display: true,
                  labels: {
                    font: { size: 12 },
                  },
                },
              },
              scales: {
                y: {
                  beginAtZero: true,
                  ticks: {
                    callback: function (value) {
                      return "R$ " + value.toLocaleString("pt-BR");
                    },
                  },
                },
              },
            },
          });
        }
      } catch (err) {
        console.error("Erro ao carregar gráfico de patrimônio:", err);
      }
    }

    // Inicializar
    init();

    function toggleAboutChart(chartId) {
      document.getElementById(chartId).classList.toggle("show");
    }

