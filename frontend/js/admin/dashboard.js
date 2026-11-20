/* Admin analytics dashboard - every number comes from SQL (views + aggregates) */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('Tourism analytics', '<button class="btn btn-sm btn-ghost" onclick="location.reload()"><i class="bi bi-arrow-clockwise"></i> Refresh</button>');
  let d;
  try { d = await API.get('/admin/analytics'); }
  catch (e) { document.getElementById('kpis').innerHTML = `<div class="col-12">${UI.errorBox(e.message)}</div>`; return; }

  const s = d.summary;
  document.getElementById('kpis').innerHTML = [
    ['wallet2', UI.money(s.revenue), 'Revenue (successful payments)'], ['hourglass-split', UI.money(s.pending_payments), 'Pending payments'],
    ['ticket-perforated', s.bookings, 'Total bookings'], ['people', s.tourists, 'Registered tourists'],
    ['map', s.trips, 'Trips planned'], ['star', s.avg_rating, `Avg rating (${s.reviews} reviews)`],
  ].map(([i, v, l]) => `<div class="col-6 col-md-4 col-xl-2"><div class="kpi"><i class="bi bi-${i} text-primary"></i><div class="v">${v}</div><div class="l">${l}</div></div></div>`).join('');

  const C = { ink: '#1E2148', peacock: '#0F6E78', marigold: '#F2A007', rani: '#B4235A', soft: '#4A4E72', ok: '#1D7A46' };
  const PAL = [C.peacock, C.marigold, C.rani, C.ink, '#7A3E1D', '#1F5E3A', '#5B2263', '#9C3B0E', '#2A3557', '#8B1F47', '#4A4A16'];
  Chart.defaults.font.family = 'Figtree, system-ui, sans-serif';
  Chart.defaults.color = C.soft;
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
  const rupees = (v) => '₹' + Number(v).toLocaleString('en-IN');
  const opts = (extra = {}) => ({ responsive: true, maintainAspectRatio: false, ...extra });

  const months = d.monthly.map((m) => new Date(m.month + '-01').toLocaleString('en-IN', { month: 'short', year: '2-digit' }));
  new Chart(document.getElementById('trendChart'), {
    data: { labels: months, datasets: [
      { type: 'bar', label: 'Hotel bookings', data: d.monthly.map((m) => m.hotel_bookings), backgroundColor: C.peacock, stack: 'b', yAxisID: 'y' },
      { type: 'bar', label: 'Event bookings', data: d.monthly.map((m) => m.event_bookings), backgroundColor: C.marigold, stack: 'b', yAxisID: 'y' },
      { type: 'line', label: 'Revenue', data: d.monthly.map((m) => m.revenue), borderColor: C.rani, backgroundColor: C.rani, tension: .3, yAxisID: 'y1' },
    ] },
    options: opts({ interaction: { mode: 'index', intersect: false },
      scales: { y: { stacked: true, title: { display: true, text: 'Bookings' }, beginAtZero: true },
        y1: { position: 'right', grid: { drawOnChartArea: false }, ticks: { callback: rupees }, beginAtZero: true } },
      plugins: { tooltip: { callbacks: { label: (c) => c.dataset.yAxisID === 'y1' ? `Revenue: ${rupees(c.raw)}` : `${c.dataset.label}: ${c.raw}` } } } }),
  });
  new Chart(document.getElementById('statusChart'), {
    type: 'doughnut',
    data: { labels: d.booking_status.map((x) => UI.title(x.status)), datasets: [{ data: d.booking_status.map((x) => x.bookings),
      backgroundColor: d.booking_status.map((x) => ({ CONFIRMED: C.ok, COMPLETED: C.ink, CANCELLED: C.rani }[x.status] || C.marigold)) }] },
    options: opts({ plugins: { legend: { position: 'bottom' } }, cutout: '62%' }),
  });
  new Chart(document.getElementById('revenueChart'), {
    type: 'bar',
    data: { labels: d.revenue_by_destination.map((x) => x.destination), datasets: [{ label: 'Revenue', data: d.revenue_by_destination.map((x) => x.revenue), backgroundColor: C.peacock }] },
    options: opts({ indexAxis: 'y', plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => rupees(c.raw) } } }, scales: { x: { ticks: { callback: rupees } } } }),
  });
  new Chart(document.getElementById('ageChart'), {
    type: 'bar',
    data: { labels: d.spending.by_age_group.map((x) => x.age_group), datasets: [
      { label: 'Total spent', data: d.spending.by_age_group.map((x) => x.total_spent), backgroundColor: C.marigold },
      { label: 'Average per tourist', data: d.spending.by_age_group.map((x) => x.avg_spent), backgroundColor: C.ink }] },
    options: opts({ scales: { y: { ticks: { callback: rupees } } }, plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${rupees(c.raw)}` } } } }),
  });
  new Chart(document.getElementById('methodChart'), {
    type: 'pie',
    data: { labels: d.payment_methods.map((x) => x.method), datasets: [{ data: d.payment_methods.map((x) => x.amount), backgroundColor: PAL }] },
    options: opts({ plugins: { legend: { position: 'bottom' }, tooltip: { callbacks: { label: (c) => `${c.label}: ${rupees(c.raw)}` } } } }),
  });
  new Chart(document.getElementById('interestChart'), {
    type: 'bar',
    data: { labels: d.category_interest.map((x) => x.category), datasets: [{ label: 'Tourists interested', data: d.category_interest.map((x) => x.tourists), backgroundColor: PAL }] },
    options: opts({ plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }),
  });

  document.getElementById('popular').innerHTML = `<table class="table table-sm admin-table mb-0"><thead><tr><th>#</th><th>Destination</th><th>Rating</th><th>Trips</th><th>Hotel bookings</th><th class="text-end">Revenue</th><th class="text-end">Index</th></tr></thead><tbody>
    ${d.popular_destinations.map((p, i) => `<tr><td>${i + 1}</td><td class="fw-semibold">${UI.esc(p.name)}<div class="small text-soft">${UI.esc(p.state)}</div></td><td>${UI.rating(p.avg_rating, p.review_count)}</td>
      <td>${p.trips_planned}</td><td>${p.hotel_bookings}</td><td class="text-end">${UI.money(p.hotel_revenue)}</td><td class="text-end fw-bold">${p.popularity_index}</td></tr>`).join('')}</tbody></table>`;
  const mini = (rows, f) => `<ol class="list-unstyled mb-0">${rows.map((r, i) => `<li class="d-flex justify-content-between gap-2 py-2 border-bottom"><span><span class="rank-badge ${i ? '' : 'gold'} me-2">${i + 1}</span>${f(r)}</span></li>`).join('')}</ol>`;
  document.getElementById('topHotels').innerHTML = mini(d.top_hotels, (h) => `<strong>${UI.esc(h.name)}</strong> <span class="small text-soft">${UI.esc(h.destination)}</span> ${UI.rating(h.avg_rating, h.review_count)}`);
  document.getElementById('topAttractions').innerHTML = mini(d.top_attractions, (a) => `<strong>${UI.esc(a.name)}</strong> <span class="small text-soft">${UI.esc(a.destination)}</span> ${UI.rating(a.avg_rating, a.review_count)}`);
  document.getElementById('spenders').innerHTML = mini(d.spending.top_spenders, (t) => `<strong>${UI.esc(t.full_name)}</strong> <span class="small text-soft">${UI.esc(t.age_group)} · ${t.bookings} bookings</span> <span class="price">${UI.money(t.total_spent)}</span>`) +
    `<p class="small text-soft mt-2 mb-0">Average spend per tourist: ${UI.money(d.spending.overall.avg_per_tourist)} · average booking ${UI.money(d.spending.overall.avg_booking_value)}</p>`;
  document.getElementById('agencies').innerHTML = `<table class="table table-sm admin-table mb-0"><thead><tr><th>Rank</th><th>Agency</th><th>Rating</th><th>Destinations</th><th>Upcoming slots</th><th class="text-end">Score</th></tr></thead><tbody>
    ${d.agency_ranking.map((a) => `<tr><td>${a.agency_rank}</td><td class="fw-semibold">${UI.esc(a.name)}</td><td>${a.rating}</td><td>${a.destinations_covered}</td><td>${a.upcoming_slots}</td><td class="text-end">${(a.ranking_score * 100).toFixed(1)}</td></tr>`).join('')}</tbody></table>
    <p class="small text-soft mt-2 mb-0">From view Travel_Agency_Ranking (general quality). Trip-specific matching also checks dates, price and fit.</p>`;
})();
