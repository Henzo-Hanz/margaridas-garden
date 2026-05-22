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
    
  
  const listEl = document.getElementById('credentials-list');
  const emptyMsg = document.getElementById('empty-msg');
  const modal = document.getElementById('modal-form');
  const form = document.getElementById('credential-form');

  function renderCredentials(creds) {
    listEl.querySelectorAll('.credential-card').forEach(c => c.remove());
    emptyMsg.classList.toggle('hidden', creds.length > 0);

    creds.forEach(c => {
      const card = document.createElement('div');
      card.className = 'credential-card';
      card.innerHTML = `
        <div class="credential-info">
          <h3>${escapeHtml(c.service_name)}</h3>
          ${c.username ? `<span class="username">${escapeHtml(c.username)}</span>` : ''}
          <div><code class="pwd-display">${c.password}</code> <button class="btn-small btn-show-pwd" data-id="${c.id}">Ver</button></div>
          <div><span class="username">Notas adicionais: <br/> ${c.notes} </span></div>
          </div>
        <div class="credential-actions">
          <button class="btn-small btn-edit" data-id="${c.id}">Editar</button>
          <button class="btn-small btn-delete" data-id="${c.id}">Excluir</button>
        </div>
      `;
      listEl.appendChild(card);
    });

    listEl.querySelectorAll('.btn-edit').forEach(btn => {
      btn.onclick = () => openEditModal(parseInt(btn.dataset.id));
    });
    listEl.querySelectorAll('.btn-delete').forEach(btn => {
      btn.onclick = () => deleteCred(parseInt(btn.dataset.id));
    });
    listEl.querySelectorAll('.btn-show-pwd').forEach(btn => {
      btn.onclick = () => togglePassword(btn);
    });
  }

  function escapeHtml(s) {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  async function togglePassword(btn) {
    const card = btn.closest('.credential-card');
    const pwdEl = card.querySelector('.pwd-display');
    if (pwdEl.textContent === '••••••••') {
      try {
        const res = await apiRequest(`/passwords/${btn.dataset.id}/reveal`);
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || 'Erro ao carregar senha');
        }
        const data = await res.json();
        pwdEl.textContent = data.password;
        btn.textContent = 'Ocultar';
      } catch (e) {
        alert(e.message);
      }
    } else {
      pwdEl.textContent = '••••••••';
      btn.textContent = 'Ver';
    }
  }

  async function loadCredentials() {
    try {
      const creds = await listCredentials(false);
      renderCredentials(creds);
    } catch (e) {
      console.error(e);
    }
  }

  function openAddModal() {
    document.getElementById('modal-title').textContent = 'Nova Senha';
    document.getElementById('credential-id').value = '';
    form.reset();
    modal.classList.remove('hidden');
  }

  async function openEditModal(id) {
    try {
      const res = await apiRequest(`/passwords/${id}`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao carregar credencial');
      }
      const c = await res.json();
      document.getElementById('modal-title').textContent = 'Editar Senha';
      document.getElementById('credential-id').value = c.id;
      document.getElementById('service_name').value = c.service_name;
      document.getElementById('username').value = c.username || '';
      document.getElementById('password').value = c.password;
      document.getElementById('notes').value = c.notes || '';
      modal.classList.remove('hidden');
    } catch (e) {
      alert(e.message);
    }
  }

  function closeModal() {
    modal.classList.add('hidden');
  }

  async function deleteCred(id) {
    if (!confirm('Excluir esta senha?')) return;
    try {
      await deleteCredential(id);
      loadCredentials();
    } catch (e) {
      alert(e.message);
    }
  }

  form.onsubmit = async (e) => {
    e.preventDefault();
    const id = document.getElementById('credential-id').value;
    const data = {
      service_name: document.getElementById('service_name').value,
      username: document.getElementById('username').value || null,
      password: document.getElementById('password').value,
      notes: document.getElementById('notes').value || null,
    };
    try {
      if (id) {
        await updateCredential(parseInt(id), data);
      } else {
        await createCredential(data);
      }
      closeModal();
      loadCredentials();
    } catch (e) {
      alert(e.message);
    }
  };

  document.getElementById('btn-add').onclick = openAddModal;
  document.getElementById('btn-cancel').onclick = closeModal;

  loadCredentials();