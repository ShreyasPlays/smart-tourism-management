/* Trip planner: list trips, create a trip (budget + duration) */
(async () => {
  if (!Auth.require()) return;
  const form = document.getElementById('tripForm');
  const list = document.getElementById('trips');
  let trips = [], filter = 'upcoming';

  await destinationOptions(form.destination_id, 'Choose a destination');
  const p = UI.params();
  if (p.destination_id) form.destination_id.value = p.destination_id;
  form.start_date.min = form.end_date.min = UI.isoDate();
  form.start_date.value = UI.isoDate(14); form.end_date.value = UI.isoDate(17);
  const dur = () => {
    const s = new Date(form.start_date.value), e = new Date(form.end_date.value);
    const n = Math.round((e - s) / 864e5) + 1;
    form.end_date.min = form.start_date.value;
    document.getElementById('duration').textContent = n > 0 ? `Duration: ${n} day${n > 1 ? 's' : ''}, ${Math.max(n - 1, 0)} night${n === 2 ? '' : 's'}` : 'End date must be after the start date';
  };
  form.addEventListener('input', dur); dur();

  function render() {
    const rows = trips.filter((t) => filter === 'all' || (filter === 'past' ? t.is_past : !t.is_past));
    if (!rows.length) {
      list.innerHTML = UI.empty(filter === 'past' ? 'No past trips' : 'No trips yet', 'Create your first trip using the form, or let the planner suggest one.', 'map');
      return;
    }
    list.innerHTML = rows.map((t) => {
      const s = new Date(t.start_date);
      const used = t.budget ? Math.min(100, Math.round(100 * (t.itinerary_cost + t.booked_amount) / t.budget)) : 0;
      return `<a class="ticket mb-3 text-reset text-decoration-none" href="trip.html?id=${t.trip_id}">
        <div class="ticket-main"><div class="d-flex justify-content-between gap-2 flex-wrap">
          <div class="ticket-route">${UI.esc(t.title)}</div>${UI.status(t.status)}</div>
          <div class="text-soft"><i class="bi bi-geo-alt"></i> ${UI.esc(t.destination)}, ${UI.esc(t.state)}</div>
          <div class="ticket-fields"><div><span>Duration</span><strong>${t.duration_days} days</strong></div>
            <div><span>Travellers</span><strong>${t.travelers}</strong></div><div><span>Budget</span><strong>${UI.money(t.budget)}</strong></div>
            <div><span>Planned stops</span><strong>${t.planned_items}</strong></div>
            <div><span>Agency</span><strong>${UI.esc(t.agency_name || '-')}</strong></div></div>
          <div class="progress mt-2" style="height:6px" title="${used}% of budget committed"><div class="progress-bar" style="width:${used}%"></div></div></div>
        <div class="ticket-stub"><div><div class="ticket-date">${s.getDate()}</div><div class="ticket-month">${s.toLocaleString('en-IN', { month: 'short', year: 'numeric' })}</div></div></div></a>`;
    }).join('');
  }
  async function load() {
    list.innerHTML = UI.loader();
    try { trips = await API.get('/trips'); render(); } catch (e) { list.innerHTML = UI.errorBox(e.message); }
  }
  document.querySelectorAll('[data-f]').forEach((b) => b.onclick = () => {
    document.querySelectorAll('[data-f]').forEach((x) => x.classList.remove('active'));
    b.classList.add('active'); filter = b.dataset.f; render();
  });
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const res = await UI.busy(form.querySelector('button'), () => API.post('/trips', UI.formData(form)));
      sessionStorage.setItem('st_flash', 'Trip created - now add places to each day.');
      location.href = `trip.html?id=${res.trip_id}`;
    } catch (err) { UI.showErrors(form, err); }
  });
  load();
})();
