/* Trip detail: day-wise itinerary builder, estimated cost, best travel agency, bookings */
(async () => {
  if (!Auth.require()) return;
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let trip, dest;

  async function load() {
    try { trip = await API.get(`/trips/${id}`); }
    catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
    if (!dest) dest = await API.get(`/destinations/${trip.destination_id}`);
    render();
  }

  const COLORS = ['#0F6E78', '#F2A007', '#B4235A', '#1E2148'];
  function costPanel(est) {
    const total = Math.max(est.total, est.budget);
    const bar = est.breakdown.map((b, i) => `<i style="width:${100 * b.amount / total}%;background:${COLORS[i]}" title="${UI.esc(b.label)}"></i>`).join('');
    return `<div class="panel panel-pad mb-3">
      <div class="d-flex justify-content-between align-items-baseline"><h2 class="h5 mb-0">Estimated cost</h2>
        <span class="${est.within_budget ? 'text-success' : 'text-danger'} fw-semibold">${est.within_budget ? 'Within budget' : 'Over budget'}</span></div>
      <div class="display-font my-2" style="font-size:2rem">${UI.money(est.total)} <small class="text-soft fs-6">of ${UI.money(est.budget)}</small></div>
      <div class="budget-bar mb-3">${bar}</div>
      <table class="table table-sm money-table mb-0"><tbody>${est.breakdown.map((b, i) => `<tr><td><span class="legend-dot" style="background:${COLORS[i]}"></span>${UI.esc(b.label)}
        <div class="small text-soft">${UI.esc(b.note)}</div></td><td class="fw-semibold">${UI.money(b.amount)}</td></tr>`).join('')}
        <tr><td class="fw-bold">${est.remaining >= 0 ? 'Left over' : 'Over by'}</td><td class="fw-bold ${est.remaining >= 0 ? 'text-success' : 'text-danger'}">${UI.money(Math.abs(est.remaining))}</td></tr></tbody></table></div>`;
  }

  function dayCol(d) {
    const stops = d.items.map((it) => `<div class="stop"><span class="time">${UI.time(it.start_time) || '--:--'}</span>
        <div><div class="name">${UI.esc(it.name)}</div><div class="sub">${UI.title(it.item_type)}${it.subtitle ? ' · ' + UI.esc(it.subtitle) : ''}
          · ${Number(it.estimated_cost) ? UI.money(it.estimated_cost) + ' pp' : 'Free'}</div></div>
        <div class="actions"><button class="btn btn-sm btn-ghost" data-remove="${it.item_id}" aria-label="Remove ${UI.esc(it.name)}"><i class="bi bi-trash"></i></button></div></div>`).join('');
    return `<div class="col-md-6"><div class="day-col h-100 d-flex flex-column">
      <div class="day-head"><h3>Day ${d.day_number}</h3><span class="text-soft small">${UI.date(d.plan_date, { weekday: 'short', day: 'numeric', month: 'short' })}</span></div>
      <div class="flex-grow-1">${stops || '<p class="text-soft small p-3 mb-0">Nothing planned yet.</p>'}</div>
      <div class="p-2 border-top"><button class="btn btn-sm btn-outline-primary w-100" data-add="${d.day_number}" data-date="${d.plan_date}"><i class="bi bi-plus-lg"></i> Add to day ${d.day_number}</button></div></div></div>`;
  }

  function render() {
    document.title = `${trip.title} | Smart Tourism`;
    const past = trip.end_date < UI.isoDate();
    box.innerHTML = `
    <div class="page-head"><div class="container d-flex flex-wrap justify-content-between align-items-end gap-3">
      <div><a class="small" href="trip-planner.html"><i class="bi bi-arrow-left"></i> My trips</a>
        <h1 class="mt-1">${UI.esc(trip.title)} ${UI.status(trip.status)}</h1>
        <p><i class="bi bi-geo-alt"></i> <a href="destination.html?id=${trip.destination_id}">${UI.esc(trip.destination)}</a>, ${UI.esc(trip.state)} ·
          ${UI.date(trip.start_date)} - ${UI.date(trip.end_date)} · <strong>${UI.plural(trip.duration_days, 'day')}</strong> · ${UI.plural(trip.travelers, 'traveller')}</p></div>
      <div class="d-flex gap-2"><button class="btn btn-ghost" id="editBtn"><i class="bi bi-pencil"></i> Edit trip</button>
        <button class="btn btn-ghost text-danger" id="delBtn"><i class="bi bi-trash"></i></button></div></div></div>
    <div class="container section-tight"><div class="row g-4">
      <div class="col-lg-8">
        <h2 class="h4">Day-wise itinerary</h2>
        ${past ? '<div class="alert alert-secondary">This trip is in the past - the itinerary is read-only.</div>' : ''}
        <div class="row g-3" id="days">${trip.itinerary.map(dayCol).join('')}</div>
        ${past ? '' : `<form class="panel panel-pad mt-3" id="journey">
          <h2 class="h5">Transport & local charges</h2>
          <div class="row g-2">
            <label class="col-sm-6">Add to itinerary<select class="form-select" name="kind"><option>Train</option><option>Flight</option><option>Local charge</option></select></label>
            <label class="col-sm-6">Travel day<select class="form-select" name="day">${trip.itinerary.map(d => `<option value="${d.day_number}">Day ${d.day_number} · ${UI.date(d.plan_date)}</option>`).join('')}</select></label>
            <label class="col-sm-4" id="legWrap"><span id="legLabel">From (departure city or station)</span><input class="form-control" name="origin" required maxlength="50"></label>
            <label class="col-sm-4" id="destWrap">To (destination)<input class="form-control" value="${UI.esc(trip.city)}" readonly></label>
            <label class="col-sm-4">Quote per person (₹)<input class="form-control" name="fare" type="number" required min="0" max="999999" step="0.01"></label>
            <label class="col-12" id="serviceLabel">Train or flight number (optional)<input class="form-control" name="service" maxlength="15"></label>
          </div>
          <p class="small text-soft mt-2" id="routeAdvice"></p>
          <a id="compareTravel" target="_blank" rel="noopener noreferrer"></a>
          <button class="btn btn-primary ms-2">Save to itinerary</button></form>`}
        <h2 class="h4 mt-4">Bookings for this trip</h2>
        <div id="tripBookings">${trip.bookings.length ? trip.bookings.map((b) => `<div class="panel p-3 mb-2 d-flex flex-wrap justify-content-between gap-2 align-items-center">
            <div><strong>${UI.esc(b.item_name)}</strong><div class="small text-soft">${UI.title(b.booking_type)} · ${UI.date(b.service_date)}</div></div>
            <div class="d-flex gap-2 align-items-center">${UI.status(b.booking_status)} ${UI.status(b.payment_status)}<span class="price">${UI.money(b.total_amount)}</span></div></div>`).join('')
          : '<p class="text-soft">No hotel or event bookings linked yet.</p>'}</div>
        <div class="panel panel-pad mt-2"><h3 class="h6">Stay options in ${UI.esc(trip.destination)}</h3><div class="row g-2">${dest.hotels.slice(0, 4).map((h) => `
          <div class="col-sm-6"><div class="border rounded p-2 d-flex justify-content-between align-items-center gap-2">
            <div><strong class="small">${UI.esc(h.name)}</strong><div class="small text-soft">${h.star_rating}★ · from ${UI.money(h.min_price)}</div></div>
            <a class="btn btn-sm btn-primary" href="hotel.html?id=${h.hotel_id}&trip_id=${trip.trip_id}&guests=${trip.travelers}&check_in=${trip.start_date}&check_out=${addDays(trip.end_date, trip.duration_days > 1 ? 0 : 1)}">Book</a></div></div>`).join('')}</div></div>
      </div>
      <div class="col-lg-4">
        ${costPanel(trip.estimate)}
        <div class="panel panel-pad" id="agencyBox">
          <h2 class="h5">Travel agency</h2>
          ${trip.agency_id ? `<p class="mb-2"><i class="bi bi-briefcase"></i> <button type="button" class="btn btn-link p-0 fw-semibold text-decoration-none align-baseline" data-agency-id="${trip.agency_id}">${UI.esc(trip.agency_name)} <i class="bi bi-info-circle small text-primary"></i></button> is handling this trip.</p>
            <button class="btn btn-sm btn-ghost" id="removeAgency">Remove agency</button>` : '<p class="text-soft mb-2">No agency selected yet.</p>'}
          ${past ? '' : `<button class="btn btn-primary w-100 mt-2" id="findAgency"><i class="bi bi-search"></i> Find the best available agency</button>`}
          <div id="agencyResult" class="mt-3"></div>
        </div>
      </div>
    </div></div>`;

    box.querySelectorAll('[data-remove]').forEach((b) => b.onclick = async () => {
      try { trip = (await API.del(`/itineraries/items/${b.dataset.remove}`)).trip; render(); UI.toast('Removed from itinerary'); }
      catch (e) { UI.fail(e); }
    });
    box.querySelectorAll('[data-add]').forEach((b) => b.onclick = () => addDialog(+b.dataset.add, b.dataset.date));
    const journey = document.getElementById('journey');
    if (journey) {
      const compare = document.getElementById('compareTravel');
      const updateLink = () => {
        const kind = journey.kind.value;
        const local = kind === 'Local charge';
        document.getElementById('serviceLabel').hidden = local;
        document.getElementById('destWrap').hidden = local;
        document.getElementById('legWrap').className = local ? 'col-sm-8' : 'col-sm-4';
        document.getElementById('legLabel').textContent = local ? 'Charge description' : 'From (departure city or station)';
        document.getElementById('routeAdvice').textContent = local
          ? 'Enter an extra such as parking or a peak-season surcharge. Divide group charges by the number of travellers.'
          : 'Check connections, availability and fare with the provider. Enter the fare you plan to pay.';
        compare.hidden = local;
        const date = trip.itinerary.find(d => d.day_number === Number(journey.day.value)).plan_date;
        const route = `from ${journey.origin.value.trim()} to ${trip.city} on ${date}`;
        compare.href = kind === 'Flight' ? 'https://www.google.com/travel/flights?q=' + encodeURIComponent('Flights ' + route)
          : 'https://www.google.com/search?q=' + encodeURIComponent('Indian Railways trains ' + route);
        compare.textContent = kind === 'Flight' ? 'Compare flights' : 'Find trains and connecting stations';
      };
      journey.oninput = updateLink;
      updateLink();
      journey.onsubmit = async e => {
        e.preventDefault();
        const kind = journey.kind.value;
        const origin = journey.origin.value.trim();
        if (!origin) return;
        const service = journey.service.value.trim();
        const description = kind === 'Local charge' ? origin : [service, origin + ' → ' + trip.city].filter(Boolean).join(' · ');
        try {
          const result = await UI.busy(journey.querySelector('button'), () => API.post('/itineraries', {
            trip_id: id, day: Number(journey.day.value), item_type: 'CUSTOM',
            custom_title: (kind + ' · ' + description).slice(0, 120), estimated_cost: Number(journey.fare.value)
          }));
          trip = result.trip; render(); UI.toast('Saved to your itinerary and budget');
        } catch (err) { UI.fail(err); }
      };
    }
    if (past) box.querySelectorAll('[data-add],[data-remove]').forEach((b) => { b.disabled = true; });
    document.getElementById('editBtn').onclick = editDialog;
    document.getElementById('delBtn').onclick = async () => {
      if (!await UI.confirmDialog('Delete this trip and its itinerary? Linked bookings must be cancelled first.', 'Delete trip')) return;
      try { await API.del(`/trips/${id}`); sessionStorage.setItem('st_flash', 'Trip deleted'); location.href = 'trip-planner.html'; }
      catch (e) { UI.fail(e); }
    };
    const fa = document.getElementById('findAgency');
    if (fa) fa.onclick = () => UI.busy(fa, findAgency);
    const ra = document.getElementById('removeAgency');
    if (ra) ra.onclick = async () => { try { trip = (await API.del(`/trips/${id}/agency`)).trip; render(); } catch (e) { UI.fail(e); } };
  }

  function addDays(iso, n) { const d = new Date(iso); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); }

  // ---------- add item dialog
  function addDialog(day, dayDate) {
    const planned = new Set(trip.itinerary.flatMap((d) => d.items.filter((i) => i.attraction_id).map((i) => i.attraction_id)));
    const events = dest.events.filter((e) => e.start_date <= dayDate && e.end_date >= dayDate);
    const row = (type, refId, name, sub, disabled) => `<button type="button" class="list-group-item list-group-item-action d-flex justify-content-between align-items-center"
        data-type="${type}" data-ref="${refId}" ${disabled ? 'disabled' : ''}><span><strong>${UI.esc(name)}</strong><br><span class="small text-soft">${sub}</span></span>
        <i class="bi bi-${disabled ? 'check2' : 'plus-circle'} text-primary"></i></button>`;
    const m = UI.modal(`Add to Day ${day} (${UI.date(dayDate)})`, `
      <div class="row g-2 mb-3"><div class="col-6"><label class="form-label" for="addTime">Start time</label><input class="form-control" type="time" id="addTime" value="10:00"></div></div>
      <ul class="nav nav-pills mb-3 small">${['Attractions', 'Events', 'Restaurants', 'Custom'].map((t, i) =>
        `<li class="nav-item"><button class="nav-link ${i ? '' : 'active'}" data-bs-toggle="pill" data-bs-target="#add-${t}" type="button">${t}</button></li>`).join('')}</ul>
      <div class="tab-content">
        <div class="tab-pane fade show active" id="add-Attractions"><div class="list-group">${dest.attractions.map((a) => row('ATTRACTION', a.attraction_id, a.name,
          `${UI.esc(a.category)} · ${Number(a.entry_fee) ? UI.money(a.entry_fee) : 'Free'} · ~${a.visit_hours}h${a.opening_time ? ` · opens ${UI.time(a.opening_time)}` : ''}`, planned.has(a.attraction_id))).join('')}</div></div>
        <div class="tab-pane fade" id="add-Events">${events.length ? `<div class="list-group">${events.map((e) => row('EVENT', e.event_id, e.name,
          `${UI.esc(e.venue || '')} · ${UI.time(e.start_time)} · ${Number(e.ticket_price) ? UI.money(e.ticket_price) : 'Free'}`)).join('')}</div>`
          : UI.empty('No events on this day', 'Events only appear on the days they are held.', 'calendar')}</div>
        <div class="tab-pane fade" id="add-Restaurants"><div class="list-group">${dest.restaurants.map((r) => row('RESTAURANT', r.restaurant_id, r.name,
          `${UI.esc(r.cuisine)} · ${UI.money(r.avg_cost_for_two)} for two`)).join('')}</div></div>
        <div class="tab-pane fade" id="add-Custom"><form id="customForm" novalidate>
          <label class="form-label" for="ct">What are you doing?</label><input class="form-control mb-2" id="ct" name="custom_title" placeholder="e.g. Train to Jaipur, shopping, rest" maxlength="120">
          <label class="form-label" for="cc">Estimated cost per person (₹)</label><input class="form-control mb-3" type="number" min="0" id="cc" name="estimated_cost" value="0">
          <button class="btn btn-primary w-100">Add custom stop</button></form></div>
      </div>`, 'modal-lg');
    const add = async (body, btn) => {
      try {
        const res = await UI.busy(btn, () => API.post('/itineraries', { trip_id: id, day, start_time: m.el.querySelector('#addTime').value, ...body }));
        trip = res.trip; m.close(); render(); UI.toast(`Added to Day ${day}`);
      } catch (e) { UI.fail(e); }
    };
    m.el.querySelectorAll('[data-type]').forEach((b) => b.onclick = () => add({ item_type: b.dataset.type, ref_id: +b.dataset.ref }, b));
    m.el.querySelector('#customForm').addEventListener('submit', (e) => {
      e.preventDefault();
      add({ item_type: 'CUSTOM', ...UI.formData(e.target) }, e.target.querySelector('button'));
    });
  }

  // ---------- edit trip dialog
  function editDialog() {
    const m = UI.modal('Edit trip', `<form novalidate>
      <label class="form-label" for="et">Trip name</label><input class="form-control mb-2" id="et" name="title" value="${UI.esc(trip.title)}">
      <div class="row g-2 mb-2"><div class="col-6"><label class="form-label" for="es">Start</label><input class="form-control" type="date" id="es" name="start_date" value="${trip.start_date}"></div>
        <div class="col-6"><label class="form-label" for="ee">End</label><input class="form-control" type="date" id="ee" name="end_date" value="${trip.end_date}"></div></div>
      <div class="row g-2 mb-2"><div class="col-6"><label class="form-label" for="eb">Budget (₹)</label><input class="form-control" type="number" id="eb" name="budget" value="${trip.budget}"></div>
        <div class="col-6"><label class="form-label" for="ep">Travellers</label><input class="form-control" type="number" id="ep" name="travelers" value="${trip.travelers}"></div></div>
      <label class="form-label" for="est">Status</label><select class="form-select mb-3" id="est" name="status">${['PLANNED', 'BOOKED', 'COMPLETED', 'CANCELLED'].map((s) =>
        `<option ${s === trip.status ? 'selected' : ''} value="${s}">${UI.title(s)}</option>`).join('')}</select>
      <button class="btn btn-primary w-100">Save</button></form>`);
    const f = m.el.querySelector('form');
    f.addEventListener('submit', async (e) => {
      e.preventDefault();
      try { trip = (await UI.busy(f.querySelector('button'), () => API.put(`/trips/${id}`, UI.formData(f)))).trip; m.close(); render(); UI.toast('Trip updated'); }
      catch (err) { UI.showErrors(f, err); }
    });
  }

  // ---------- best agency
  async function findAgency() {
    const out = document.getElementById('agencyResult');
    try {
      const r = await API.get(`/trips/${id}/agencies`);
      if (!r.ranking.length) {
        out.innerHTML = UI.empty('No agency available', 'No agency covers this destination with a free slot on your dates.', 'briefcase') +
          (r.ineligible.length ? `<ul class="reason-list neg small">${r.ineligible.map((a) => `<li>${UI.esc(a.name)}: ${UI.esc(a.reasons.join(', '))}</li>`).join('')}</ul>` : '');
        return;
      }
      out.innerHTML = `<p class="small">${UI.esc(r.summary)}</p>` + r.ranking.map((a) => `
        <div class="border rounded p-2 mb-2 ${a.rank === 1 ? 'border-primary' : ''}">
          <div class="d-flex align-items-center gap-2"><span class="rank-badge ${a.rank === 1 ? 'gold' : ''}">${a.rank}</span>
            <div class="flex-grow-1"><button type="button" class="btn btn-link p-0 fw-semibold text-decoration-none text-start" data-agency-id="${a.agency_id}">${UI.esc(a.name)} <i class="bi bi-info-circle small text-primary"></i></button><div class="small text-soft">${UI.money(a.estimated_cost)} · ${a.rating}★</div></div>
            <strong>${a.score_pct}%</strong></div>
          <details class="mt-2 small"><summary>Why this score?</summary><div class="mt-2">${UI.factors(a.breakdown)}${UI.reasons(a.breakdown)}</div></details>
          ${trip.agency_id === a.agency_id ? '<span class="status status-Confirmed mt-2">Selected</span>'
            : `<button class="btn btn-sm ${a.rank === 1 ? 'btn-primary' : 'btn-ghost'} w-100 mt-2" data-choose="${a.agency_id}">Choose ${UI.esc(a.name)}</button>`}</div>`).join('') +
        (r.ineligible.length ? `<details class="small"><summary>Not eligible (${r.ineligible.length})</summary><ul class="reason-list neg mt-2">${r.ineligible.map((a) =>
          `<li><strong>${UI.esc(a.name)}</strong>: ${UI.esc(a.reasons.join(', '))}</li>`).join('')}</ul></details>` : '');
      out.querySelectorAll('[data-choose]').forEach((b) => b.onclick = async () => {
        try { trip = (await UI.busy(b, () => API.post(`/trips/${id}/agency`, { agency_id: +b.dataset.choose }))).trip; render(); UI.toast('Agency booked for your dates'); }
        catch (e) { UI.fail(e); }
      });
    } catch (e) { out.innerHTML = UI.errorBox(e.message); }
  }

  load();
})();
