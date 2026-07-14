const API_BASE = '/api';
let csrfRefreshing = null;

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : '';
}

async function refreshCsrfToken() {
  if (csrfRefreshing) return csrfRefreshing;
  csrfRefreshing = fetch('/api/csrf', { credentials: 'same-origin' })
    .then(r => r.json())
    .then(data => {
      const meta = document.querySelector('meta[name="csrf-token"]');
      if (meta && data.csrfToken) meta.setAttribute('content', data.csrfToken);
    })
    .finally(() => { csrfRefreshing = null; });
  return csrfRefreshing;
}

async function apiRequest(path, options = {}, retried = false) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers['X-CSRFToken'] = getCsrfToken();
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'same-origin',
  });

  if (res.status === 401) {
    window.location.href = '/login/';
    throw new Error('Sessão expirada');
  }

  if (res.status === 403 && !retried) {
    const body = await res.json().catch(() => ({}));
    if (body.detail && body.detail.includes('CSRF')) {
      await refreshCsrfToken();
      return apiRequest(path, options, true);
    }
  }

  return {
    status: res.status,
    ok: res.ok,
    json: () => res.json(),
  };
}
