const listEl = document.getElementById('credentials-list');
const emptyMsg = document.getElementById('empty-msg');
const modal = document.getElementById('modal-form');
const form = document.getElementById('credential-form');
const searchInput = document.getElementById('search-input');

let allCredentials = [];

const SVG_EYE = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';
const SVG_COPY = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
const SVG_COPIED = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
const SVG_EDIT = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>';
const SVG_DELETE = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>';

let passwordChanged = false;
let isSubmitting = false;
let hideTimer = null;

function escapeHtml(s) {
  const div = document.createElement('div');
  div.textContent = s;
  return div.innerHTML;
}

function checkPasswordStrength(password) {
  const errors = [];
  if (password.length < 8) errors.push("minimo 8 caracteres");
  if (!/[A-Z]/.test(password)) errors.push("pelo menos uma letra maiuscula");
  if (!/[a-z]/.test(password)) errors.push("pelo menos uma letra minuscula");
  if (!/[0-9]/.test(password)) errors.push("pelo menos um numero");
  if (!/[!@#$%^&*()_+\-=\[\]{}|;:,.<>?~]/.test(password)) errors.push("pelo menos um caractere especial");
  return errors;
}

function renderCredentials(creds) {
  listEl.querySelectorAll('.credential-card').forEach(c => c.remove());
  emptyMsg.classList.toggle('hidden', creds.length > 0);

  creds.forEach(c => {
    const card = document.createElement('div');
    card.className = 'credential-card';
    card.innerHTML = `
      <div class="credential-body">
        <h3 class="credential-service">${escapeHtml(c.service_name) || "Sem Título"}</h3>
        <span class="credential-user">${c.username ? escapeHtml(c.username) : "Sem usuário"}</span>
      </div>
      ${c.notes ? `<div class="credential-notes">${escapeHtml(c.notes)}</div>` : ''}
      <div class="credential-pwd-row">
        <code class="pwd-display">${escapeHtml(c.password) || '••••••••'}</code>
      </div>
      <div class="credential-actions">
        <button class="btn-small btn-edit cred-edit" data-cred-id="${c.id}">${SVG_EDIT} Editar</button>
        <button class="btn-small btn-delete cred-delete" data-cred-id="${c.id}">${SVG_DELETE} Excluir</button>
        <div class="credential-pwd-actions">
          <button class="btn-small btn-show-pwd cred-toggle" data-cred-id="${c.id}">${SVG_EYE} Ver</button>
          <button class="btn-small btn-copy-pwd cred-copy" data-cred-id="${c.id}">${SVG_COPY} Copiar</button>
        </div>
      </div>
    `;
    listEl.appendChild(card);
  });

}

async function togglePassword(btn) {
  const card = btn.closest('.credential-card');
  const pwdEl = card.querySelector('.pwd-display');
  if (pwdEl.textContent === '••••••••') {
    try {
      const res = await apiRequest(`/passwords/${btn.getAttribute('data-cred-id')}/reveal`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao carregar senha');
      }
      const data = await res.json();
      pwdEl.textContent = data.password;
      btn.innerHTML = SVG_EYE + ' Ocultar';
      startAutoHide(pwdEl, btn);
    } catch (e) {
      alert(e.message);
    }
  } else {
    hidePassword(pwdEl, btn);
  }
}

async function copyPassword(btn) {
  try {
    const res = await apiRequest(`/passwords/${btn.getAttribute('data-cred-id')}/reveal?action=copy`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Erro ao carregar senha');
    }
    const data = await res.json();
    await navigator.clipboard.writeText(data.password);

    btn.classList.add('copied');
    btn.innerHTML = SVG_COPIED + ' Copiado!';

    showToast('Senha copiada! (expira em 10s)');

    setTimeout(() => {
      navigator.clipboard.writeText('');
      btn.classList.remove('copied');
      btn.innerHTML = SVG_COPY + ' Copiar';
    }, 10000);
  } catch (e) {
    alert('Erro ao copiar: ' + e.message);
  }
}

function showToast(msg) {
  const existing = document.getElementById('copy-toast');
  if (existing) existing.remove();
  const toast = document.createElement('div');
  toast.id = 'copy-toast';
  toast.className = 'copy-toast';
  toast.textContent = msg;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

function startAutoHide(pwdEl, btn) {
  clearAutoHide();
  hideTimer = setTimeout(() => hidePassword(pwdEl, btn), 15000);
  document.addEventListener('visibilitychange', onVisibilityChange);
  window.addEventListener('blur', onWindowBlur);
}

function clearAutoHide() {
  if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
  document.removeEventListener('visibilitychange', onVisibilityChange);
  window.removeEventListener('blur', onWindowBlur);
}

function onVisibilityChange() {
  if (document.hidden) forceHideAll();
}

function onWindowBlur() {
  forceHideAll();
}

function forceHideAll() {
  document.querySelectorAll('.pwd-display').forEach(el => {
    if (el.textContent !== '••••••••') {
      const card = el.closest('.credential-card');
      const btn = card ? card.querySelector('.btn-show-pwd') : null;
      hidePassword(el, btn);
    }
  });
  navigator.clipboard.writeText('').catch(() => {});
}

function hidePassword(pwdEl, btn) {
  pwdEl.textContent = '••••••••';
  if (btn) btn.innerHTML = SVG_EYE + ' Ver';
  clearAutoHide();
}

function filterAndRender() {
  const q = searchInput.value.toLowerCase().trim();
  const filtered = q ? allCredentials.filter(c => c.service_name.toLowerCase().includes(q)) : allCredentials;
  renderCredentials(filtered);
}

async function loadCredentials() {
  const loadingEl = document.getElementById('credentials-loading');
  if (loadingEl) loadingEl.style.display = '';
  try {
    allCredentials = await listCredentials();
    if (loadingEl) loadingEl.remove();
    renderCredentials(allCredentials);
  } catch (e) {
    if (loadingEl) { loadingEl.textContent = 'Erro ao carregar senhas. Tente novamente.'; loadingEl.style.color = 'var(--flower-rose)'; }
    console.error(e);
  }
}

searchInput.addEventListener('input', filterAndRender);

document.getElementById('credentials-list').addEventListener('click', function(e) {
  var btn = e.target.closest('[data-cred-id]');
  if (!btn) return;
  var id = parseInt(btn.getAttribute('data-cred-id'));
  if (btn.classList.contains('cred-edit')) {
    openEditModal(id);
  } else if (btn.classList.contains('cred-delete')) {
    deleteCred(id);
  } else if (btn.classList.contains('cred-toggle')) {
    togglePassword(btn);
  } else if (btn.classList.contains('cred-copy')) {
    copyPassword(btn);
  }
});

function openAddModal() {
  document.getElementById('modal-title').textContent = 'Nova Senha';
  document.getElementById('credential-id').value = '';
  form.reset();
  passwordChanged = false;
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
    document.getElementById('password').value = '';
    document.getElementById('notes').value = c.notes || '';
    passwordChanged = false;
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

function showStrengthBypassModal(errors, onConfirm) {
  const modal = document.getElementById('bypass-modal');
  const list = document.getElementById('bypass-errors-list');
  list.innerHTML = errors.map(e => `<li>${escapeHtml(e)}</li>`).join('');
  modal.classList.remove('hidden');

  document.getElementById('bypass-confirm').addEventListener('click', function() {
    modal.classList.add('hidden');
    onConfirm();
  });
  document.getElementById('bypass-cancel').addEventListener('click', function() {
    modal.classList.add('hidden');
    document.getElementById('password').focus();
  });
}

async function submitCredential(id, data) {
  isSubmitting = true;
  document.querySelectorAll('.btn-submit').forEach(b => b.disabled = true);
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
  } finally {
    isSubmitting = false;
    document.querySelectorAll('.btn-submit').forEach(b => b.disabled = false);
  }
}

form.addEventListener('submit', async function(e) {
  e.preventDefault();
  if (isSubmitting) return;
  const id = document.getElementById('credential-id').value;
  const password = document.getElementById('password').value;
  const data = {
    service_name: document.getElementById('service_name').value,
    username: document.getElementById('username').value || null,
    password: password,
    notes: document.getElementById('notes').value || null,
  };

  if (id && !passwordChanged) {
    return await submitCredential(id, data);
  }

  const errors = checkPasswordStrength(password);
  if (errors.length === 0) {
    return await submitCredential(id, data);
  }

  showStrengthBypassModal(errors, () => {
    data.bypass_validation = true;
    submitCredential(id, data);
  });
});

document.getElementById('btn-add').addEventListener('click', openAddModal);
document.getElementById('btn-cancel').addEventListener('click', closeModal);
document.getElementById('password').addEventListener('change', () => {
  passwordChanged = true;
});

loadCredentials();
