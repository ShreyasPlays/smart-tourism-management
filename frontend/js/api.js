/* =====================================================================
   api.js - one place for every call to the Flask REST API
   (Member 1 <-> Member 2 contract: see docs/API_documentation.md)

   Usage:   const data = await API.get('/destinations', {state: 'Goa'});
            await API.post('/bookings/hotel', {room_id: 4, ...});
   Errors:  throws ApiError {message, status, details}
   ===================================================================== */
(function () {
  // Same origin when served by Flask (http://localhost:5000). If the HTML is
  // opened another way (file:// or VS Code Live Server) fall back to :5000.
  const sameOrigin = location.protocol.startsWith('http') && location.port === '5000';
  const BASE = (window.API_BASE || (sameOrigin ? '' : 'http://localhost:5000')) + '/api';
  const TOKEN_KEY = 'st_token', USER_KEY = 'st_user';

  class ApiError extends Error {
    constructor(message, status, details) { super(message); this.status = status; this.details = details || {}; }
  }

  function store(key, value) {
    try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (e) { /* private mode */ }
  }
  function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }

  function query(params) {
    if (!params) return '';
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') q.append(k, v); });
    const s = q.toString();
    return s ? '?' + s : '';
  }

  async function request(method, path, body, params) {
    const headers = { 'Accept': 'application/json' };
    const token = read(TOKEN_KEY);
    if (token) headers['Authorization'] = 'Bearer ' + token;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    let res;
    try {
      res = await fetch(BASE + path + query(params), {
        method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      throw new ApiError('Cannot reach the server. Is the Flask backend running (python app.py)?', 0);
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (!res.ok) {
      if (res.status === 401 && token) {           // expired / invalid session
        Auth.clear();
        if (!location.pathname.endsWith('login.html')) {
          sessionStorage.setItem('st_flash', 'Your session expired. Please log in again.');
          location.href = Auth.root() + 'login.html?next=' + encodeURIComponent(location.pathname + location.search);
        }
      }
      throw new ApiError((data && data.error) || `Request failed (${res.status})`, res.status, data && data.details);
    }
    return data;
  }

  const API = {
    get: (p, params) => request('GET', p, undefined, params),
    post: (p, body) => request('POST', p, body || {}),
    put: (p, body) => request('PUT', p, body || {}),
    del: (p) => request('DELETE', p),
  };

  const Auth = {
    token: () => read(TOKEN_KEY),
    user: () => { try { return JSON.parse(read(USER_KEY)); } catch (e) { return null; } },
    loggedIn: () => !!read(TOKEN_KEY),
    isAdmin: () => (Auth.user() || {}).role === 'ADMIN',
    save(token, user) { store(TOKEN_KEY, token); store(USER_KEY, JSON.stringify(user)); },
    updateUser(user) { store(USER_KEY, JSON.stringify(user)); },
    clear() { store(TOKEN_KEY, null); store(USER_KEY, null); },
    root: () => document.body.dataset.root || '',
    async logout() {
      try { await API.post('/auth/logout'); } catch (e) { /* ignore */ }
      Auth.clear();
      location.href = Auth.root() + 'index.html';
    },
    /** Redirect to login if the visitor is not signed in. */
    require() {
      if (!Auth.loggedIn()) {
        sessionStorage.setItem('st_flash', 'Please log in to continue.');
        location.href = Auth.root() + 'login.html?next=' + encodeURIComponent(location.pathname + location.search);
        return false;
      }
      return true;
    },
    requireAdmin() {
      if (!Auth.require()) return false;
      if (!Auth.isAdmin()) { location.href = Auth.root() + 'index.html'; return false; }
      return true;
    },
  };

  window.API = API;
  window.Auth = Auth;
  window.ApiError = ApiError;
})();
