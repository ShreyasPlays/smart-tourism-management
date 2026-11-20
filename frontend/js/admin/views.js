/* Admin: SQL view explorer - shows the five required views (+ helpers) live */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('SQL views');
  const DESC = {
    Tourist_Trip_Summary: 'One row per trip with derived duration, planned items, itinerary cost and booked amount (correlated subqueries + LEFT JOIN).',
    Hotel_Availability: 'Live room inventory per hotel and room type, with occupancy % and a CASE-based status.',
    Popular_Destinations: 'Destinations ranked by popularity, rating and real activity (trips + bookings) using derived tables.',
    Admin_Booking_Summary: 'Monthly bookings, cancellations and revenue by booking type (GROUP BY over the All_Bookings UNION view).',
    Travel_Agency_Ranking: 'General agency leaderboard with a weighted score and RANK() window function.',
    Tourist_Spending: 'Spending statistics per tourist with age group from the stored function fn_age_group().',
    All_Bookings: 'Hotel and event bookings combined with UNION ALL, joined to their payment.',
  };
  const picker = document.getElementById('viewPicker');
  const table = document.getElementById('table');
  picker.innerHTML = Object.keys(DESC).map((v, i) => `<button class="chip chip-light ${i ? '' : 'active'}" data-v="${v}">${v}</button>`).join('');
  async function show(v) {
    picker.querySelectorAll('[data-v]').forEach((b) => b.classList.toggle('active', b.dataset.v === v));
    document.getElementById('viewDesc').innerHTML = `<div class="panel p-3"><strong><code>${v}</code></strong> - ${DESC[v]}</div>`;
    table.innerHTML = `<tbody><tr><td>${UI.loader()}</td></tr></tbody>`;
    try {
      const d = await API.get(`/admin/views/${v}`);
      if (!d.rows.length) { table.innerHTML = `<tbody><tr><td>${UI.empty('View returned no rows')}</td></tr></tbody>`; return; }
      const cols = Object.keys(d.rows[0]);
      table.innerHTML = `<thead class="sticky-top bg-white"><tr>${cols.map((c) => `<th>${c}</th>`).join('')}</tr></thead>
        <tbody>${d.rows.map((r) => `<tr>${cols.map((c) => `<td>${UI.esc(r[c] ?? '')}</td>`).join('')}</tr>`).join('')}</tbody>`;
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }
  picker.querySelectorAll('[data-v]').forEach((b) => b.onclick = () => show(b.dataset.v));
  show('Tourist_Trip_Summary');
})();
