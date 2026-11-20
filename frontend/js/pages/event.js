/* Event detail: dates, ticket information and ticket booking */
(async () => {
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let ev;
  try { ev = await API.get(`/events/${id}`); } catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
  document.title = `${ev.name} | Smart Tourism`;
  const ended = ev.end_date < UI.isoDate();
  const soldOut = ev.tickets_available <= 0;
  box.innerHTML = `
  <div class="container pt-4">${UI.cover(ev.category, ev.category, true)}</div>
  <div class="container section-tight"><div class="row g-4">
    <div class="col-lg-7">
      <nav aria-label="breadcrumb"><ol class="breadcrumb small mb-1"><li class="breadcrumb-item"><a href="destination.html?id=${ev.destination_id}">${UI.esc(ev.destination)}</a></li>
        <li class="breadcrumb-item"><a href="events.html">Events</a></li><li class="breadcrumb-item active">${UI.esc(ev.name)}</li></ol></nav>
      <h1 class="mb-2">${UI.esc(ev.name)}</h1>
      <p class="measure">${UI.esc(ev.description || '')}</p>
      <dl class="kv"><dt>Dates</dt><dd>${UI.date(ev.start_date)}${ev.end_date !== ev.start_date ? ' - ' + UI.date(ev.end_date) : ''}</dd>
        <dt>Starts at</dt><dd>${UI.time(ev.start_time) || '-'}</dd><dt>Venue</dt><dd>${UI.esc(ev.venue || '-')}, ${UI.esc(ev.city)}</dd>
        <dt>Ticket price</dt><dd>${Number(ev.ticket_price) ? UI.money(ev.ticket_price) : 'Free entry (registration needed)'}</dd>
        <dt>Tickets left</dt><dd>${ev.tickets_available} of ${ev.total_tickets}</dd></dl>
    </div>
    <div class="col-lg-5"><div class="panel panel-pad sticky-side">
      <h2 class="h5">Book tickets</h2>
      ${ended ? UI.empty('This event has ended', '', 'calendar-x') : soldOut ? UI.empty('Sold out', 'All tickets have been booked.', 'ticket') : `
      <form id="bookForm" novalidate>
        <label class="form-label" for="tickets">Number of tickets</label>
        <input class="form-control mb-2" type="number" id="tickets" name="tickets" min="1" max="${Math.min(20, ev.tickets_available)}" value="1">
        <label class="form-label" for="trip_id">Link to trip (optional)</label>
        <select class="form-select mb-3" id="trip_id" name="trip_id"><option value="">No trip</option></select>
        <div class="d-flex justify-content-between p-3 rounded mb-3" style="background:var(--mist)"><span>Total</span><strong class="price" id="total"></strong></div>
        <button class="btn btn-accent w-100 btn-lg" id="bookBtn">Reserve tickets</button>
        <button class="btn btn-ghost w-100 mt-2" type="button" id="addBtn"><i class="bi bi-calendar-plus"></i> Add to itinerary</button>
      </form>`}
    </div></div>
  </div></div>`;
  const form = document.getElementById('bookForm');
  if (!form) return;
  const total = () => { document.getElementById('total').textContent = UI.money(ev.ticket_price * (+form.tickets.value || 0)); };
  form.tickets.oninput = total; total();
  if (Auth.loggedIn()) {
    try {
      (await API.get('/trips')).filter((t) => t.destination_id === ev.destination_id && !t.is_past)
        .forEach((t) => form.trip_id.insertAdjacentHTML('beforeend', `<option value="${t.trip_id}">${UI.esc(t.title)}</option>`));
    } catch (e) { /* ignore */ }
  }
  document.getElementById('addBtn').onclick = () => UI.addToTrip('EVENT', ev.event_id, ev.destination_id, ev.name);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!Auth.require()) return;
    const d = UI.formData(form);
    if (!d.trip_id) delete d.trip_id;
    try {
      const res = await UI.busy(document.getElementById('bookBtn'), () => API.post('/bookings/event', { ...d, event_id: id }));
      sessionStorage.setItem('st_flash', `Tickets reserved (booking #${res.booking_id}). Complete the payment.`);
      location.href = `payments.html?payment_id=${res.payment_id}`;
    } catch (err) { UI.showErrors(form, err); }
  });
})();
