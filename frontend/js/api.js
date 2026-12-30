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
  const LEGACY_TOKEN_KEY = 'st_token', LEGACY_USER_KEY = 'st_user';
  const isAdminPath = () => /(^|\/)admin(\/|$)/.test(location.pathname);
  const activeScope = () => (isAdminPath() ? 'admin' : 'user');
  const keyPair = (scope) => scope === 'admin'
    ? { token: 'st_admin_token', user: 'st_admin_user' }
    : { token: 'st_user_token', user: 'st_user_user' };

  class ApiError extends Error {
    constructor(message, status, details) { super(message); this.status = status; this.details = details || {}; }
  }

  function store(key, value) {
    try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (e) { /* private mode */ }
  }
  function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }

  // Migrate any existing single-slot session into its matching role slot once.
  (function migrateLegacySession() {
    const legacyToken = read(LEGACY_TOKEN_KEY);
    if (!legacyToken) return;
    let legacyUser = null;
    try { legacyUser = JSON.parse(read(LEGACY_USER_KEY)); } catch (e) { /* ignore */ }
    const target = keyPair(legacyUser && legacyUser.role === 'ADMIN' ? 'admin' : 'user');
    if (!read(target.token)) {
      store(target.token, legacyToken);
      if (legacyUser) store(target.user, JSON.stringify(legacyUser));
    }
    store(LEGACY_TOKEN_KEY, null);
    store(LEGACY_USER_KEY, null);
  })();

  function query(params) {
    if (!params) return '';
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') q.append(k, v); });
    const s = q.toString();
    return s ? '?' + s : '';
  }

  async function request(method, path, body, params) {
    const headers = { 'Accept': 'application/json' };
    const scope = activeScope();
    const token = Auth.token(scope);
    if (token) headers['Authorization'] = 'Bearer ' + token;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const skipSync = method === 'GET' || /^\/(auth\/(login|logout)|chat|recommendations)(\/|$)/.test(path);
    let res;
    try {
      res = await fetch(BASE + path + query(params), {
        method, headers, cache: 'no-store',
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      throw new ApiError('Cannot reach the server. Is the Flask backend running (python app.py)?', 0);
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (!res.ok) {
      if (res.status === 401 && token) {           // expired / invalid session
        Auth.clear(scope);
        if (!location.pathname.endsWith('login.html')) {
          sessionStorage.setItem('st_flash', 'Your session expired. Please log in again.');
          location.href = Auth.root() + 'login.html?next=' + encodeURIComponent(location.pathname + location.search);
        }
      }
      throw new ApiError((data && data.error) || `Request failed (${res.status})`, res.status, data && data.details);
    }
    if (!skipSync) {
      store('st_data_sync', JSON.stringify({ path, method, ts: Date.now() }));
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
    scope: activeScope,
    isAdminPage: isAdminPath,
    token: (scope = activeScope()) => read(keyPair(scope).token),
    user: (scope = activeScope()) => { try { return JSON.parse(read(keyPair(scope).user)); } catch (e) { return null; } },
    loggedIn: (scope = activeScope()) => !!read(keyPair(scope).token),
    isAdmin: (scope = activeScope()) => (Auth.user(scope) || {}).role === 'ADMIN',
    save(token, user) {
      const target = keyPair(user && user.role === 'ADMIN' ? 'admin' : 'user');
      store(target.token, token);
      store(target.user, JSON.stringify(user));
    },
    updateUser(user) {
      const target = keyPair(user && user.role === 'ADMIN' ? 'admin' : activeScope());
      store(target.user, JSON.stringify(user));
    },
    clear(scope = activeScope()) {
      const target = keyPair(scope);
      store(target.token, null);
      store(target.user, null);
    },
    root: () => document.body.dataset.root || '',
    async logout() {
      const scope = activeScope();
      try { await API.post('/auth/logout'); } catch (e) { /* ignore */ }
      Auth.clear(scope);
      location.href = Auth.root() + (scope === 'admin' ? 'login.html?next=' + encodeURIComponent(location.pathname + location.search) : 'index.html');
    },
    /** Redirect to login if the visitor is not signed in. */
    require() {
      const scope = activeScope();
      if (!Auth.loggedIn(scope)) {
        sessionStorage.setItem('st_flash', scope === 'admin' ? 'Please log in as an administrator to continue.' : 'Please log in to continue.');
        location.href = Auth.root() + 'login.html?next=' + encodeURIComponent(location.pathname + location.search);
        return false;
      }
      return true;
    },
    requireAdmin() {
      if (!Auth.loggedIn('admin') || !Auth.isAdmin('admin')) {
        sessionStorage.setItem('st_flash', 'Please log in as an administrator to continue.');
        location.href = Auth.root() + 'login.html?next=' + encodeURIComponent(location.pathname + location.search);
        return false;
      }
      return true;
    },
  };

  window.API = API;
  window.Auth = Auth;
  window.ApiError = ApiError;
})();
