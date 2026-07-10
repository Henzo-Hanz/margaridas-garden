/**
 * Margarida's Garden - Autenticação e API (Django Session-Based)
 */
// import { logout } from './redirect.js';
const API_BASE = '/api';

/**
 * Obtém o CSRF token do meta tag (HttpOnly cookie, token via DOM).
 */
function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : '';
}

/**
 * Faz uma requisição à API usando a sessão Django (cookies).
 * Inclui automaticamente o CSRF token para métodos que modificam dados.
 */
async function apiRequest(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  // Incluir CSRF token para métodos que modificam dados
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers['X-CSRFToken'] = getCsrfToken();
  }

  const res = await fetch(`${API_BASE}${path}`, { 
    ...options, 
    headers,
    credentials: 'same-origin', // Envia cookies de sessão automaticamente
  });

  if (res.status === 401 || res.status === 403) {
    window.location.href = '/login/';
    throw new Error('Sessão expirada');
  }

  return {
    status: res.status,
    ok: res.ok,
    json: () => res.json(),
  };
}


