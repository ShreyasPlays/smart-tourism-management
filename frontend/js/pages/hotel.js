/* Hotel detail: room types & pricing, live availability check, room booking */
(async () => {
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let h;
  try { h = await API.get(`/hotels/${id}`); } catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
  document.title = `${h.name} | Smart Tourism`;
  const pre = UI.params();
  box.innerHTML = `
  <div class="container pt-4">${UI.cover('Hotel', '★'.repeat(h.star_rating) + ' hotel', true)}</div>
  <div class="container section-tight"><div class="row g-4">
    <div class="col-lg-7">
      <nav aria-label="breadcrumb"><ol class="breadcrumb small mb-1"><li class="breadcrumb-item"><a href="destination.html?id=${h.destination_id}">${UI.esc(h.destination)}</a></li>
        <li class="breadcrumb-item active">${UI.esc(h.name)}</li></ol></nav>
      <h1 class="mb-1">${UI.esc(h.name)}</h1>
      <div class="mb-2">${UI.stars(h.star_rating)} <span class="text-soft small ms-1">${h.star_rating}-star</span> <span class="ms-3">${UI.rating(h.avg_rating, h.review_count)}</span></div>
      <p class="text-soft"><i class="bi bi-geo-alt"></i> ${UI.esc(h.address || h.city)} ${h.phone ? ` · <i class="bi bi-telephone"></i> ${UI.esc(h.phone)}` : ''}</p>
      <p class="measure">${UI.esc(h.description || '')}</p>
      <h2 class="h5 mt-4">Room types</h2>
      <div class="table-responsive panel"><table class="table mb-0 align-middle">
        <thead><tr><th>Room</th><th>Guests</th><th>Availability</th><th class="text-end">Per night</th></tr></thead>
        <tbody>${h.rooms.map((r) => `<tr><td class="fw-semibold">${r.room_type}</td><td><i class="bi bi-people"></i> ${r.capacity}</td>
          <td>${UI.status(r.availability_status)} <span class="text-soft small">${r.available_rooms} of ${r.total_rooms} free</span></td>
          <td class="text-end price">${UI.money(r.price_per_night)}</td></tr>`).join('')}</tbody></table></div>
    </div>
    <div class="col-lg-5"><div class="panel panel-pad sticky-side">
      <h2 class="h5">Book a room</h2>
      <form id="bookForm" novalidate>
        <div class="row g-2">
          <div class="col-6"><label class="form-label" for="check_in">Check-in</label><input class="form-control" type="date" id="check_in" name="check_in" required></div>
          <div class="col-6"><label class="form-label" for="check_out">Check-out</label><input class="form-control" type="date" id="check_out" name="check_out" required></div>
          <div class="col-12"><label class="form-label" for="room_id">Room type</label><select class="form-select" id="room_id" name="room_id"></select></div>
          <div class="col-6"><label class="form-label" for="rooms">Rooms</label><input class="form-control" type="number" min="1" max="10" id="rooms" name="rooms" value="1"></div>
          <div class="col-6"><label class="form-label" for="guests">Guests</label><input class="form-control" type="number" min="1" max="40" id="guests" name="guests" value="2"></div>
          <div class="col-12"><label class="form-label" for="trip_id">Link to trip (optional)</label><select class="form-select" id="trip_id" name="trip_id"><option value="">No trip</option></select></div>
          <label class="col-6">Preferred room<select class="form-select" id="preferredRoom"><option value="">Any type</option>${h.rooms.map(r => `<option>${UI.esc(r.room_type)}</option>`).join('')}</select></label>
          <label class="col-6">Max ₹ per room/night<input type="number" min="0" class="form-control" id="nightBudget" placeholder="Any budget"></label>
          <div id="matches" class="col-12" aria-live="polite"></div>
        </div>
        <div class="my-3 p-3 rounded" style="background:var(--mist)" id="quote"><span class="text-soft">Choose dates to see the price.</span></div>
        <button class="btn btn-accent w-100 btn-lg" id="bookBtn">Reserve & pay</button>
        <p class="small text-soft mt-2 mb-0"><i class="bi bi-shield-check"></i> The room is locked for you in a database transaction - no double booking.</p>
      </form>
    </div></div>
  </div>
  <h2 class="h4 mt-4">Guest reviews</h2><div id="reviews"></div></div>`;

  const form = document.getElementById('bookForm');
  if (+pre.guests >= 1 && +pre.guests <= 40) form.guests.value = +pre.guests;
  form.check_in.min = UI.isoDate(); form.check_in.value = pre.check_in || UI.isoDate(7);
  form.check_out.value = pre.check_out || UI.isoDate(9);
  form.room_id.innerHTML = h.rooms.map((r) => `<option value="${r.room_id}" ${r.available_rooms ? '' : 'disabled'}>${r.room_type} - ${UI.money(r.price_per_night)}/night${r.available_rooms ? '' : ' (sold out)'}</option>`).join('');
  const firstFree = h.rooms.find((r) => r.available_rooms);
  if (firstFree) form.room_id.value = firstFree.room_id;
  if (Auth.loggedIn()) {
    try {
      const trips = (await API.get('/trips')).filter((t) => t.destination_id === h.destination_id && !t.is_past);
      trips.forEach((t) => form.trip_id.insertAdjacentHTML('beforeend', `<option value="${t.trip_id}">${UI.esc(t.title)} (${UI.date(t.start_date)})</option>`));
      if (pre.trip_id) form.trip_id.value = pre.trip_id;
    } catch (e) { /* not critical */ }
  }

  const quoteEl = document.getElementById('quote');
  const matches = document.getElementById('matches');
  const bookBtn = document.getElementById('bookBtn');
  let revision = 0;
  async function quote() {
    const current = ++revision;
    const d = UI.formData(form);
    bookBtn.disabled = true;
    matches.replaceChildren();
    form.check_out.min = d.check_in;
    if (!d.check_in || !d.check_out || d.check_out <= d.check_in) { quoteEl.innerHTML = '<span class="text-danger">Check-out must be after check-in.</span>'; return; }
    try {
      const q = await API.get(`/hotels/${id}/availability`, { check_in: d.check_in, check_out: d.check_out, rooms: d.rooms });
      if (current !== revision) return;
      const type = document.getElementById('preferredRoom').value;
      const limit = document.getElementById('nightBudget').value;
      const eligible = q.options.filter(r => r.can_book && r.capacity * q.rooms >= +d.guests);
      const preferred = eligible.filter(r => (!type || type === r.room_type) && (limit === '' || r.price_per_night <= +limit))
        .sort((a, b) => a.price_per_night - b.price_per_night || a.capacity - b.capacity);
      const best = preferred[0];
      const choice = r => `<button type="button" class="btn btn-sm btn-outline-primary me-1 mb-1" data-room="${r.room_id}">${UI.esc(r.room_type)} · ${UI.money(r.quote)} total</button>`;
      const others = eligible.filter(r => r !== best);
      matches.innerHTML = best ? `<strong>Recommended for your stay</strong><p class="small mb-1">Lowest price matching your preferences and party size.</p>${choice(best)}`
        : '<p>No room matches all preferences. Try a different type, budget or room count.</p>';
      if (others.length) matches.innerHTML += '<div class="small mt-2 mb-1">Available alternatives</div>' + others.map(choice).join('');
      matches.querySelectorAll('[data-room]').forEach(btn => btn.onclick = () => { form.room_id.value = btn.dataset.room; quote(); });
      const opt = q.options.find((o) => o.room_id === +d.room_id);
      if (!opt) { quoteEl.textContent = 'No room available to reserve.'; return; }
      if (opt.capacity * q.rooms < +d.guests) { quoteEl.textContent = 'Select more rooms or a room type that fits your group.'; return; }
      bookBtn.disabled = !opt.can_book;
      quoteEl.innerHTML = opt.can_book
        ? `<div class="d-flex justify-content-between"><span>${UI.money(opt.price_per_night)} × ${q.nights} night${q.nights > 1 ? 's' : ''} × ${q.rooms} room${q.rooms > 1 ? 's' : ''}</span><strong class="price">${UI.money(opt.quote)}</strong></div>
           <div class="small text-soft mt-1">${opt.available_rooms} room(s) of this type available</div>`
        : `<span class="text-danger fw-semibold">Only ${opt.available_rooms} room(s) of this type left.</span>`;
    } catch (e) { if (current === revision) quoteEl.innerHTML = `<span class="text-danger">${UI.esc(e.message)}</span>`; }
  }
  form.addEventListener('change', quote);
  quote();

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!Auth.require()) return;
    const d = UI.formData(form);
    if (!d.trip_id) delete d.trip_id;
    try {
      const res = await UI.busy(document.getElementById('bookBtn'), () => API.post('/bookings/hotel', d));
      sessionStorage.setItem('st_flash', `Room reserved (booking #${res.booking_id}). Complete the payment.`);
      location.href = `payments.html?payment_id=${res.payment_id}`;
    } catch (err) { UI.showErrors(form, err); quote(); }
  });
  UI.reviews(document.getElementById('reviews'), 'HOTEL', id);
})();
