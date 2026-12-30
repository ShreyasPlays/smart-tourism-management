/* Admin console shell: access check, sidebar navigation, top bar */
const AdminShell = (() => {
  const NAV = [
    ['Overview', [['index.html', 'speedometer2', 'Analytics dashboard']]],
    ['Tourism data', [['manage.html?entity=destinations', 'geo-alt', 'Destinations'], ['manage.html?entity=attractions', 'camera', 'Attractions'],
      ['manage.html?entity=hotels', 'building', 'Hotels'], ['manage.html?entity=rooms', 'door-open', 'Hotel rooms'],
      ['manage.html?entity=restaurants', 'cup-hot', 'Restaurants'], ['manage.html?entity=events', 'calendar-event', 'Events'],
      ['manage.html?entity=categories', 'tags', 'Categories']]],
    ['Travel agencies', [['manage.html?entity=agencies', 'briefcase', 'Agencies'], ['manage.html?entity=agency_services', 'map', 'Coverage & prices'],
      ['manage.html?entity=agency_availability', 'calendar-check', 'Availability']]],
    ['Operations', [['manage.html?entity=users', 'people', 'Tourists & users'], ['bookings.html', 'ticket-perforated', 'Bookings'],
      ['payments.html', 'credit-card', 'Payments'], ['reviews.html', 'chat-square-text', 'Review monitoring']]],
    ['Database', [['views.html', 'table', 'SQL views'], ['audit.html', 'journal-text', 'Audit log']]],
  ];

  function render(pageTitle, actionsHtml = '') {
    const here = location.pathname.split('/').pop() + location.search;
    const u = Auth.user();
    const shell = document.createElement('div');
    shell.className = 'admin-shell';
    shell.innerHTML = `<aside class="admin-side" aria-label="Admin navigation">
        <a class="brand" href="index.html"><span class="brand-mark" style="display:inline-grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--marigold);color:var(--ink)"><i class="bi bi-compass"></i></span>Admin console</a>
        ${NAV.map(([g, links]) => `<div class="group">${g}</div>` + links.map(([href, i, l]) =>
          `<a class="link ${here === href || (href === 'index.html' && here === '') ? 'active' : ''}" href="${href}"><i class="bi bi-${i}"></i>${l}</a>`).join('')).join('')}
        <div class="group">Site</div><a class="link" href="../index.html" target="_blank" rel="noopener"><i class="bi bi-box-arrow-up-right"></i>Tourist portal</a>
        <a class="link" href="#" id="adminLogout"><i class="bi bi-box-arrow-right"></i>Log out</a>
      </aside>
      <div class="admin-main"><div class="admin-top"><h1 id="adminTitle">${UI.esc(pageTitle)}</h1>
        <div class="d-flex align-items-center gap-2">${actionsHtml}<span class="text-soft small d-none d-md-inline"><i class="bi bi-shield-lock"></i> ${UI.esc(u ? u.full_name : '')}</span></div></div>
        <div class="admin-body" id="adminBody"></div></div>`;
    const main = document.getElementById('main');
    document.body.prepend(shell);
    shell.querySelector('#adminBody').appendChild(main);
    main.hidden = false;
    shell.querySelector('#adminLogout').onclick = (e) => { e.preventDefault(); Auth.logout(); };
  }
  return { guard: () => Auth.requireAdmin(), render };
})();
