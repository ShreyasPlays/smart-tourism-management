/* =====================================================================
   ui.js - reusable UI components shared by every page
   navbar/footer, toasts, loaders, empty states, formatting, cards,
   pagination, form errors, review widget, "add to trip" dialog.
   ===================================================================== */
const UI = (() => {
  const R = () => Auth.root();

  // ---------------------------------------------------------- formatting
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = (n) => (n === null || n === undefined || isNaN(n)) ? '-' :
    '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });
  const plural = (n, singular, pluralForm) => `${Number(n)} ${Number(n) === 1 ? singular : (pluralForm || singular + 's')}`;
  const date = (d, opts) => d ? new Date(String(d).replace(' ', 'T')).toLocaleDateString('en-IN',
    opts || { day: 'numeric', month: 'short', year: 'numeric' }) : '-';
  const dateTime = (d) => d ? new Date(String(d).replace(' ', 'T')).toLocaleString('en-IN',
    { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '-';
  const time = (t) => t ? String(t).slice(0, 5) : '';
  const isoDate = (offsetDays = 0) => { const d = new Date(); d.setDate(d.getDate() + offsetDays);
    return d.toISOString().slice(0, 10); };
  const title = (s) => String(s || '').toLowerCase().replace(/(^|[\s_-])\w/g, (m) => m.toUpperCase()).replace(/_/g, ' ');
  const params = () => Object.fromEntries(new URLSearchParams(location.search));
  const debounce = (fn, ms = 350) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  // ---------------------------------------------------------- small widgets
  const stars = (r) => {
    const n = Math.round(Number(r) || 0);
    return `<span class="stars" aria-label="${n} out of 5">` +
      [1, 2, 3, 4, 5].map((i) => `<i class="bi bi-star-fill ${i <= n ? '' : 'off'}"></i>`).join('') + '</span>';
  };
  const rating = (avg, count) => Number(count) > 0 || Number(avg) > 0
    ? `<span class="rating"><i class="bi bi-star-fill"></i>${Number(avg).toFixed(1)}${count !== undefined ? `<span class="count">(${count})</span>` : ''}</span>`
    : '<span class="text-soft small">No reviews yet</span>';
  const status = (s) => s ? `<span class="status status-${title(s).replace(/\s+/g, '-')}">${title(s)}</span>` : '';
  const ICONS = { Beach: 'water', Heritage: 'bank', Adventure: 'lightning-charge', Nature: 'tree', Spiritual: 'brightness-high',
    Wildlife: 'binoculars', Culture: 'music-note-beamed', Food: 'egg-fried', Nightlife: 'moon-stars', Shopping: 'bag',
    Wellness: 'heart-pulse', Hotel: 'building', Restaurant: 'cup-hot', Leisure: 'cup' };
  const icon = (cat, fallback = 'geo-alt') => ICONS[cat] || fallback;
  const cover = (cat, label, large = false, iconName) =>
    `<div class="cover cat-${esc(cat)} ${large ? 'cover-lg' : ''}"><i class="bi bi-${iconName || icon(cat)} cover-icon"></i>` +
    (label ? `<span class="cover-label">${esc(label)}</span>` : '') + '</div>';
  const loader = (text = 'Loading...') =>
    `<div class="loader" role="status"><div class="spinner-border text-primary me-2"></div><span class="text-soft">${esc(text)}</span></div>`;
  const empty = (heading, text = '', iconName = 'search', action = '') =>
    `<div class="empty-state"><i class="bi bi-${iconName}"></i><h3 class="h5">${esc(heading)}</h3><p class="mb-3">${esc(text)}</p>${action}</div>`;
  const errorBox = (msg) => `<div class="alert alert-danger"><i class="bi bi-exclamation-triangle me-1"></i>${esc(msg)}</div>`;

  // ---------------------------------------------------------- avatars (offline SVG)
  const AVATARS = [
    { id: 'compass', label: 'Explorer', bg: '#0F6E78', fg: '#FFFFFF',
      svg: '<circle cx="32" cy="24" r="10" fill="#FDE68A"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#FFFFFF" opacity=".95"/><path d="M21 20c3-7 19-7 22 0" fill="#1E2148"/><circle cx="28" cy="24" r="1.4" fill="#1E2148"/><circle cx="36" cy="24" r="1.4" fill="#1E2148"/><path d="M28 29q4 3 8 0" stroke="#1E2148" stroke-width="1.6" fill="none" stroke-linecap="round"/>' },
    { id: 'sunset', label: 'Beachgoer', bg: '#F2A007', fg: '#1E2148',
      svg: '<circle cx="32" cy="24" r="10" fill="#FCD9A8"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#0F6E78"/><path d="M20 22q12-12 24 0" fill="#7C2D12"/><rect x="23" y="21" width="7" height="4.5" rx="2" fill="#1E2148"/><rect x="34" y="21" width="7" height="4.5" rx="2" fill="#1E2148"/><line x1="30" y1="23" x2="34" y2="23" stroke="#1E2148" stroke-width="1.5"/><path d="M28 29q4 3 8 0" stroke="#7C2D12" stroke-width="1.6" fill="none" stroke-linecap="round"/>' },
    { id: 'forest', label: 'Hiker', bg: '#166534', fg: '#FFFFFF',
      svg: '<circle cx="32" cy="24" r="10" fill="#F5CBA7"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#EAB308"/><path d="M19 20h26l-4-6H23z" fill="#14532D"/><circle cx="28" cy="25" r="1.4" fill="#1E2148"/><circle cx="36" cy="25" r="1.4" fill="#1E2148"/><path d="M28 29.5q4 2.5 8 0" stroke="#1E2148" stroke-width="1.6" fill="none" stroke-linecap="round"/>' },
    { id: 'berry', label: 'Culture', bg: '#B4235A', fg: '#FFFFFF',
      svg: '<circle cx="32" cy="24" r="10" fill="#F3C6A5"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#FCE7F3"/><path d="M20 28c0-11 24-11 24 0v6h-4v-7c-4-4-12-4-16 0v7h-4z" fill="#1E2148"/><circle cx="28" cy="25" r="1.4" fill="#1E2148"/><circle cx="36" cy="25" r="1.4" fill="#1E2148"/><path d="M28 29.5q4 3 8 0" stroke="#9D174D" stroke-width="1.6" fill="none" stroke-linecap="round"/>' },
    { id: 'indigo', label: 'City', bg: '#1E2148', fg: '#FFFFFF',
      svg: '<circle cx="32" cy="24" r="10" fill="#EAC0A2"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#38BDF8"/><path d="M22 21c2-8 18-8 20 0" fill="#334155"/><circle cx="28" cy="24" r="1.4" fill="#1E2148"/><circle cx="36" cy="24" r="1.4" fill="#1E2148"/><path d="M29 29q3 2.5 6 0" stroke="#1E2148" stroke-width="1.6" fill="none" stroke-linecap="round"/>' },
    { id: 'teal', label: 'Minimal', bg: '#0EA5E9', fg: '#FFFFFF',
      svg: '<circle cx="32" cy="24" r="10" fill="#FFFFFF" opacity=".95"/><path d="M14 54c2-11 10-16 18-16s16 5 18 16" fill="#FFFFFF" opacity=".95"/>' },
  ];
  const avatarKey = (u) => 'st_avatar_' + ((u && (u.user_id || u.email || u.name)) || 'guest');
  function avatarIdFor(u) {
    try {
      const saved = localStorage.getItem(avatarKey(u));
      if (saved && AVATARS.some((a) => a.id === saved)) return saved;
    } catch (e) { /* ignore */ }
    const seed = String((u && (u.email || u.full_name || u.name)) || 'traveler');
    let hash = 0;
    for (let i = 0; i < seed.length; i++) hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
    return AVATARS[hash % AVATARS.length].id;
  }
  function setAvatar(u, id) {
    try { localStorage.setItem(avatarKey(u), id); } catch (e) { /* ignore */ }
  }
  function avatar(u, size = 56, idOverride) {
    const id = idOverride || avatarIdFor(u);
    const a = AVATARS.find((x) => x.id === id) || AVATARS[0];
    return `<span class="d-inline-flex align-items-center justify-content-center rounded-circle flex-shrink-0 overflow-hidden shadow-sm" style="width:${size}px;height:${size}px;background:${a.bg}" title="${esc(a.label)} avatar">
      <svg viewBox="0 0 64 64" width="${size}" height="${size}" aria-hidden="true">${a.svg}</svg></span>`;
  }
  function pickAvatar(u, onChange) {
    const current = avatarIdFor(u);
    const m = modal('Choose your avatar', `<div class="d-flex flex-wrap gap-3 justify-content-center py-2">
      ${AVATARS.map((a) => `<button type="button" class="btn btn-link text-decoration-none p-2 rounded-3 ${a.id === current ? 'border border-primary border-2 bg-light' : 'border border-transparent'}" data-av="${a.id}">
        ${avatar(u, 60, a.id)}<div class="small text-body mt-1">${esc(a.label)}</div></button>`).join('')}</div>`);
    m.el.querySelectorAll('[data-av]').forEach((btn) => {
      btn.onclick = () => { setAvatar(u, btn.dataset.av); m.close(); if (onChange) onChange(btn.dataset.av); navbar(); };
    });
  }

  // ---------------------------------------------------------- toasts
  function toast(message, type = 'success') {
    let area = document.querySelector('.toast-area');
    if (!area) { area = document.createElement('div'); area.className = 'toast-area'; document.body.appendChild(area); }
    const bg = { success: 'text-bg-success', danger: 'text-bg-danger', warning: 'text-bg-warning', info: 'text-bg-dark' }[type] || 'text-bg-dark';
    const el = document.createElement('div');
    el.className = `toast align-items-center border-0 ${bg}`;
    el.setAttribute('role', 'alert');
    el.innerHTML = `<div class="d-flex"><div class="toast-body">${esc(message)}</div>
      <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>`;
    area.appendChild(el);
    const t = new bootstrap.Toast(el, { delay: type === 'danger' ? 6000 : 3500 });
    t.show();
    el.addEventListener('hidden.bs.toast', () => el.remove());
  }
  const fail = (e) => toast(e.message || 'Something went wrong', 'danger');

  // ---------------------------------------------------------- confirm dialog
  function confirmDialog(message, okText = 'Yes, continue', danger = true) {
    return new Promise((resolve) => {
      const el = document.createElement('div');
      el.className = 'modal fade';
      el.innerHTML = `<div class="modal-dialog modal-dialog-centered"><div class="modal-content">
        <div class="modal-body p-4"><p class="mb-0">${esc(message)}</p></div>
        <div class="modal-footer"><button class="btn btn-ghost" data-bs-dismiss="modal">Go back</button>
        <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-ok>${esc(okText)}</button></div></div></div>`;
      document.body.appendChild(el);
      const m = new bootstrap.Modal(el);
      let ok = false;
      el.querySelector('[data-ok]').onclick = () => { ok = true; m.hide(); };
      el.addEventListener('hidden.bs.modal', () => { el.remove(); resolve(ok); });
      m.show();
    });
  }

  function modal(titleText, bodyHtml, size = '') {
    const el = document.createElement('div');
    el.className = 'modal fade';
    el.innerHTML = `<div class="modal-dialog modal-dialog-centered modal-dialog-scrollable ${size}"><div class="modal-content">
      <div class="modal-header"><h2 class="modal-title h5">${esc(titleText)}</h2>
      <button class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button></div>
      <div class="modal-body">${bodyHtml}</div></div></div>`;
    document.body.appendChild(el);
    const m = new bootstrap.Modal(el);
    el.addEventListener('hidden.bs.modal', () => el.remove());
    m.show();
    return { el, close: () => m.hide() };
  }

  // ---------------------------------------------------------- forms
  function formData(form) {
    const out = {};
    new FormData(form).forEach((v, k) => {
      if (out[k] !== undefined) out[k] = [].concat(out[k], v); else out[k] = v;
    });
    form.querySelectorAll('input[type=checkbox][data-bool]').forEach((c) => { out[c.name] = c.checked; });
    return out;
  }
  function clearErrors(form) {
    form.querySelectorAll('.is-invalid').forEach((e) => e.classList.remove('is-invalid'));
    form.querySelectorAll('.invalid-feedback[data-auto]').forEach((e) => e.remove());
    form.querySelectorAll('.form-alert').forEach((e) => e.remove());
  }
  function showErrors(form, err) {
    clearErrors(form);
    const details = (err && err.details) || {};
    let shown = false;
    Object.entries(details).forEach(([name, msg]) => {
      const input = form.querySelector(`[name="${name}"]`);
      if (!input) return;
      shown = true;
      input.classList.add('is-invalid');
      const fb = document.createElement('div');
      fb.className = 'invalid-feedback'; fb.dataset.auto = '1'; fb.textContent = msg;
      (input.closest('.input-group') || input).insertAdjacentElement('afterend', fb);
    });
    const box = document.createElement('div');
    box.className = 'alert alert-danger form-alert';
    box.textContent = err.message || 'Please check the form';
    form.prepend(box);
    if (!shown) box.scrollIntoView({ block: 'nearest' });
  }
  async function busy(button, fn) {
    const html = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Please wait';
    try { return await fn(); } finally { button.disabled = false; button.innerHTML = html; }
  }

  // ---------------------------------------------------------- pagination
  function pager(el, data, onPage) {
    if (!data || data.pages <= 1) { el.innerHTML = ''; return; }
    const p = data.page, n = data.pages;
    const pages = [...new Set([1, p - 1, p, p + 1, n])].filter((x) => x >= 1 && x <= n).sort((a, b) => a - b);
    let html = `<nav aria-label="Pages"><ul class="pagination justify-content-center mt-4 mb-0">
      <li class="page-item ${p === 1 ? 'disabled' : ''}"><a class="page-link" href="#" data-p="${p - 1}">Previous</a></li>`;
    let last = 0;
    pages.forEach((x) => {
      if (x - last > 1) html += '<li class="page-item disabled"><span class="page-link">…</span></li>';
      html += `<li class="page-item ${x === p ? 'active' : ''}"><a class="page-link" href="#" data-p="${x}">${x}</a></li>`;
      last = x;
    });
    html += `<li class="page-item ${p === n ? 'disabled' : ''}"><a class="page-link" href="#" data-p="${p + 1}">Next</a></li></ul></nav>`;
    el.innerHTML = html;
    el.querySelectorAll('[data-p]').forEach((a) => a.addEventListener('click', (e) => {
      e.preventDefault(); onPage(+a.dataset.p); window.scrollTo({ top: 0, behavior: 'smooth' });
    }));
  }

  // ---------------------------------------------------------- cards
  const destinationCard = (d) => `<div class="col-sm-6 col-lg-4"><a class="place-card" href="${R()}destination.html?id=${d.destination_id}">
      ${cover(d.category, d.category)}
      <div class="body"><h3>${esc(d.name)}</h3>
        <div class="meta"><i class="bi bi-geo-alt"></i> ${esc(d.city)}, ${esc(d.state)}</div>
        ${d.best_time_to_visit ? `<div class="meta small"><i class="bi bi-calendar3"></i> Best: ${esc(d.best_time_to_visit)}</div>` : ''}
        <div class="foot">${rating(d.avg_rating, d.review_count)}
          <span class="price">${money(d.avg_daily_cost)}<small> /day</small></span></div></div></a></div>`;

  const attractionCard = (a) => `<div class="col-sm-6 col-lg-3"><a class="place-card" href="${R()}attraction.html?id=${a.attraction_id}">
      ${cover(a.category, a.category)}
      <div class="body"><h3>${esc(a.name)}</h3>
        <div class="meta"><i class="bi bi-geo-alt"></i> ${esc(a.destination || a.city || '')}</div>
        ${a.opening_time ? `<div class="meta small"><i class="bi bi-clock"></i> ${time(a.opening_time)} - ${time(a.closing_time)}</div>` : ''}
        <div class="foot">${rating(a.avg_rating, a.review_count)}
          <span class="price">${Number(a.entry_fee) ? money(a.entry_fee) : 'Free'}</span></div></div></a></div>`;

  const hotelCard = (h) => `<div class="col-sm-6 col-lg-4"><a class="place-card" href="${R()}hotel.html?id=${h.hotel_id}">
      ${cover('Hotel', '★'.repeat(h.star_rating) + ' hotel')}
      <div class="body"><h3>${esc(h.name)}</h3>
        <div class="meta"><i class="bi bi-geo-alt"></i> ${esc(h.destination)}${h.city ? ', ' + esc(h.city) : ''}</div>
        ${h.room_types ? `<div class="meta small">${esc(h.room_types.split(',').join(' · '))}</div>` : ''}
        <div class="foot">${rating(h.avg_rating, h.review_count)}
          <span class="price"><small>from </small>${money(h.min_price)}<small> /night</small></span></div>
        ${Number(h.rooms_free) === 0 ? '<span class="status status-Sold-out align-self-start">Sold out</span>' : ''}</div></a></div>`;

  const restaurantCard = (r) => `<div class="col-sm-6 col-lg-4"><a class="place-card" href="${R()}restaurant.html?id=${r.restaurant_id}">
      ${cover('Restaurant', r.price_range)}
      <div class="body"><h3>${esc(r.name)}</h3>
        <div class="meta">${esc(r.cuisine)}${r.is_pure_veg ? ' · <span class="text-success fw-semibold">Pure veg</span>' : ''}</div>
        <div class="meta small"><i class="bi bi-geo-alt"></i> ${esc(r.destination || '')}</div>
        <div class="foot">${rating(r.avg_rating, r.review_count)}
          <span class="price">${money(r.avg_cost_for_two)}<small> for two</small></span></div></div></a></div>`;

  const eventCard = (e) => {
    const d = new Date(e.start_date);
    return `<div class="col-md-6"><a class="ticket text-decoration-none text-reset h-100" href="${R()}event.html?id=${e.event_id}">
      <div class="ticket-main"><div class="small text-soft mb-1"><i class="bi bi-${icon(e.category)}"></i> ${esc(e.category)}</div>
        <div class="ticket-route">${esc(e.name)}</div>
        <div class="ticket-fields"><div><span>Where</span><strong>${esc(e.venue || e.destination)}</strong></div>
          <div><span>City</span><strong>${esc(e.city || e.destination)}</strong></div>
          <div><span>Tickets left</span><strong>${e.tickets_available}</strong></div></div></div>
      <div class="ticket-stub"><div><div class="ticket-date">${d.getDate()}</div>
        <div class="ticket-month">${d.toLocaleString('en-IN', { month: 'short', year: 'numeric' })}</div></div>
        <div class="price mt-2">${Number(e.ticket_price) ? money(e.ticket_price) : 'Free'}</div></div></a></div>`;
  };

  // ---------------------------------------------------------- score widgets
  const scoreRing = (pct) => `<div class="score-ring" style="--p:${pct}"><span>${Math.round(pct)}</span></div>`;
  const factorLabels = { interest: 'Interest match', rating: 'Rating', popularity: 'Popularity', budget: 'Budget fit',
    age: 'Age suitability', price: 'Price', itinerary: 'Itinerary fit', availability: 'Availability', experience: 'Experience' };
  const factors = (breakdown) => Object.entries(breakdown).map(([k, f]) => `
      <div class="factor mb-2" title="${esc(f.reason)}"><span>${factorLabels[k] || title(k)} <span class="text-soft">×${f.weight}</span></span>
        <div class="bar"><i style="width:${Math.round(f.score * 100)}%"></i></div><span class="text-end fw-semibold">${Math.round(f.score * 100)}</span></div>`).join('');
  const reasons = (breakdown) => '<ul class="reason-list small">' +
    Object.values(breakdown).map((f) => `<li>${esc(f.reason)}</li>`).join('') + '</ul>';

  // ---------------------------------------------------------- navbar & footer
  function navbar() {
    const el = document.getElementById('nav');
    if (!el) return;
    const page = document.body.dataset.page;
    const u = Auth.user();
    const link = (href, label, key) => `<li class="nav-item"><a class="nav-link ${page === key ? 'active' : ''}" href="${R()}${href}">${label}</a></li>`;
    el.innerHTML = `<nav class="navbar navbar-expand-lg site-nav" aria-label="Main">
      <div class="container"><a class="navbar-brand d-flex align-items-center" href="${R()}index.html">
        <span class="brand-mark"><i class="bi bi-compass"></i></span>Smart Tourism</a>
      <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navMenu" aria-label="Menu"><span class="navbar-toggler-icon"></span></button>
      <div class="collapse navbar-collapse" id="navMenu"><ul class="navbar-nav me-auto">
        ${link('destinations.html', 'Destinations', 'destinations')}
        ${link('attractions.html', 'Attractions', 'attractions')}
        ${link('hotels.html', 'Hotels', 'hotels')}
        ${link('restaurants.html', 'Restaurants', 'restaurants')}
        ${link('events.html', 'Events', 'events')}
        ${link('recommendations.html', '<i class="bi bi-stars"></i> Plan for me', 'recommendations')}
      <ul class="navbar-nav">
      ${u ? `<li class="nav-item dropdown"><a class="nav-link dropdown-toggle d-inline-flex align-items-center gap-2" href="#" data-bs-toggle="dropdown">
          ${avatar(u, 26)} ${esc(u.full_name.split(' ')[0])}</a>
          <ul class="dropdown-menu dropdown-menu-end">
            ${(u.role === 'ADMIN' || Auth.isAdmin('admin')) ? `<li><a class="dropdown-item fw-semibold" href="${R()}admin/index.html" target="_blank" rel="noopener"><i class="bi bi-speedometer2"></i> Admin dashboard</a></li><li><hr class="dropdown-divider"></li>` : ''}
            <li><a class="dropdown-item" href="${R()}trip-planner.html"><i class="bi bi-map"></i> My trips</a></li>
            <li><a class="dropdown-item" href="${R()}bookings.html"><i class="bi bi-ticket-perforated"></i> My bookings</a></li>
            <li><a class="dropdown-item" href="${R()}payments.html"><i class="bi bi-credit-card"></i> Payments</a></li>
            <li><a class="dropdown-item" href="${R()}reviews.html"><i class="bi bi-chat-square-text"></i> My reviews</a></li>
            <li><a class="dropdown-item" href="${R()}profile.html"><i class="bi bi-person"></i> Profile</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><button class="dropdown-item" id="logoutBtn"><i class="bi bi-box-arrow-right"></i> Log out</button></li>
          </ul></li>`
        : `<li class="nav-item"><a class="nav-link ${page === 'login' ? 'active' : ''}" href="${R()}login.html">Log in</a></li>
           <li class="nav-item ms-lg-2"><a class="btn btn-accent btn-sm mt-1" href="${R()}register.html">Sign up</a></li>`}
      </ul></div></div></nav>`;
    const lo = document.getElementById('logoutBtn');
    if (lo) lo.onclick = () => Auth.logout();
  }

  function footer() {
    const el = document.getElementById('footer');
    if (!el) return;
    el.innerHTML = `<footer class="site-footer"><div class="container d-flex flex-wrap justify-content-between gap-3">
      <div><strong class="text-white">Smart Tourism Management System</strong></div>
      <div class="d-flex gap-3 flex-wrap"><a href="${R()}destinations.html">Destinations</a><a href="${R()}recommendations.html">Plan a trip</a>
      <a href="${R()}trip-planner.html">My trips</a></div></div></footer>`;
  }

  function flash() {
    const msg = sessionStorage.getItem('st_flash');
    if (msg) { sessionStorage.removeItem('st_flash'); setTimeout(() => toast(msg, 'info'), 50); }
  }

  // ---------------------------------------------------------- reviews widget
  /** Renders reviews of one item + a "write a review" form. */
  async function reviews(el, targetType, targetId) {
    el.innerHTML = loader('Loading reviews');
    let data;
    try { data = await API.get('/reviews', { target_type: targetType, target_id: targetId }); }
    catch (e) { el.innerHTML = errorBox(e.message); return; }
    const me = Auth.user();
    const mine = me && data.items.find((r) => r.user_id === me.user_id);
    const dist = Object.entries(data.distribution).map(([s, n]) => `
      <div class="d-flex align-items-center gap-2 small"><span style="width:2.2rem">${s} <i class="bi bi-star-fill text-warning"></i></span>
      <div class="progress flex-grow-1" style="height:8px"><div class="progress-bar" style="width:${data.count ? n * 100 / data.count : 0}%"></div></div>
      <span class="text-soft" style="width:1.5rem">${n}</span></div>`).join('');
    el.innerHTML = `<div class="row g-4"><div class="col-md-4">
        <div class="panel panel-pad text-center"><div class="display-font" style="font-size:3rem">${Number(data.average).toFixed(1)}</div>
          ${stars(data.average)}<div class="text-soft small mb-3">${data.count} review${data.count === 1 ? '' : 's'}</div>${dist}</div>
        <div class="panel panel-pad mt-3" id="revFormBox"></div></div>
      <div class="col-md-8" id="revList">${data.items.length ? data.items.map((r) => `
        <div class="panel panel-pad mb-3"><div class="d-flex justify-content-between flex-wrap gap-2">
          <div><strong>${esc(r.title || 'Review')}</strong> ${stars(r.rating)}</div>
          <span class="text-soft small">${esc(r.reviewer)} · ${date(r.created_at)}</span></div>
          ${r.comment ? `<p class="mb-0 mt-2">${esc(r.comment)}</p>` : ''}</div>`).join('')
        : empty('No reviews yet', 'Be the first to share your experience.', 'chat-square-text')}</div></div>`;
    const box = el.querySelector('#revFormBox');
    if (!me) { box.innerHTML = `<p class="mb-2">Visited? Share your experience.</p><a class="btn btn-primary w-100" href="${R()}login.html?next=${encodeURIComponent(location.pathname + location.search)}">Log in to review</a>`; return; }
    if (mine) { box.innerHTML = `<p class="mb-1 fw-semibold">You rated this ${mine.rating}/5</p><a href="${R()}reviews.html">Edit in My reviews</a>`; return; }
    box.innerHTML = `<form novalidate><h3 class="h6">Write a review</h3>
      <div class="mb-2" role="radiogroup" aria-label="Rating">${[5, 4, 3, 2, 1].map((s) => `
        <input class="btn-check" type="radio" name="rating" id="r${s}" value="${s}" ${s === 5 ? 'checked' : ''}>
        <label class="btn btn-sm btn-ghost mb-1" for="r${s}">${s} <i class="bi bi-star-fill text-warning"></i></label>`).join('')}</div>
      <input class="form-control mb-2" name="title" placeholder="Title (optional)" maxlength="120">
      <textarea class="form-control mb-2" name="comment" rows="3" placeholder="What was it like?" maxlength="2000"></textarea>
      <button class="btn btn-primary w-100">Submit review</button></form>`;
    const form = box.querySelector('form');
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const body = { ...formData(form), target_type: targetType, target_id: targetId };
      try {
        await busy(form.querySelector('button'), () => API.post('/reviews', body));
        toast('Thank you for your review!');
        reviews(el, targetType, targetId);
      } catch (e) { showErrors(form, e); }
    });
  }

  // ---------------------------------------------------------- add-to-trip dialog
  /** Lets a tourist drop an attraction / event / restaurant into one of their trips. */
  async function addToTrip(itemType, refId, destinationId, name) {
    if (!Auth.require()) return;
    let trips;
    try { trips = (await API.get('/trips')).filter((t) => t.destination_id === destinationId && !t.is_past && t.status !== 'CANCELLED'); }
    catch (e) { return fail(e); }
    if (!trips.length) {
      const m = modal('Add to a trip', `<p>You have no upcoming trip to this destination yet.</p>
        <a class="btn btn-primary" href="${R()}trip-planner.html?destination_id=${destinationId}">Create a trip</a>`);
      return m;
    }
    const m = modal(`Add "${name}" to a trip`, `<form novalidate>
      <label class="form-label" for="attTrip">Trip</label>
      <select class="form-select mb-3" name="trip_id" id="attTrip">${trips.map((t) =>
        `<option value="${t.trip_id}" data-days="${t.duration_days}">${esc(t.title)} (${date(t.start_date)} · ${t.duration_days} days)</option>`).join('')}</select>
      <div class="row g-2"><div class="col-6"><label class="form-label" for="attDay">Day</label><select class="form-select" name="day" id="attDay"></select></div>
      <div class="col-6"><label class="form-label" for="attTime">Time</label><input class="form-control" type="time" name="start_time" id="attTime" value="10:00"></div></div>
      <button class="btn btn-primary w-100 mt-3">Add to itinerary</button></form>`);
    const form = m.el.querySelector('form');
    const fillDays = () => {
      const opt = form.trip_id.selectedOptions[0];
      form.day.innerHTML = Array.from({ length: +opt.dataset.days }, (_, i) => `<option value="${i + 1}">Day ${i + 1}</option>`).join('');
    };
    form.trip_id.onchange = fillDays; fillDays();
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const body = { ...formData(form), item_type: itemType, ref_id: refId };
      try {
        await busy(form.querySelector('button'), () => API.post('/itineraries', body));
        m.close(); toast(`Added to Day ${body.day}`);
      } catch (e) { showErrors(form, e); }
    });
    return m;
  }

  // ---------------------------------------------------------- category / filter helpers
  let _categories;
  async function categories() { if (!_categories) _categories = await API.get('/categories'); return _categories; }
  function fillSelect(sel, items, valueKey, labelKey, placeholder) {
    sel.innerHTML = (placeholder != null ? `<option value="">${esc(placeholder)}</option>` : '') +
      items.map((i) => typeof i === 'object'
        ? `<option value="${esc(i[valueKey])}">${esc(i[labelKey])}</option>`
        : `<option value="${esc(i)}">${esc(i)}</option>`).join('');
  }
  /** Keeps filter form values in the URL so results can be bookmarked / refreshed. */
  function syncForm(form, values) {
    Object.entries(values).forEach(([k, v]) => {
      const f = form.elements[k];
      if (!f) return;
      if (f.type === 'checkbox') f.checked = v === '1' || v === 'true'; else f.value = v;
    });
  }
  function formToQuery(form) {
    const q = {};
    new FormData(form).forEach((v, k) => { if (v !== '') q[k] = v; });
    form.querySelectorAll('input[type=checkbox]').forEach((c) => { if (c.checked) q[c.name] = '1'; else delete q[c.name]; });
    return q;
  }
  function setUrl(q) { history.replaceState(null, '', location.pathname + (Object.keys(q).length ? '?' + new URLSearchParams(q) : '')); }

  // ---------------------------------------------------------- hybrid ML chatbot widget
  function chatbotWidget() {
    if (document.getElementById('stChatbot')) return;
    const isAdmin = Auth.isAdminPage();
    const context = isAdmin ? 'admin' : 'user';
    const CHAT_KEY = isAdmin ? 'st_chat_history_admin' : 'st_chat_history_user';
    const CFG = isAdmin ? {
      fabIcon: 'bi-shield-check',
      fabLabel: 'Admin Assistant',
      fabTitle: 'Ask Admin Console Assistant',
      title: 'Admin Console Assistant',
      titleIcon: 'bi-shield-lock-fill text-warning',
      status: 'Dashboard & Operations Assistant',
      greeting: 'Hi Admin! Ask me about <strong>dashboard metrics, bookings, payments, review moderation, categories, audit logs</strong>, or SQL views.',
      placeholder: 'Ask about bookings, revenue, reviews, audit log...',
      starters: [
        'Give me a dashboard summary',
        'Any pending bookings or reviews?',
        'How do triggers and audit logs work?',
        'Explain the SQL views in this database',
      ],
    } : {
      fabIcon: 'bi-chat-dots-fill',
      fabLabel: 'Ask AI Guide',
      fabTitle: 'Ask Smart Tourism Guide',
      title: 'Smart Tourism Guide',
      titleIcon: 'bi-stars text-warning',
      status: 'Hybrid ML + RAG Assistant',
      greeting: 'Hi! Ask me about <strong>destinations, trip recommendations, budgets, travel agencies</strong>, or how this project works.',
      placeholder: 'Ask about destinations, trips, budget, agencies...',
      starters: [
        'Recommend a 4-day trip under 50000',
        'Top beach destinations in India',
        'How does travel agency matching work?',
        'What tech stack does this project use?',
      ],
    };

    const wrap = document.createElement('div');
    wrap.id = 'stChatbot';
    wrap.className = 'st-chat-wrap';
    wrap.innerHTML = `
      <button type="button" class="st-chat-fab" id="stChatToggle" aria-label="${esc(CFG.fabTitle)}" title="${esc(CFG.fabTitle)}">
        <i class="bi ${CFG.fabIcon}"></i>
        <span class="d-none d-sm-inline">${esc(CFG.fabLabel)}</span>
      </button>
      <section class="st-chat-panel shadow-lg" id="stChatPanel" aria-label="${esc(CFG.title)}" hidden>
        <header class="st-chat-head">
          <div>
            <div class="fw-bold d-flex align-items-center gap-2">
              <i class="bi ${CFG.titleIcon}"></i> ${esc(CFG.title)}
            </div>
            <div class="st-chat-sub" id="stChatStatus">${esc(CFG.status)}</div>
          </div>
          <div class="d-flex align-items-center gap-1">
            <button type="button" class="btn btn-sm text-white-50 d-none d-sm-inline-flex" id="stChatExpand" title="Expand" aria-label="Expand chatbot"><i class="bi bi-arrows-angle-expand"></i></button>
            <button type="button" class="btn btn-sm text-white-50" id="stChatClear" title="Clear conversation" aria-label="Clear conversation"><i class="bi bi-trash"></i></button>
            <button type="button" class="btn btn-sm text-white" id="stChatClose" title="Close" aria-label="Close chatbot"><i class="bi bi-x-lg"></i></button>
          </div>
        </header>
        <div class="st-chat-body" id="stChatBody"></div>
        <form class="st-chat-foot" id="stChatForm">
          <input class="form-control form-control-sm" id="stChatInput" placeholder="${esc(CFG.placeholder)}" maxlength="1000" autocomplete="off" required>
          <button class="btn btn-primary btn-sm px-3" type="submit" aria-label="Send message"><i class="bi bi-send-fill"></i></button>
        </form>
      </section>`;
    document.body.appendChild(wrap);

    const toggle = wrap.querySelector('#stChatToggle');
    const panel = wrap.querySelector('#stChatPanel');
    const expandBtn = wrap.querySelector('#stChatExpand');
    const closeBtn = wrap.querySelector('#stChatClose');
    const clearBtn = wrap.querySelector('#stChatClear');
    const body = wrap.querySelector('#stChatBody');
    const form = wrap.querySelector('#stChatForm');
    const input = wrap.querySelector('#stChatInput');
    const statusEl = wrap.querySelector('#stChatStatus');

    const loadHistory = () => { try { return JSON.parse(sessionStorage.getItem(CHAT_KEY) || '[]'); } catch (e) { return []; } };
    const saveHistory = (items) => { try { sessionStorage.setItem(CHAT_KEY, JSON.stringify(items.slice(-20))); } catch (e) {} };

    // XSS-safe Markdown formatter so bot replies look crisp like Claude / Gemini
    function renderInline(raw) {
      let s = esc(raw);
      s = s.replace(/`([^`]+)`/g, '<code class="st-chat-code">$1</code>');
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
      // Safety net: remove any stray raw markdown ticks or double asterisks
      s = s.replace(/`/g, '').replace(/\*\*/g, '');
      // Turn "  |  " separators into subtle spaced dots
      s = s.replace(/\s+\|\s+/g, ' <span class="text-soft">·</span> ');
      return s;
    }
    function renderMarkdown(text) {
      const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
      const out = [];
      let listType = null;
      const closeList = () => { if (listType) { out.push(`</${listType}>`); listType = null; } };
      for (const rawLine of lines) {
        const line = rawLine.trim();
        if (!line) { closeList(); continue; }
        const hMatch = line.match(/^#{1,3}\s+(.*)$/);
        if (hMatch) {
          closeList();
          out.push(`<div class="st-chat-heading">${renderInline(hMatch[1])}</div>`);
          continue;
        }
        // Standalone **Section Title** line renders as a clean heading
        const bHeading = line.match(/^\*\*([^*]+)\*\*$/);
        if (bHeading) {
          closeList();
          out.push(`<div class="st-chat-heading">${esc(bHeading[1])}</div>`);
          continue;
        }
        const ulMatch = line.match(/^(?:[-•*]|\u2022)\s+(.*)$/);
        if (ulMatch) {
          if (listType !== 'ul') { closeList(); out.push('<ul class="st-chat-list">'); listType = 'ul'; }
          out.push(`<li>${renderInline(ulMatch[1])}</li>`);
          continue;
        }
        const olMatch = line.match(/^\d+[.)]\s+(.*)$/);
        if (olMatch) {
          if (listType !== 'ol') { closeList(); out.push('<ol class="st-chat-list">'); listType = 'ol'; }
          out.push(`<li>${renderInline(olMatch[1])}</li>`);
          continue;
        }
        closeList();
        out.push(`<p class="st-chat-p">${renderInline(line)}</p>`);
      }
      closeList();
      return out.join('');
    }

    function renderMessages() {
      const hist = loadHistory();
      if (!hist.length) {
        body.innerHTML = `<div class="st-chat-msg bot st-chat-welcome">
          <div class="st-chat-bot-label"><i class="bi ${CFG.titleIcon}"></i> ${esc(CFG.title)}</div>
          <p class="st-chat-p">${CFG.greeting}</p>
          <div class="st-chat-chips mt-2">${CFG.starters.map((q) => `<button type="button" class="st-chat-chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
        </div>`;
        body.querySelectorAll('.st-chat-chip').forEach((b) => { b.onclick = () => sendMessage(b.dataset.q); });
        return;
      }
      body.innerHTML = hist.map((m) => {
        if (m.role === 'user') return `<div class="st-chat-msg user">${esc(m.content).replace(/\n/g, '<br>')}</div>`;
        const linksHtml = (m.links && m.links.length)
          ? `<div class="st-chat-links mt-2">${m.links.map((l) => `<a class="btn btn-sm btn-outline-primary" href="${R()}${esc(l.href)}">${esc(l.label)} <i class="bi bi-arrow-right-short"></i></a>`).join('')}</div>`
          : '';
        return `<div class="st-chat-msg bot"><div class="st-chat-content">${renderMarkdown(m.content)}</div>${linksHtml}</div>`;
      }).join('');
      body.scrollTop = body.scrollHeight;
    }

    async function sendMessage(text) {
      const q = String(text || '').trim();
      if (!q) return;
      const hist = loadHistory();
      const apiHist = hist.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      hist.push({ role: 'user', content: q });
      saveHistory(hist);
      renderMessages();
      input.value = '';

      const typing = document.createElement('div');
      typing.className = 'st-chat-msg bot st-chat-typing';
      typing.innerHTML = '<span></span><span></span><span></span>';
      body.appendChild(typing);
      body.scrollTop = body.scrollHeight;

      try {
        const res = await API.post('/chat', { message: q, history: apiHist, context });
        hist.push({ role: 'assistant', content: res.reply, links: res.links || [] });
        saveHistory(hist);
      } catch (e) {
        hist.push({ role: 'assistant', content: e.message || 'Unable to reach the assistant right now. Please try again.' });
        saveHistory(hist);
      }
      renderMessages();
    }

    let statusLoaded = false;
    async function openPanel() {
      panel.hidden = false;
      toggle.hidden = true;
      wrap.classList.add('is-open');
      renderMessages();
      input.focus();
      if (!statusLoaded) {
        statusLoaded = true;
        try {
          const st = await API.get('/chat/status', { context });
          statusEl.textContent = st.llm_provider ? `${st.label} · Powered by ${st.llm_provider}` : `${st.label} · Live DB`;
        } catch (e) { /* keep default label */ }
      }
    }

    function closePanel() {
      panel.hidden = true;
      toggle.hidden = false;
      wrap.classList.remove('is-open', 'is-expanded');
      if (expandBtn) expandBtn.innerHTML = '<i class="bi bi-arrows-angle-expand"></i>';
    }

    if (expandBtn) {
      expandBtn.onclick = () => {
        const expanded = wrap.classList.toggle('is-expanded');
        expandBtn.title = expanded ? 'Restore size' : 'Expand';
        expandBtn.setAttribute('aria-label', expandBtn.title);
        expandBtn.innerHTML = expanded
          ? '<i class="bi bi-arrows-angle-contract"></i>'
          : '<i class="bi bi-arrows-angle-expand"></i>';
      };
    }

    toggle.onclick = openPanel;
    closeBtn.onclick = closePanel;
    clearBtn.onclick = () => { sessionStorage.removeItem(CHAT_KEY); renderMessages(); };
    form.addEventListener('submit', (e) => { e.preventDefault(); sendMessage(input.value); });
  }

  // ---------------------------------------------------------- travel agency trust popup
  async function openAgencyModal(agencyId) {
    if (!agencyId) return;
    const m = modal('Travel agency profile', loader('Loading agency details'), 'modal-lg');
    const body = m.el.querySelector('.modal-body');
    try {
      const a = await API.get(`/agencies/${agencyId}`);
      const tp = a.trust_profile || {};
      const langs = (tp.languages || []).join(', ');
      m.el.querySelector('.modal-title').innerHTML = `<i class="bi bi-briefcase-fill text-primary me-2"></i>${esc(a.name)}`;
      body.innerHTML = `
        <div class="d-flex flex-wrap align-items-start justify-content-between gap-3 pb-3 mb-3 border-bottom">
          <div class="min-w-0">
            <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
              ${rating(a.rating)}
              <span class="badge text-bg-light border"><i class="bi bi-award me-1"></i>${a.years_experience} yrs experience</span>
              <span class="badge text-bg-light border"><i class="bi bi-map me-1"></i>${a.trips_planned || 0} trips planned</span>
              ${a.is_active ? '<span class="status status-Confirmed">Active</span>' : '<span class="status status-Cancelled">Inactive</span>'}
            </div>
            <p class="mb-0 text-soft">${esc(a.description || '')}</p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            ${a.phone ? `<a class="btn btn-sm btn-outline-primary" href="tel:${esc(a.phone)}"><i class="bi bi-telephone me-1"></i>${esc(a.phone)}</a>` : ''}
            ${a.email ? `<a class="btn btn-sm btn-outline-secondary" href="mailto:${esc(a.email)}"><i class="bi bi-envelope me-1"></i>Email</a>` : ''}
            ${tp.google_maps_url ? `<a class="btn btn-sm btn-primary" href="${esc(tp.google_maps_url)}" target="_blank" rel="noopener"><i class="bi bi-geo-alt me-1"></i>Google Maps</a>` : ''}
          </div>
        </div>

        <div class="row g-2 mb-3">
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-building me-1"></i>Operating hub</div>
            <div class="fw-semibold small">${esc(tp.hub_city || '-')}</div></div></div>
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-lightning-charge me-1"></i>Response time</div>
            <div class="fw-semibold small">${esc(tp.response_time || '-')}</div></div></div>
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-headset me-1"></i>Support hours</div>
            <div class="fw-semibold small">${esc(tp.support_hours || '-')}</div></div></div>
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-people me-1"></i>Typical group size</div>
            <div class="fw-semibold small">${esc(tp.group_size || '-')}</div></div></div>
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-translate me-1"></i>Languages spoken</div>
            <div class="fw-semibold small">${esc(langs || '-')}</div></div></div>
          <div class="col-sm-6 col-md-4"><div class="border rounded-3 p-2 h-100 bg-light-subtle">
            <div class="small text-soft"><i class="bi bi-compass me-1"></i>Service region</div>
            <div class="fw-semibold small">${esc(tp.service_area || '-')}</div></div></div>
        </div>

        <div class="row g-3 mb-3">
          <div class="col-md-6">
            <h3 class="h6 mb-2"><i class="bi bi-shield-check text-success me-1"></i>Trust & safety highlights</h3>
            <ul class="list-unstyled small mb-0 d-flex flex-column gap-1">
              ${(tp.trust_highlights || []).map((t) => `<li><i class="bi bi-check-circle-fill text-success me-2"></i>${esc(t)}</li>`).join('')}
            </ul>
          </div>
          <div class="col-md-6">
            <h3 class="h6 mb-2"><i class="bi bi-bag-check text-primary me-1"></i>Typically included</h3>
            <ul class="list-unstyled small mb-0 d-flex flex-column gap-1">
              ${(tp.inclusions || []).map((t) => `<li><i class="bi bi-dot text-primary"></i>${esc(t)}</li>`).join('')}
            </ul>
          </div>
        </div>

        <div class="alert alert-light border small py-2 mb-3">
          <strong><i class="bi bi-arrow-counterclockwise me-1"></i>Cancellation policy:</strong> ${esc(tp.cancellation_policy || 'Contact agency for terms.')}
        </div>

        ${a.specialties && a.specialties.length ? `<div class="mb-3">
          <h3 class="h6 mb-2">Specialties</h3>
          <div class="d-flex flex-wrap gap-1">${a.specialties.map((s) => `<span class="badge text-bg-light border"><i class="bi bi-${esc(s.icon || 'tag')} text-primary me-1"></i>${esc(s.name)}</span>`).join('')}</div>
        </div>` : ''}

        ${a.coverage && a.coverage.length ? `<div class="mb-3">
          <h3 class="h6 mb-2">Destinations covered (${a.coverage.length})</h3>
          <div class="table-responsive"><table class="table table-sm align-middle mb-0">
            <thead><tr><th>Destination</th><th>Package length</th><th class="text-end">Price / person / day</th></tr></thead>
            <tbody>${a.coverage.map((c) => `<tr><td><strong>${esc(c.name)}</strong> <span class="text-soft small">${esc(c.state)}</span></td>
              <td class="small">${c.min_days}–${c.max_days} days</td><td class="text-end fw-semibold">${money(c.price_per_day)}</td></tr>`).join('')}</tbody>
          </table></div>
        </div>` : ''}

        ${a.availability && a.availability.length ? `<div class="mb-3">
          <h3 class="h6 mb-2">Upcoming available windows</h3>
          <div class="d-flex flex-wrap gap-2">${a.availability.map((w) => `<span class="badge text-bg-light border fw-normal">${date(w.start_date)} – ${date(w.end_date)} · <strong>${w.slots_available}</strong> slot${w.slots_available === 1 ? '' : 's'}</span>`).join('')}</div>
        </div>` : ''}

        <div class="small text-soft border-top pt-2"><i class="bi bi-info-circle me-1"></i>${esc(tp.verification_note || '')}</div>`;
    } catch (e) {
      body.innerHTML = errorBox(e.message || 'Could not load agency details.');
    }
  }

  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-agency-id]');
    if (!trigger) return;
    e.preventDefault();
    e.stopPropagation();
    openAgencyModal(+trigger.dataset.agencyId);
  });

  // Cross-tab update notice: when another tab mutates data, offer a safe one-click refresh
  // without wiping out any open modal, form input, or active chat.
  let _syncToastShown = false;
  window.addEventListener('storage', (e) => {
    if (e.key !== 'st_data_sync' || !e.newValue || _syncToastShown) return;
    _syncToastShown = true;
    let area = document.querySelector('.toast-area');
    if (!area) { area = document.createElement('div'); area.className = 'toast-area'; document.body.appendChild(area); }
    const el = document.createElement('div');
    el.className = 'toast align-items-center border-0 text-bg-dark show';
    el.setAttribute('role', 'status');
    el.innerHTML = `<div class="d-flex align-items-center gap-2 px-2 py-1">
      <div class="toast-body py-2"><i class="bi bi-arrow-repeat me-1 text-warning"></i>Updated in another tab.</div>
      <button type="button" class="btn btn-sm btn-warning py-0 px-2" data-sync-refresh>Refresh</button>
      <button type="button" class="btn-close btn-close-white me-1" data-bs-dismiss="toast" aria-label="Dismiss"></button></div>`;
    area.appendChild(el);
    el.querySelector('[data-sync-refresh]').onclick = () => location.reload();
    el.querySelector('.btn-close').onclick = () => { el.remove(); _syncToastShown = false; };
  });

  // Global fix: prevent Bootstrap's aria-hidden focus warning on every modal across the app
  document.addEventListener('hide.bs.modal', (e) => {
    const active = document.activeElement;
    if (active && e.target && e.target.contains(active) && typeof active.blur === 'function') {
      active.blur();
    }
  });

  document.addEventListener('DOMContentLoaded', () => { navbar(); footer(); flash(); chatbotWidget(); });

  return { esc, money, plural, date, dateTime, time, isoDate, title, params, debounce, stars, rating, status, icon, cover, loader,
    empty, errorBox, toast, fail, confirmDialog, modal, formData, showErrors, clearErrors, busy, pager, destinationCard,
    attractionCard, hotelCard, restaurantCard, eventCard, scoreRing, factors, reasons, reviews, addToTrip, categories,
    fillSelect, syncForm, formToQuery, setUrl, navbar, avatar, avatarIdFor, setAvatar, pickAvatar, openAgencyModal };
})();

/* ---------------------------------------------------------------------
   ListPage - shared behaviour of every search page (filters in the URL,
   debounced search, loading state, empty results, pagination).
   --------------------------------------------------------------------- */
async function ListPage({ endpoint, card, emptyTitle, emptyText, setup, perPage = 12, after }) {
  const form = document.getElementById('filters');
  const results = document.getElementById('results');
  const count = document.getElementById('count');
  const pagerEl = document.getElementById('pager');
  let page = +(UI.params().page || 1);

  if (setup) await setup(form);
  UI.syncForm(form, UI.params());

  async function load() {
    const q = UI.formToQuery(form);
    UI.setUrl({ ...q, ...(page > 1 ? { page } : {}) });
    results.innerHTML = `<div class="col-12">${UI.loader('Searching')}</div>`;
    try {
      const data = await API.get(endpoint, { ...q, page, per_page: perPage });
      count.textContent = `${data.total} result${data.total === 1 ? '' : 's'}`;
      results.innerHTML = data.items.length ? data.items.map(card).join('')
        : `<div class="col-12">${UI.empty(emptyTitle || 'Nothing found', emptyText || 'Try removing a filter or searching for something else.')}</div>`;
      UI.pager(pagerEl, data, (p) => { page = p; load(); });
      if (after) after(data, form);
    } catch (e) {
      results.innerHTML = `<div class="col-12">${UI.errorBox(e.message)}</div>`;
      count.textContent = '';
    }
  }
  form.addEventListener('submit', (e) => { e.preventDefault(); page = 1; load(); });
  form.addEventListener('change', () => { page = 1; load(); });
  form.querySelectorAll('input[type=search], input[name=q]').forEach((i) =>
    i.addEventListener('input', UI.debounce(() => { page = 1; load(); })));
  const reset = document.getElementById('reset');
  if (reset) reset.onclick = () => { form.reset(); page = 1; load(); };
  load();
}

/** Fill a <select> with all destinations (cached). */
let _destCache;
async function destinationOptions(sel, placeholder = 'All destinations') {
  if (!_destCache) _destCache = (await API.get('/destinations', { per_page: 100, sort: 'name' })).items;
  UI.fillSelect(sel, _destCache.map((d) => ({ id: d.destination_id, label: `${d.name}` })), 'id', 'label', placeholder);
  return _destCache;
}
async function categoryOptions(sel, placeholder = 'All categories') {
  UI.fillSelect(sel, await UI.categories(), 'category_id', 'name', placeholder);
}
