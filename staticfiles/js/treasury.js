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
    let balance = [];
    let methodChart = null;
    let monthlyChart = null;
    let patrimonyChart = null;
    let currentPeriod = "12m"; // Default period for analytics
    let listPeriod = "all"; // Default period for list views (expenses/incomes)
    let editingExpenseId = null;
    let editingIncomeId = null;
    let balance_colors = "";

    // Função para formatar moeda
    function formatCurrency(value) {
      return new Intl.NumberFormat("pt-BR", {
        style: "currency",
        currency: "BRL",
      }).format(value);
    }

    // Função para formatar data
    function formatDate(dateString) {
      // Parsear como UTC explicitamente para evitar shift de fuso horário
      const date = normalizeDate(dateString);
      return date.toLocaleDateString("pt-BR", { timeZone: "UTC" });
    }

    // Função para obter data atual no formato YYYY-MM-DD
    function getTodayDate() {
      const today = new Date();
      const year = today.getFullYear();
      const month = String(today.getMonth() + 1).padStart(2, "0");
      const day = String(today.getDate()).padStart(2, "0");
      return `${year}-${month}-${day}`;
    }

    // ============================================================
    // SISTEMA DE PARCELAS SOB DEMANDA
    // ============================================================
    // Quando uma transação tem repeat_times > 1, ela representa
    // uma série de parcelas. Apenas a parcela 1 é armazenada.
    // As demais são geradas dinamicamente quando a data chega.
    // Projeções futuras são visuais (is_projection=true para os UI).
    // ============================================================
    
    /**
     * Retorna a data de hoje normalizada (hora zerada) para comparação consistente
     */
    function getTodayAsDate() {
      const d = new Date();
      d.setHours(0, 0, 0, 0);
      return d;
    }

    /**
     * Normaliza uma data para comparação usando UTC (compatível com o backend)
     */
    function normalizeDate(date) {
      if (typeof date === "string") {
        const [year, month, day] = date.slice(0, 10).split("-").map(Number);
        return new Date(Date.UTC(year, month - 1, day));
      }
      const d = new Date(date);
      return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
    }

    /**
     * Gera todas as parcelas (reais + projeções) para um item.
     * @param {Object} item - objeto despesa ou receita
     * @returns {Array} array de itens parcelados com is_projection
     */
    function generateInstallments(item) {
      const installments = [];
      const repeatTimes = item.repeat_times || 1;
      const today = normalizeDate(new Date());

      for (let i = 0; i < repeatTimes; i++) {
        const base = normalizeDate(new Date(item.date));
        const installmentDate = new Date(base);
        installmentDate.setUTCMonth(installmentDate.getUTCMonth() + i);
        
        // Marcar como projeção se a data for > hoje (comparação UTC normalizada)
        const isProjection = installmentDate > today;
        
        // Criar cópia com nova data e número de parcela
        installments.push({
          ...item,
          date: installmentDate.toISOString(),
          dateStr: installmentDate.toISOString().split("T")[0],
          installment_number: i + 1,
          is_projection: isProjection,
        });
      }
      return installments;
    }

    /**
     * Gera APENAS parcelas futuras (projeções) para um item.
     * Usado para expandir a visualização sob demanda.
     * @param {Object} item
     * @returns {Array}
     */
    function generateFutureInstallments(item) {
      const today = getTodayAsDate();
      return generateInstallments(item).filter(installment => {
        const d = new Date(installment.date);
        return d > today && installment.installment_number > 1;
      });
    }

    /**
     * Gera todas as parcelas de um array de itens, retornando
     * um único array unificado (reais e projeções).
     * @param {Array} items
     * @returns {Array}
     */
    function expandInstallments(items) {
      const expanded = [];
      for (const item of items) {
        if ((item.repeat_times || 1) > 1) {
          // Tem parcelas: gerar todas
          const installments = generateInstallments(item);
          for (const inst of installments) {
            expanded.push({
              ...inst,
              // id real para a 1a parcela, id virtual (-parent) para projeções
              real_id: item.id,
            });
          }
        } else {
          // Sem parcelas: retornar como está
          expanded.push({ ...item, is_projection: false, real_id: item.id });
        }
      }
      return expanded;
    }

    /**
     * Separa parcelas em: reais (data <= hoje) e projeções (data > hoje).
     * Útil para analytics e sumários
     * @param {Array} items - com is_projection já resolvido
     * @returns {Object} { real: [], projected: [] }
     */
    function splitRealAndProjected(items) {
      const real = [];
      const projected = [];
      for (const item of items) {
        if (item.is_projection) {
          projected.push(item);
        } else {
          real.push(item);
        }
      }
      return { real, projected };
    }

    // ============================================================
    // FILTRO DE PERÍODO PARA LISTAS (Expenses / Incomes)
    // ============================================================

    /**
     * Retorna a data de inicio do período para filtro de listas (em UTC)
     * @param {string} period - "1m", "3m", "6m", "12m", "all"
     * @returns {Date|null} data de inicio ou null para "all"
     */
    function getPeriodStart(period) {
      if (period === "all") return null;
      const now = new Date();
      const monthMap = { "1m": 0, "3m": 2, "6m": 5, "12m": 11 };
      const backMonths = monthMap[period];
      if (backMonths === undefined) return null;
      // Início = N meses atrás a partir do mês atual
      return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - backMonths, 1));
    }

    /**
     * Retorna a data de fim do período (exclusivo, em UTC)
     * @param {string} period - "1m", "3m", "6m", "12m", "all"
     * @returns {Date|null} data de fim ou null se não houver limite superior
     */
    function getPeriodEnd(period) {
      if (period === "all") return null;
      const now = new Date();
      // Fim = fim do mês atual (inclusivo, mas usando comparação < end)
      return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1));
    }

    /**
     * Filtra itens por período com base na data (evitando shift de timezone)
     * Projeções futuras são filtradas se for selecionado "1m" (apenas mês atual)
     * @param {Array} items - array de itens (expanded com is_projection)
     * @param {string} period - "1m", "3m", "6m", "12m", "all"
     * @returns {Array} itens filtrados
     */
    function filterByPeriod(items, period) {
      if (period === "all") return items;
      const start = getPeriodStart(period);
      if (!start) return items;
      const end = getPeriodEnd(period);
      return items.filter(item => {
        const d = normalizeDate(item.date);
        return d >= start && (end === null || d < end);
      });
    }

    /**
     * Altera o período de visualização das listas
     * @param {string} period - "1m", "3m", "6m", "12m", "all"
     */
    const periodLabelsMap = {
      "all": "Todos",
      "1m": "Mês atual",
      "3m": "3 meses",
      "6m": "6 meses",
      "12m": "12 meses",
    };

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

    // Análises
    async function setPeriod(period) {
      currentPeriod = period;

      // Update button styles
      document.querySelectorAll("#analytics-tab .tab-btn").forEach((btn) => {
        btn.style.background = "#f0f0f0";
        btn.style.color = "var(--text-dark)";
        btn.style.borderColor = "#ddd";
      });

      const periodLabels = {
        "1m": "este mês",
        "3m": "últimos 3 meses",
        "6m": "últimos 6 meses",
        "12m": "últimos 12 meses",
      };

      // Highlight current button
      const btnId = `btn-${period}`;
      const btn = document.getElementById(btnId);
      if (btn) {
        btn.style.background = "#E8F5E9";
        btn.style.borderColor = "var(--grass-green)";
        btn.style.color = "var(--grass-green)";
      }

      // Update labels - HEADER CARDS
      const label = periodLabels[period] || "últimos 6 meses";
      document.querySelectorAll('[id^="header-period-label"]').forEach((el) => {
        el.textContent = `(${label})`;
      });

      // Update labels - ANALYTICS CARDS
      document.querySelectorAll('[id^="analytics-period-label"]').forEach((el) => {
        el.textContent = `(${label})`; // Com parênteses
      });
      const monthlyLabel = document.getElementById("monthly-period-label");
      if (monthlyLabel) monthlyLabel.textContent = label;

      await loadAnalytics();
    }

    async function loadAnalytics() {
      try {
        const res = await apiRequest(
          `/treasury/analytics/summary?period=${currentPeriod}`,
        );
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Erro ao carregar resumo");
        }
        const summary = await res.json();
        if (summary) {
          // Atualizar cards no topo (null-safe)
          const expensesTotalEl = document.getElementById("expenses-total");
          const incomesTotalEl = document.getElementById("incomes-total");
          const balanceTotalEl = document.getElementById("balance-total");

          if (expensesTotalEl) expensesTotalEl.textContent = formatCurrency(summary.expenses_total);
          if (incomesTotalEl) incomesTotalEl.textContent = formatCurrency(summary.incomes_total);
          if (balanceTotalEl) balanceTotalEl.textContent = formatCurrency(summary.balance);

          // Atualizar cards na aba Analytics (null-safe)
          const analyticsExpensesEl = document.getElementById("analytics-expenses-total");
          const analyticsIncomesEl = document.getElementById("analytics-incomes-total");
          const analyticsBalanceEl = document.getElementById("analytics-balance-total");

          if (analyticsExpensesEl) analyticsExpensesEl.textContent = formatCurrency(summary.expenses_total);
          if (analyticsIncomesEl) analyticsIncomesEl.textContent = formatCurrency(summary.incomes_total);
          if (analyticsBalanceEl) analyticsBalanceEl.textContent = formatCurrency(summary.balance);

          // Change balance color - HEADER
          if (balanceTotalEl) {
            balanceTotalEl.style.color = summary.balance < 0 ? "#ff6b6b" : "var(--flower-pink)";
          }

          // Change balance color - ANALYTICS
          if (analyticsBalanceEl) {
            analyticsBalanceEl.style.color = summary.balance < 0 ? "#ff6b6b" : "var(--flower-pink)";
          }
        }

        // Carregar gráficos dentro do mesmo bloco try para que erros de
        // autenticação (401/403 que disparam redirect) não abortem fetches
        // subsequentes com "Failed to fetch"
        await loadMethodChart();
        await loadMonthlyChart();
      } catch (err) {
        console.error("Erro ao carregar analytics:", err);
      }
    }

    function colorBalance(balance) {
      if (balance < 0) {
        return "#ff6b6b"; // Vermelho pastel
      } else if (balance > 0) {
        return "#2ecc71"; // Verde
      } else {
        return "#4a4a4a"; // Cinza escuro para saldo zero
      }
    }

    /**
     * Destrói um Chart.js existente e limpa o canvas para evitar
     * artefatos visuais ou erros de reutilização de canvas após destroy().
     */
    function resetCanvas(canvasId) {
      const canvas = document.getElementById(canvasId);
      if (!canvas) return null;
      const parent = canvas.parentNode;
      const newCanvas = document.createElement("canvas");
      newCanvas.id = canvasId;
      newCanvas.width = canvas.width;
      newCanvas.height = canvas.height;
      newCanvas.style.cssText = canvas.style.cssText;
      parent.replaceChild(newCanvas, canvas);
      return newCanvas;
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

