    
    function cssVar(name) {
      return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }

    function isDarkTheme() {
      const bg = cssVar("--bg-card") || "#ffffff";
      const hex = bg.replace("#", "");
      if (hex.length !== 6) return false;
      const r = parseInt(hex.substring(0, 2), 16);
      const g = parseInt(hex.substring(2, 4), 16);
      const b = parseInt(hex.substring(4, 6), 16);
      return (0.299 * r + 0.587 * g + 0.114 * b) < 128;
    }

    function themeTextColor() {
      const varColor = cssVar("--text-secondary");
      if (varColor) return varColor;
      return isDarkTheme() ? "#cccccc" : "#666666";
    }

    function themeCanvasBg() {
      const varBg = cssVar("--bg-surface");
      if (varBg) return varBg;
      return isDarkTheme() ? "#1a1a1a" : "#f0f0f0";
    }

    function themeGridColor() {
      return isDarkTheme() ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)";
    }

    function saldoLegendPoint() {
      var c = document.createElement("canvas");
      c.width = 20; c.height = 20;
      var cx = c.getContext("2d");
      cx.fillStyle = resolveCSSVar("--color-positive") || "#22c55e";
      cx.fillRect(0, 0, 10, 20);
      cx.fillStyle = resolveCSSVar("--color-negative") || "#ef4444";
      cx.fillRect(10, 0, 10, 20);
      return c;
    }




    // Gerenciar state dos modais de gráficos
    let chartModalState = {
      methodChart: { modalInstance: null },
      monthlyChart: { modalInstance: null },
      patrimonyChart: { modalInstance: null }
    };
    var chartRegistry = {};

    function copyOpts(o) {
      if (typeof o !== 'object' || o === null) return o;
      if (Array.isArray(o)) return o.map(copyOpts);
      var c = {};
      for (var k in o) {
        if (Object.prototype.hasOwnProperty.call(o, k)) c[k] = copyOpts(o[k]);
      }
      return c;
    }

    function isMobile() {
      return window.innerWidth < 768;
    }

    function isPortrait() {
      return window.innerHeight > window.innerWidth;
    }

    function buildRotatePrompt() {
      var div = document.createElement('div');
      div.className = 'rotate-prompt';
      div.setAttribute('aria-label', 'Gire o dispositivo para modo paisagem');
      var icon = document.createElement('div');
      icon.className = 'rotate-icon';
      icon.setAttribute('aria-hidden', 'true');
      div.appendChild(icon);
      var msg = document.createElement('p');
      msg.textContent = 'Gire o celular para o modo paisagem';
      div.appendChild(msg);
      return div;
    }

    function handleMobileOrientation(chartId, modal) {
      var canvas = document.getElementById(chartId + '-modal-canvas');
      var prompt = modal.querySelector('.rotate-prompt');

      if (isPortrait()) {
        if (!prompt) {
          prompt = buildRotatePrompt();
          var content = modal.querySelector('.modal-overlay-content');
          if (content) content.prepend(prompt);
        }
        if (canvas) canvas.style.display = 'none';
      } else {
        if (prompt) prompt.style.display = 'none';
        if (canvas) canvas.style.display = 'block';
      }
    }

    var orientResizeRaf = null;

    function onOrientationChange(chartId) {
      var modal = document.getElementById(chartId + 'Modal');
      if (!modal) return;
      handleMobileOrientation(chartId, modal);
      if (!isPortrait()) {
        if (orientResizeRaf) cancelAnimationFrame(orientResizeRaf);
        orientResizeRaf = requestAnimationFrame(function () {
          orientResizeRaf = requestAnimationFrame(function () {
            orientResizeRaf = null;
            var inst = chartModalState[chartId].modalInstance;
            if (inst) {
              var canvas = document.getElementById(chartId + '-modal-canvas');
              if (canvas) {
                canvas.width = canvas.clientWidth;
                canvas.height = canvas.clientHeight;
                inst.resize();
              }
            }
          });
        });
      }
    }

    function setupMobileChart(chartId, modal, canvas) {
      handleMobileOrientation(chartId, modal);
      var handler = function () { onOrientationChange(chartId); };
      window.addEventListener('resize', handler);
      modal._orientCleanup = function () {
        window.removeEventListener('resize', handler);
      };
    }

    function openChartModal(chartId) {
      const chart = chartRegistry[chartId];
      if (!chart) return;

      const modal = document.getElementById(chartId + 'Modal');
      if (!modal) return;

      if (chartModalState[chartId].modalInstance) {
        chartModalState[chartId].modalInstance.destroy();
        chartModalState[chartId].modalInstance = null;
      }

      const modalContent = modal.querySelector('.modal-overlay-content') || modal;
      modalContent.innerHTML = '<canvas id="' + chartId + '-modal-canvas" class="chart-modal-clone"></canvas>';

      modal.classList.remove('hidden');
      document.body.style.overflow = 'hidden';

      requestAnimationFrame(function () {
        const canvas = document.getElementById(chartId + '-modal-canvas');
        if (!canvas) return;

        var origCanvas = chart.canvas;
        var viewW = window.innerWidth * 0.85;
        var viewH = window.innerHeight * 0.85;
        var ratio = 1;

        if (origCanvas && !isMobile()) {
          var ow = origCanvas.width;
          var oh = origCanvas.height;
          if (ow > 0 && oh > 0) {
            ratio = ow / oh;
            var w = Math.min(viewW, ow * 1.4);
            var h = w / ratio;
            if (h > viewH) { h = viewH; w = h * ratio; }
            canvas.style.width = Math.round(w) + 'px';
            canvas.style.height = Math.round(h) + 'px';
            canvas.width = Math.round(w);
            canvas.height = Math.round(h);
          }
        }

        if (!canvas.width || canvas.width < 10) {
          canvas.width = canvas.clientWidth || viewW;
          canvas.height = canvas.clientHeight || viewH;
        }

        const ctx = canvas.getContext('2d');
        const data = JSON.parse(JSON.stringify(chart.config.data));
        const options = copyOpts(chart.config.options);
        options.maintainAspectRatio = false;

        if (isMobile()) {
          options.plugins = options.plugins || {};
          options.plugins.legend = {
            position: 'left',
            labels: {
              color: themeTextColor(),
              font: { size: 14 },
              padding: 8,
              boxWidth: 14,
              usePointStyle: true,
              pointStyle: 'circle',
            },
          };
        }

        chartModalState[chartId].modalInstance = new Chart(ctx, {
          type: chart.config.type,
          data: data,
          options: options,
          plugins: (chart.config.plugins || []).slice()
        });

        if (isMobile()) setupMobileChart(chartId, modal, canvas);
      });
    }

    function closeModal(modalId, event) {
      if (event) event.stopPropagation();

      const modal = document.getElementById(modalId);
      if (!modal) return;

      const chartId = modalId.replace('Modal', '');

      if (chartModalState[chartId].modalInstance) {
        chartModalState[chartId].modalInstance.destroy();
        chartModalState[chartId].modalInstance = null;
      }

      if (modal._orientCleanup) {
        modal._orientCleanup();
        delete modal._orientCleanup;
      }

      modal.classList.add('hidden');
      document.body.style.overflow = 'auto';
      requestAnimationFrame(function() {
        [methodChart, monthlyChart, patrimonyChart].forEach(function(c) {
          if (c) c.update('none');
        });
      });
    }
    let expenses = [];
    let incomes = [];
    let methodChart = null;
    let monthlyChart = null;
    let patrimonyChart = null;

    let currentPeriod = "12m"; // Default period for analytics
    let futurePeriod = "6m"; // Default period for future projections
    let detailedView = { methodChart: false, monthlyChart: false };
    let listPeriod = "all"; // Default period for expenses/incomes lists
    let periodLoading = false;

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
      const expensesEl = document.getElementById("expenses-total");
      const incomesEl = document.getElementById("incomes-total");
      const balanceEl = document.getElementById("balance-total");
      const originals = {
        expenses: expensesEl ? expensesEl.textContent : null,
        incomes: incomesEl ? incomesEl.textContent : null,
        balance: balanceEl ? balanceEl.textContent : null,
      };
      if (expensesEl) expensesEl.textContent = "Projetando...";
      if (incomesEl) incomesEl.textContent = "Projetando...";
      if (balanceEl) balanceEl.textContent = "Projetando...";

      try {
        const res = await apiRequest(
          `/treasury/analytics/future?period=${futurePeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar projeções");
        }
        const data = await res.json();

        if (expensesEl) expensesEl.textContent = formatCurrency(data.expenses_total);
        if (incomesEl) incomesEl.textContent = formatCurrency(data.incomes_total);
        if (balanceEl) {
          balanceEl.textContent = formatCurrency(data.balance);
          balanceEl.style.color = colorBalance(data.balance);
          const card = balanceEl.closest('.summary-card');
          if (card) card.style.borderLeftColor = colorBalance(data.balance);
          if (card) card.style.setProperty("--summary-border-color", colorBalance(data.balance));
        }
      } catch (err) {
        console.error("Erro ao renderizar projeções futuras:", err);
        if (expensesEl) expensesEl.textContent = originals.expenses || "R$ 0,00";
        if (incomesEl) incomesEl.textContent = originals.incomes || "R$ 0,00";
        if (balanceEl) balanceEl.textContent = originals.balance || "R$ 0,00";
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

    function setPeriodLoading(isLoading) {
      periodLoading = isLoading;
      document.querySelectorAll(
        "#analytics-tab .period-selector-grid .tab-btn, .future-btn"
      ).forEach((btn) => {
        btn.classList.toggle("loading", isLoading);
        btn.disabled = isLoading;
      });
    }

    /**
     * Define o período de análise de projeções futuras e atualiza a UI.
     * Agora os dados futuros são exibidos nos próprios cards de resumo
     * do topo, com estilo visual alterado para indicar projeção.
     * @param {string} period - "1m", "3m", "6m", "12m"
     */
    async function setFuturePeriod(period) {
      if (periodLoading) return;
      setPeriodLoading(true);
      futurePeriod = period;
      updateSummaryCardStyle(true);
      clearAnalyticsButtonStyles();
      updateFutureButtonStyles();
      updateFuturePeriodLabels();
      try {
        await renderFutureCards();
        await loadMonthlyChartFuture(period);
        await loadMethodChartFuture(period);
      } finally {
        setPeriodLoading(false);
      }
    }

    /**
     * Define o período de análise para os gráficos e atualiza a UI.
     * Atualiza currentPeriod, reestiliza os botões, atualiza os labels do header
     * e recarrega o resumo + gráficos (método, mensal).
     * @param {string} period - "1m", "3m", "6m", "12m"
     */
    async function setPeriod(period) {
      if (periodLoading) return;
      setPeriodLoading(true);
      currentPeriod = period;
      updateSummaryCardStyle(false);
      clearFutureButtonStyles();
      updateAnalyticsButtonStyles();
      updateAnalyticsPeriodLabels();
      try {
        await loadAnalytics();
      } finally {
        setPeriodLoading(false);
      }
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
      const expensesEl = document.getElementById("expenses-total");
      const incomesEl = document.getElementById("incomes-total");
      const balanceEl = document.getElementById("balance-total");
      const originals = {
        expenses: expensesEl ? expensesEl.textContent : null,
        incomes: incomesEl ? incomesEl.textContent : null,
        balance: balanceEl ? balanceEl.textContent : null,
      };
      if (expensesEl) expensesEl.textContent = "Carregando...";
      if (incomesEl) incomesEl.textContent = "Carregando...";
      if (balanceEl) balanceEl.textContent = "Carregando...";
      try {
        const res = await apiRequest(
          `/treasury/analytics/summary?period=${currentPeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar resumo");
        }
        const data = await res.json();
        if (expensesEl) expensesEl.textContent = formatCurrency(data.expenses_total);
        if (incomesEl) incomesEl.textContent = formatCurrency(data.incomes_total);
        if (balanceEl) {
          balanceEl.textContent = formatCurrency(data.balance);
          balanceEl.style.color = colorBalance(data.balance);
          const card = balanceEl.closest('.summary-card');
          if (card) card.style.borderLeftColor = colorBalance(data.balance);
        }
      } catch (err) {
        console.error("Erro ao carregar resumo:", err);
        if (expensesEl) expensesEl.textContent = originals.expenses || "R$ 0,00";
        if (incomesEl) incomesEl.textContent = originals.incomes || "R$ 0,00";
        if (balanceEl) balanceEl.textContent = originals.balance || "R$ 0,00";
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
      if (numericValue < 0) return resolveCSSVar("--color-negative") || "#ef4444";
      if (numericValue === 0) return resolveCSSVar("--text-secondary") || "#999999";
      return resolveCSSVar("--color-positive") || "#22c55e";
    }

    function resetCanvas(canvasId) {
      const canvas = document.getElementById(canvasId);
      if (!canvas) return null;

      if (window.Chart && typeof Chart.getChart === "function") {
        const existingChart = Chart.getChart(canvas);
        if (existingChart) existingChart.destroy();
      }

      if (canvasId === "methodChart") methodChart = null;
      else if (canvasId === "monthlyChart") monthlyChart = null;
      else if (canvasId === "patrimonyChart") patrimonyChart = null;

      const parent = canvas.parentElement;
      if (parent) {
        canvas.width = parent.clientWidth || 300;
        canvas.height = parent.clientHeight || 150;
      }

      return canvas.getContext("2d");
    }

    // ============================================================
    // SHARED PLUGIN: dataLabels for doughnut charts
    // ============================================================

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

            for (let pos of positions) {
              const distance = Math.abs(finalY - pos.y);
              if (
                distance < textHeight + 5 &&
                Math.abs(x - pos.x) < textWidth + 10
              ) {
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

            const dlColors = isDarkTheme()
              ? { outline: "rgba(0,0,0,0.7)", fill: "#ffffff" }
              : { outline: "rgba(0,0,0,0.9)", fill: "#ffffff" };

            canvasContext.fillStyle = dlColors.outline;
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

            canvasContext.fillStyle = dlColors.fill;
            canvasContext.fillText(label, x, finalY);
          });
        });
      },
    };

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
      document.querySelectorAll(".tab-buttons .tab-btn").forEach(btn => {
        btn.classList.remove("loading");
        btn.disabled = false;
      });
      setPeriod("12m"); // Define período padrão e carrega análises
      updateTabIndicator(); // Inicializa indicador na aba ativa

      // Tab switching
      document.querySelectorAll('[data-tab]').forEach(function(el) {
        el.addEventListener('click', function(e) {
          switchTab(this.getAttribute('data-tab'), e);
        });
      });

      window.addEventListener("resize", function() { updateTabIndicator(); });

      // Expense/Income actions
      document.getElementById('expenses-tab').addEventListener('click', function(e) {
        var btn = e.target.closest('[data-action]');
        if (!btn) return;
        if (btn.getAttribute('data-action') === 'save-expense') saveExpense();
        else if (btn.getAttribute('data-action') === 'clear-expense') clearExpenseForm();
      });
      document.getElementById('incomes-tab').addEventListener('click', function(e) {
        var btn = e.target.closest('[data-action]');
        if (!btn) return;
        if (btn.getAttribute('data-action') === 'save-income') saveIncome();
        else if (btn.getAttribute('data-action') === 'clear-income') clearIncomeForm();
      });

      // Period dropdown toggle
      document.querySelectorAll('[data-toggle-period]').forEach(function(el) {
        el.addEventListener('click', function(e) {
          e.stopPropagation();
          togglePeriodDropdown(this.getAttribute('data-toggle-period'));
        });
      });

      // Period menu items (event delegation on the menus)
      document.getElementById('expenses-period-menu').addEventListener('click', function(e) {
        var item = e.target.closest('[data-period]');
        if (!item) return;
        setListPeriod(item.getAttribute('data-period'), 'expenses');
      });
      document.getElementById('incomes-period-menu').addEventListener('click', function(e) {
        var item = e.target.closest('[data-period]');
        if (!item) return;
        setListPeriod(item.getAttribute('data-period'), 'incomes');
      });

      // Search inputs
      var expensesSearch = document.getElementById('expenses-search');
      if (expensesSearch) expensesSearch.addEventListener('input', renderExpenses);
      var incomesSearch = document.getElementById('incomes-search');
      if (incomesSearch) incomesSearch.addEventListener('input', renderIncomes);

      // Analytics period buttons (only in analytics tab)
      document.querySelectorAll('#analytics-tab button[data-period]').forEach(function(el) {
        el.addEventListener('click', function() {
          setPeriod(this.getAttribute('data-period'));
        });
      });
      document.querySelectorAll('#analytics-tab button[data-future-period]').forEach(function(el) {
        el.addEventListener('click', function() {
          setFuturePeriod(this.getAttribute('data-future-period'));
        });
      });

      // About chart toggles
      document.querySelectorAll('[data-toggle-about]').forEach(function(el) {
        el.addEventListener('click', function() {
          toggleAboutChart(this.getAttribute('data-toggle-about'));
        });
      });

      // Chart modal: open
      document.querySelectorAll('[data-open-chart]').forEach(function(el) {
        el.addEventListener('click', function() {
          openChartModal(this.getAttribute('data-open-chart'));
        });
      });

      // Chart modal: close button
      document.querySelectorAll('[data-close-modal]').forEach(function(el) {
        el.addEventListener('click', function() {
          closeModal(this.getAttribute('data-close-modal'));
        });
      });

      // Chart modal: backdrop click
      document.querySelectorAll('[data-backdrop]').forEach(function(el) {
        el.addEventListener('click', function(e) {
          if (e.target === this) closeModal(this.getAttribute('data-backdrop'), e);
        });
      });

      // Chart toggle detailed
      document.querySelectorAll('[data-toggle-detailed]').forEach(function(el) {
        el.addEventListener('click', function() {
          toggleDetailed(this.getAttribute('data-toggle-detailed'));
        });
      });

      // Chart download
      document.querySelectorAll('[data-download-chart]').forEach(function(el) {
        el.addEventListener('click', function() {
          downloadChart(this.getAttribute('data-download-chart'));
        });
      });

      // Dynamic list actions (edit/delete) via event delegation
      document.getElementById('expenses-list').addEventListener('click', function(e) {
        var btn = e.target.closest('[data-id]');
        if (!btn) return;
        var id = parseInt(btn.getAttribute('data-id'));
        if (btn.classList.contains('cred-edit')) editExpense(id);
        else if (btn.classList.contains('cred-delete')) deleteExpense(id);
      });
      document.getElementById('incomes-list').addEventListener('click', function(e) {
        var btn = e.target.closest('[data-id]');
        if (!btn) return;
        var id = parseInt(btn.getAttribute('data-id'));
        if (btn.classList.contains('cred-edit')) editIncome(id);
        else if (btn.classList.contains('cred-delete')) deleteIncome(id);
      });

      // Expense method change → show/hide conditional fields
      document.getElementById('expense-method').addEventListener('change', updateExpenseFormFields);

      // Mutual exclusion: repeat ↔ installment ↔ pix scheduling
      document.getElementById('expense-repeat-times').addEventListener('input', enforceMutualExclusion);
      document.getElementById('expense-installments').addEventListener('input', enforceMutualExclusion);
      document.getElementById('expense-pix-scheduled').addEventListener('change', enforceMutualExclusion);

      updateExpenseFormFields();
    }

    // ============================================================
    // EXPENSE FORM: conditional fields (installment, pix schedule)
    // ============================================================

    function updateExpenseFormFields() {
      var method = document.getElementById('expense-method').value;
      var installmentGroup = document.getElementById('expense-installment-group');
      var pixRow = document.getElementById('expense-pix-row');

      var showInstallment = (method === 'credit' || method === 'pix');
      installmentGroup.classList.toggle('hidden', !showInstallment);
      if (!showInstallment) {
        document.getElementById('expense-installments').value = '';
        document.getElementById('expense-installments').disabled = true;
      }

      var showPix = (method === 'pix');
      pixRow.classList.toggle('hidden', !showPix);
      if (!showPix) {
        document.getElementById('expense-pix-scheduled').checked = false;
        document.getElementById('expense-pix-scheduled').disabled = true;
        document.getElementById('expense-pix-date').value = '';
        document.getElementById('expense-pix-date').disabled = true;
      }

      if (showInstallment || showPix) enforceMutualExclusion();
    }

    function enforceMutualExclusion() {
      var repeatVal = parseInt(document.getElementById('expense-repeat-times').value) || 0;
      var installmentVal = parseInt(document.getElementById('expense-installments').value) || 0;
      var pixChecked = document.getElementById('expense-pix-scheduled').checked;

      var repeatHas = repeatVal > 0;
      var installmentHas = installmentVal > 0;

      var repeatEl = document.getElementById('expense-repeat-times');
      var installmentEl = document.getElementById('expense-installments');
      var pixCheckEl = document.getElementById('expense-pix-scheduled');
      var pixDateEl = document.getElementById('expense-pix-date');

      var method = document.getElementById('expense-method').value;
      var showInstallment = (method === 'credit' || method === 'pix');
      var showPix = (method === 'pix');

      // Clear pix date when unchecked
      if (!pixChecked) pixDateEl.value = '';

      if (repeatHas) {
        if (showInstallment) { installmentEl.disabled = true; }
        if (showPix) { pixCheckEl.disabled = true; pixDateEl.disabled = true; }
        repeatEl.disabled = false;
      } else if (installmentHas) {
        repeatEl.disabled = true;
        if (showPix) { pixCheckEl.disabled = true; pixDateEl.disabled = true; }
        if (showInstallment) { installmentEl.disabled = false; }
      } else if (pixChecked) {
        repeatEl.disabled = true;
        if (showInstallment) { installmentEl.disabled = true; }
        pixCheckEl.disabled = false;
        pixDateEl.disabled = false;
      } else {
        repeatEl.disabled = false;
        if (showInstallment) { installmentEl.disabled = false; }
        if (showPix) { pixCheckEl.disabled = false; pixDateEl.disabled = true; }
      }
    }

    // Mudar abas
    function updateTabIndicator() {
      var activeBtn = document.querySelector(".tab-buttons .tab-btn.active");
      var container = document.querySelector(".tab-buttons");
      if (!activeBtn || !container) return;
      container.style.setProperty("--indicator-left", activeBtn.offsetLeft + "px");
      container.style.setProperty("--indicator-width", activeBtn.offsetWidth + "px");
    }

    function switchTab(tabName, event) {
      document
        .querySelectorAll(".tab-content")
        .forEach((el) => el.classList.remove("active"));
      document
        .querySelectorAll(".tab-btn")
        .forEach((el) => el.classList.remove("active"));
      document.getElementById(tabName + "-tab").classList.add("active");

      const tabButton = Array.from(document.querySelectorAll(".tab-buttons .tab-btn")).find((button) => {
        return button.getAttribute("data-tab") === tabName;
      });

      if (tabButton) {
        tabButton.classList.add("active");
      } else if (event && event.target.classList.contains("tab-btn")) {
        event.target.classList.add("active");
      }

      updateTabIndicator();

      if (tabName === "analytics") {
        setTimeout(function() {
          [methodChart, monthlyChart, patrimonyChart].forEach(function(c) {
            if (!c) return;
            var p = c.canvas.parentElement;
            if (p) { c.canvas.width = p.clientWidth; c.canvas.height = p.clientHeight; }
            c.resize();
          });
        }, 100);
      }
    }

    // Despesas
    async function loadExpenses() {
      const loadingEl = document.getElementById('expenses-loading');
      if (loadingEl) loadingEl.style.display = '';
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
        if (loadingEl) loadingEl.remove();
        renderExpenses();
      } catch (err) {
        if (loadingEl) { loadingEl.textContent = 'Erro ao carregar despesas.'; loadingEl.style.color = 'var(--flower-rose)'; }
        console.error("Erro ao carregar despesas:", err);
      }
    }

    function renderExpenses() {
      const list = document.getElementById("expenses-list");
      if (expenses.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><p>Nenhuma despesa registrada</p></div>';
        return;
      }

      const expanded = expenses;
      
      let filtered = filterByPeriod(expanded, listPeriod);
      const sq = (document.getElementById("expenses-search")?.value || "").toLowerCase().trim();
      if (sq) {
        let nameFiltered = filtered.filter(e => e.name.toLowerCase().includes(sq));
        filtered = nameFiltered.length > 0 ? nameFiltered : filtered.filter(e => getMethodLabel(e.method).toLowerCase().includes(sq) || (e.notes || "").toLowerCase().includes(sq));
      }

      if (filtered.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><p>Nenhuma despesa encontrada no período selecionado</p></div>';
        return;
      }
      
      filtered.sort((a, b) => new Date(b.date) - new Date(a.date));

      function installmentDisplayName(exp) {
        if (exp.repeat_times > 1 && (exp.method === 'credit' || exp.method === 'pix')) {
          return 'Parcela ' + exp.installment_number + ' de ' + exp.name;
        }
        return exp.name;
      }

      list.innerHTML = filtered
        .map(
          (exp) => {
            const isProjection = exp.is_projection;
            const isVirtual = exp.is_virtual;
            const projectionClass = isProjection ? 'installment-projection' : '';
            const projectionBadge = isProjection ? ' <span class="projection-badge">(projeção)</span>' : '';
            const displayName = installmentDisplayName(exp);

            return `
      <div class="item-card expense-card ${projectionClass}">
        <div class="item-info">
          <h4>${displayName}${exp.repeat_times > 1 ? ` <span class="installment-badge">${exp.installment_number}/${exp.repeat_times}</span>` : ""}${projectionBadge}</h4>
          <p class="item-detail">📅 ${formatDate(exp.date)}${isProjection ? ' <span class="future-label">(futuro)</span>' : ''}</p>
          <p class="item-detail">💳 ${getMethodLabel(exp.method)}</p>
          ${exp.notes ? `<p class="item-detail item-notes">📝 ${exp.notes}</p>` : exp.installment_number === 1 && exp.series_total > 1 ? `<p class="item-detail item-notes series-warning">⚠️ Mãe de ${exp.series_total} — apagar esta remove as futuras</p>` : ""}
        </div>
        <div class="item-controls">
          <div class="item-value expense-value">${formatCurrency(exp.value)}</div>
          <div class="item-actions">
            ${!isVirtual ? `<button class="btn-icon cred-edit" data-id="${exp.real_id}">✏️</button>` : ''}
            ${!isVirtual ? `<button class="btn-icon cred-delete" data-id="${exp.real_id}">🗑️</button>` : ''}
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
      document.getElementById("expense-installments").value = "";
      document.getElementById("expense-pix-scheduled").checked = false;
      document.getElementById("expense-pix-date").value = "";
      editingExpenseId = null;
      document.querySelector("#expenses-tab .btn-primary").textContent =
        "Registrar Despesa";
      updateExpenseFormFields();
    }

    async function saveExpense() {
      var name = document.getElementById("expense-name").value.trim();
      var value = parseFloat(document.getElementById("expense-value").value);
      var date = document.getElementById("expense-date").value;
      var method = document.getElementById("expense-method").value;
      var notes = document.getElementById("expense-notes").value.trim();

      var installmentVal = parseInt(document.getElementById("expense-installments").value) || 0;
      var repeatVal = parseInt(document.getElementById("expense-repeat-times").value) || 0;
      var pixChecked = document.getElementById("expense-pix-scheduled").checked;
      var pixDate = document.getElementById("expense-pix-date").value;

      // Determine repeat_times: parcelar takes priority over repeat
      var repeatTimes = repeatVal > 0 ? repeatVal : (installmentVal > 0 ? installmentVal : 1);
      // If installment, divide value
      if (installmentVal > 0 && (method === 'credit' || method === 'pix')) {
        value = value / installmentVal;
      }
      // If pix scheduled, use scheduled date
      if (pixChecked && pixDate) {
        date = pixDate;
      }

      if (!name || !value || !date || value <= 0) {
        alert("Preencha todos os campos obrigatórios");
        return;
      }
      if (repeatTimes > 48) {
        alert("Máximo de 48 parcelas");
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
      const loadingEl = document.getElementById('incomes-loading');
      if (loadingEl) loadingEl.style.display = '';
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
        if (loadingEl) loadingEl.remove();
        renderIncomes();
      } catch (err) {
        if (loadingEl) { loadingEl.textContent = 'Erro ao carregar receitas.'; loadingEl.style.color = 'var(--flower-rose)'; }
        console.error("Erro ao carregar receitas:", err);
      }
    }

    function renderIncomes() {
      const list = document.getElementById("incomes-list");
      if (incomes.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><p>Nenhuma receita registrada</p></div>';
        return;
      }

      const expanded = incomes;
      
      let filtered = filterByPeriod(expanded, listPeriod);
      const sq = (document.getElementById("incomes-search")?.value || "").toLowerCase().trim();
      if (sq) filtered = filtered.filter(e => e.name.toLowerCase().includes(sq) || (e.notes || "").toLowerCase().includes(sq));

      if (filtered.length === 0) {
        list.innerHTML =
          '<div class="empty-state"><p>Nenhuma receita encontrada no período selecionado</p></div>';
        return;
      }
      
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
          <p class="item-detail">📅 ${formatDate(inc.date)}${isProjection ? ' <span class="future-label">(futuro)</span>' : ''}</p>
          ${inc.notes ? `<p class="item-detail item-notes">📝 ${inc.notes}</p>` : inc.installment_number === 1 && inc.series_total > 1 ? `<p class="item-detail item-notes series-warning">⚠️ Mãe de ${inc.series_total} — apagar esta remove as futuras</p>` : ""}
        </div>
        <div class="item-controls">
          <div class="item-value income-value">${formatCurrency(inc.value)}</div>
          <div class="item-actions">
            ${!isVirtual ? `<button class="btn-icon cred-edit" data-id="${inc.real_id}">✏️</button>` : ''}
            ${!isVirtual ? `<button class="btn-icon cred-delete" data-id="${inc.real_id}">🗑️</button>` : ''}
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
      if (repeatTimes > 48) {
        alert("Máximo de 48 parcelas");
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
      } catch (err) {
        alert("Erro ao deletar receita: " + err.message);
      }
    }

    function setChartLoading(chartId, isLoading) {
      const spinner = document.getElementById(chartId + "-loading");
      if (spinner) spinner.style.display = isLoading ? "flex" : "none";
      const actions = document.getElementById(chartId + "-actions");
      if (actions) {
        actions.querySelectorAll(".btn-primary").forEach(btn => {
          btn.disabled = isLoading;
          btn.classList.toggle("loading", isLoading);
        });
      }
    }

    function toggleDetailed(chartId) {
      detailedView[chartId] = !detailedView[chartId];
      const btn = document.getElementById("btn-detailed-" + chartId);
      if (btn) btn.textContent = detailedView[chartId] ? "Menos detalhes" : "Especificar mais";
      if (chartId === "methodChart") loadMethodChart();
      else if (chartId === "monthlyChart") loadMonthlyChart();
    }

    function shadeColor(color, amount) {
      const hex = color.replace("#", "");
      const num = parseInt(hex, 16);
      const r = Math.min(255, Math.max(0, (num >> 16) + amount));
      const g = Math.min(255, Math.max(0, ((num >> 8) & 0x00FF) + amount));
      const b = Math.min(255, Math.max(0, (num & 0x0000FF) + amount));
      return "#" + ((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1);
    }

    function getMethodLegendConfig() {
      if (window.innerWidth < 640) {
        return {
          position: "left",
          labels: {
            color: themeTextColor(),
  font: { size: 14 },
                padding: 8,
                boxWidth: 14,
            usePointStyle: true,
            pointStyle: "circle",
          },
        };
      }
      return {
        position: "left",
        labels: {
          color: themeTextColor(),
          font: { size: 16, weight: "bold" },
          padding: 20,
          usePointStyle: true,
          pointStyle: "circle",
        },
      };
    }

    function updateMethodChart(labels, values, itemColors) {
      if (methodChart) {
        methodChart.destroy();
        methodChart = null;
      }
      chartRegistry.methodChart = null;
      const ctx = resetCanvas("methodChart");
      if (!ctx) return;
      methodChart = new Chart(ctx, {
        type: "doughnut",
        data: {
          labels: labels,
          datasets: [
            {
              data: values,
              backgroundColor: itemColors || [
                cssVar("--flower-pink") || "#ff54a9",
                cssVar("--flower-yellow") || "#FFD700",
                cssVar("--flower-purple") || "#9966CC",
                cssVar("--flower-peach") || "#fd6b36",
                cssVar("--grass-green") || "#5FDD4D",
                cssVar("--flower-rose") || "#fd0389",
              ],
              borderColor: "#fff",
              borderWidth: 2,
              hoverOffset: 45,
            },
          ],
        },
        options: {
          maintainAspectRatio: false,
          plugins: {
            legend: getMethodLegendConfig(),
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
      chartRegistry.methodChart = methodChart;
    }

    async function loadMethodChart() {
      setChartLoading("methodChart", true);
      try {
        const url = detailedView.methodChart
          ? `/treasury/analytics/by-method?period=${currentPeriod}&detailed=true`
          : `/treasury/analytics/by-method?period=${currentPeriod}`;
        const res = await apiRequest(url);
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico");
        }
        const data = await res.json();
        const empty = document.getElementById("methodChart-empty-msg");
        if (data && Object.keys(data).length > 0) {
          if (detailedView.methodChart) {
            const labels = [];
            const values = [];
            const colors = [];
            const colorMap = {
              credit: cssVar("--flower-pink") || "#ff54a9",
              cash: cssVar("--flower-yellow") || "#FFD700",
              transfer: cssVar("--flower-purple") || "#9966CC",
              debit: cssVar("--flower-peach") || "#fd6b36",
              pix: cssVar("--grass-green") || "#5FDD4D",
              bill: cssVar("--flower-rose") || "#fd0389",
            };
            let shade = 0;
            for (const [method, info] of Object.entries(data)) {
              const baseColor = colorMap[method] || "#888";
              info.items.forEach((item) => {
                labels.push(getMethodLabel(method) + " - " + item.name);
                values.push(item.value);
                colors.push(shadeColor(baseColor, shade));
                shade += 15;
              });
            }
            updateMethodChart(labels, values, colors);
          } else {
            const labels = Object.keys(data).map(getMethodLabel);
            const values = Object.values(data);
            updateMethodChart(labels, values);
          }
          if (empty) empty.classList.add("hidden");
        } else {
          if (empty) empty.classList.remove("hidden");
        }
        setChartLoading("methodChart", false);
      } catch (err) {
        console.error("Erro ao carregar gráfico de métodos:", err);
        setChartLoading("methodChart", false);
      }
    }

    async function loadMethodChartFuture() {
      setChartLoading("methodChart", true);
      try {
        const res = await apiRequest(
          `/treasury/analytics/by-method-future?period=${futurePeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar projeção por método");
        }
        const data = await res.json();
        const empty = document.getElementById("methodChart-empty-msg");
        if (data && Object.keys(data).length > 0) {
          const labels = Object.keys(data).map(getMethodLabel);
          const values = Object.values(data);
          updateMethodChart(labels, values);
          if (empty) empty.classList.add("hidden");
        } else {
          if (empty) empty.classList.remove("hidden");
        }
        setChartLoading("methodChart", false);
      } catch (err) {
        console.error("Erro ao carregar projeção por método:", err);
        setChartLoading("methodChart", false);
      }
    }

    async function downloadChart(chartName) {
      var chart_to_download = chartRegistry[chartName];
      if (!chart_to_download) return;
      // Exporta o gráfico como data URL
      const chartDataUrl = chart_to_download.toBase64Image();

      // Cria uma Image a partir do data URL do chart
      const chartImg = new Image();
      chartImg.src = chartDataUrl;
      await new Promise(resolve => { chartImg.onload = resolve; });

      const offscreen = document.createElement('canvas');
      offscreen.width = chartImg.width;
      offscreen.height = chartImg.height;
      const ctx = offscreen.getContext('2d');
      ctx.fillStyle = themeCanvasBg();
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
    function updateMonthlyChartDetailed(labels, datasets, totals) {
      if (monthlyChart) {
        monthlyChart.destroy();
        monthlyChart = null;
      }
      const ctx = resetCanvas("monthlyChart");
      if (!ctx) return;
      monthlyChart = new Chart(ctx, {
        type: "bar",
        data: { labels, datasets },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: "x" },
          plugins: {
            customCanvasBackgroundColor: { color: themeCanvasBg() },
            legend: { display: true, labels: { color: themeTextColor(), font: { size: 12 } } },
            tooltip: {
              callbacks: {
                title: function(items) { return items[0].label; },
                label: function(ctx) {
                  const dsLabel = ctx.dataset.label || "";
                  const val = ctx.parsed.y;
                  if (val === 0) return null;
                  return dsLabel + ": " + formatCurrency(val);
                },
                afterBody: function(items) {
                  const idx = items[0].dataIndex;
                  const totalExp = totals[idx].expenses;
                  const totalInc = totals[idx].incomes;
                  const bal = totals[idx].balance;
                  return "---\nDespesas: " + formatCurrency(totalExp) + "\nReceitas: " + formatCurrency(totalInc) + "\nSaldo: " + formatCurrency(bal);
                },
              },
            },
          },
          scales: {
            x: { stacked: true, grid: { color: themeGridColor() }, ticks: { color: themeTextColor() } },
            y: { stacked: true, beginAtZero: true, grid: { color: themeGridColor() }, ticks: { color: themeTextColor(), callback: function(v) { return "R$ " + v.toLocaleString("pt-BR"); } } },
          },
        },
      });
      chartRegistry.monthlyChart = monthlyChart;
    }

    function updateMonthlyChart(labels, expenses, incomes, balance) {
      if (monthlyChart) {
        monthlyChart.destroy();
        monthlyChart = null;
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
              data: expenses,
              backgroundColor: "#ef4444",
              borderColor: "#ef4444",
              borderWidth: 1,
            },
            {
              label: "Receitas",
              data: incomes,
              backgroundColor: "#eab308",
              borderColor: "#eab308",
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
          maintainAspectRatio: false,
          plugins: {
            customCanvasBackgroundColor: {
              color: themeCanvasBg(),
            },
            legend: {
              display: true,
              labels: {
                boxWidth: 40,
                boxHeight: 20,
                usePointStyle: true,
                color: themeTextColor(),
                font: { size: 12 },
                generateLabels: function(chart) {
                  return chart.data.datasets.map(function(ds, i) {
                    if (ds.label === "Saldo") {
                      return {
                        text: ds.label,
                        fillStyle: resolveCSSVar("--color-negative") || "#ef4444",
                        pointStyle: saldoLegendPoint(),
                        hidden: !chart.isDatasetVisible(i),
                        datasetIndex: i,
                        strokeStyle: "transparent",
                        lineWidth: 0,
                      };
                    }
                    return {
                      text: ds.label,
                      fillStyle: Array.isArray(ds.backgroundColor) ? ds.backgroundColor[0] : ds.backgroundColor,
                      pointStyle: "rect",
                      hidden: !chart.isDatasetVisible(i),
                      datasetIndex: i,
                      strokeStyle: Array.isArray(ds.borderColor) ? ds.borderColor[0] : ds.borderColor,
                      lineWidth: ds.borderWidth || 0,
                    };
                  });
                },
              },
            },
          },
          scales: {
            x: {
              grid: {
                color: themeGridColor(),
              },
              ticks: {
                color: themeTextColor(),
              },
            },
            y: {
              beginAtZero: true,
              grid: {
                color: themeGridColor(),
              },
              ticks: {
                color: themeTextColor(),
                callback: function (value) {
                    return "R$ " + value.toLocaleString("pt-BR");
                  },
                },
              },
            },
          },
        });
        chartRegistry.monthlyChart = monthlyChart;
      }
    

    function parseMonths(monthsData) {
      const months = Object.keys(monthsData).sort();
      const labels = months.map((m) => {
        const [year, month] = m.split("-");
        return new Date(year, parseInt(month) - 1).toLocaleDateString(
          "pt-BR",
          { month: "short", year: "2-digit" },
        );
      });
      const expenses = months.map((m) => monthsData[m].expenses);
      const incomes = months.map((m) => monthsData[m].incomes);
      const balance = months.map((m) => monthsData[m].balance);
      return { labels, expenses, incomes, balance };
    }

    function parseMonthsDetailed(monthsData) {
      const months = Object.keys(monthsData).sort();
      const labels = months.map((m) => {
        const [year, month] = m.split("-");
        return new Date(year, parseInt(month) - 1).toLocaleDateString("pt-BR", { month: "short", year: "2-digit" });
      });

      const allExpItems = [];
      months.forEach(m => (monthsData[m].expense_items || []).forEach(i => allExpItems.push(i.name)));
      const allIncItems = [];
      months.forEach(m => (monthsData[m].income_items || []).forEach(i => allIncItems.push(i.name)));
      const expItemNames = [...new Set(allExpItems)];
      const incItemNames = [...new Set(allIncItems)];

      const colorPool = ["#ef4444","#f87171","#fca5a5","#dc2626","#b91c1c","#eab308","#facc15","#fde047","#ca8a04","#a16207"];
      const incColorPool = ["#22c55e","#4ade80","#86efac","#16a34a","#15803d"];

      const datasets = [];
      expItemNames.forEach((name, i) => {
        datasets.push({
          label: name,
          data: months.map(m => {
            const item = (monthsData[m].expense_items || []).find(x => x.name === name);
            return item ? item.value : 0;
          }),
          backgroundColor: colorPool[i % colorPool.length],
          borderColor: colorPool[i % colorPool.length],
          borderWidth: 1,
          stack: "expenses",
        });
      });
      incItemNames.forEach((name, i) => {
        datasets.push({
          label: name,
          data: months.map(m => {
            const item = (monthsData[m].income_items || []).find(x => x.name === name);
            return item ? item.value : 0;
          }),
          backgroundColor: incColorPool[i % incColorPool.length],
          borderColor: incColorPool[i % incColorPool.length],
          borderWidth: 1,
          stack: "incomes",
        });
      });

      const totals = months.map(m => ({
        expenses: monthsData[m].expenses,
        incomes: monthsData[m].incomes,
        balance: monthsData[m].balance,
      }));

      return { labels, datasets, totals };
    }

    async function loadMonthlyChart() {
      setChartLoading("monthlyChart", true);
      try {
        const url = detailedView.monthlyChart
          ? `/treasury/analytics/monthly?period=${currentPeriod}&detailed=true`
          : `/treasury/analytics/monthly?period=${currentPeriod}`;
        const res = await apiRequest(url);
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico mensal");
        }
        const data = await res.json();
        if (data && Object.keys(data).length > 0) {
          if (detailedView.monthlyChart) {
            const { labels, datasets, totals } = parseMonthsDetailed(data);
            updateMonthlyChartDetailed(labels, datasets, totals);
          } else {
            const { labels, expenses, incomes, balance } = parseMonths(data);
            updateMonthlyChart(labels, expenses, incomes, balance);
          }
        }
        setChartLoading("monthlyChart", false);
      } catch (err) {
        console.error("Erro ao carregar gráfico mensal:", err);
        setChartLoading("monthlyChart", false);
      }
    }

    async function loadMonthlyChartFuture() {
      setChartLoading("monthlyChart", true);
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
          const { labels, expenses, incomes, balance } = parseMonths(monthsData);
          updateMonthlyChart(labels, expenses, incomes, balance);
        }
        setChartLoading("monthlyChart", false);
      } catch (err) {
        console.error("Erro ao carregar projeção mensal:", err);
        setChartLoading("monthlyChart", false);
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
      updateSummaryCardStyle(false);
      clearFutureButtonStyles();
      await loadAnalytics();
      updateAnalyticsButtonStyles();
      updateAnalyticsPeriodLabels();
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
        document.getElementById("expense-repeat-times").value = "1";
        document.getElementById("expense-installments").value = "";
        document.getElementById("expense-pix-scheduled").checked = false;
        document.getElementById("expense-pix-date").value = "";
        var rt = exp.repeat_times || 1;
        if (rt > 1 && (exp.method === 'credit' || exp.method === 'pix')) {
          document.getElementById("expense-installments").value = rt;
        } else {
          document.getElementById("expense-repeat-times").value = rt;
        }
        document.querySelector("#expenses-tab .btn-primary").textContent =
          "Atualizar Despesa";
        window.scrollTo({ top: 0, behavior: "smooth" });
        updateExpenseFormFields();
        enforceMutualExclusion();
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
      setChartLoading("patrimonyChart", true);

      try {
        const res = await apiRequest(
          `/treasury/analytics/patrimony`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar gráfico de patrimônio");
        }
        const data = await res.json();
        setChartLoading("patrimonyChart", false);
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
                  label: "Saldo acumulado",
                  data: projAccum,
                  borderCapStyle: "square",
                  backgroundColor: (isDarkTheme() ? "rgba(0, 195, 255, 0.15)" : "rgba(0, 195, 255, 0.3)"),
                  borderColor: "#00c3ffff",
                  pointStyle: "rectRot",
                  pointBackgroundColor: "#00c3ffff",
                  borderWidth: 2,
                  borderDash: [5, 5],
                  tension: 0.4,
                  fill: "-1",
                  spanGaps: true,
                },
              ],
            },
            options: {
              maintainAspectRatio: false,
              plugins: {
                customCanvasBackgroundColor: {
                  color: themeCanvasBg(),
                },
                legend: {
                  display: true,
                  labels: {
                    color: themeTextColor(),
                    font: { size: 12 },
                  },
                },
              },
              scales: {
                x: {
                  grid: {
                    color: themeGridColor(),
                  },
                  ticks: {
                    color: themeTextColor(),
                  },
                },
                y: {
                  beginAtZero: true,
                  grid: {
                    color: themeGridColor(),
                  },
                  ticks: {
                    color: themeTextColor(),
                    callback: function (value) {
                      return "R$ " + value.toLocaleString("pt-BR");
                    },
                  },
                },
              },
            },
          });
          chartRegistry.patrimonyChart = patrimonyChart;
        }
      } catch (err) {
        console.error("Erro ao carregar gráfico de patrimônio:", err);
        setChartLoading("patrimonyChart", false);
      }
    }

    // Inicializar
    init();

    function toggleAboutChart(chartId) {
      document.getElementById(chartId).classList.toggle("show");
    }

