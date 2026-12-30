/* Recommendation results: age group, ranked destinations, attractions, itinerary,
   estimated budget, recommended hotel and best available travel agency (+ explanation) */
(async () => {
  if (!Auth.require()) return;
  const form = document.getElementById('recForm');
  const out = document.getElementById('results');
  const p = UI.params();

  const [me, cats, states] = await Promise.all([API.get('/auth/me'), UI.categories(), API.get('/states')]);
  await destinationOptions(form.destination_id, 'Let us choose');
  UI.fillSelect(form.state, states, null, null, 'Anywhere');
  form.start_date.min = UI.isoDate(); form.start_date.value = UI.isoDate(21);
  const mine = new Set(me.interests.map((i) => i.category_id));
  document.getElementById('interests').innerHTML = cats.map((c) => `<input type="checkbox" name="interests" value="${c.category_id}"
    id="i${c.category_id}" ${mine.has(c.category_id) ? 'checked' : ''}><label class="chip chip-light" for="i${c.category_id}"><i class="bi bi-${c.icon}"></i>${UI.esc(c.name)}</label>`).join('');
  if (p.destination_id) form.destination_id.value = p.destination_id;

  let last = null;

  function body() {
    const d = UI.formData(form);
    d.interests = [].concat(d.interests || []).map(Number);
    if (!d.destination_id) delete d.destination_id;
    if (!d.state) delete d.state;
    return d;
  }

  async function run(override = {}) {
    const req = { ...body(), ...override };
    out.innerHTML = UI.loader('Scoring destinations, attractions and agencies');
    try {
      last = await API.post('/recommendations', req);
      render(last);
      out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (e) {
      if (e.details && Object.keys(e.details).length) UI.showErrors(form, e);
      out.innerHTML = UI.errorBox(e.message);
    }
  }

  function destRow(d, chosenId) {
    return `<div class="panel p-3 mb-2 pick-card ${d.destination_id === chosenId ? 'selected' : ''}" data-dest="${d.destination_id}" tabindex="0" role="button"
        aria-label="Plan ${UI.esc(d.name)}">
      <div class="d-flex gap-3 align-items-center">
        <span class="rank-badge ${d.rank === 1 ? 'gold' : ''}">${d.rank}</span>
        <div class="flex-grow-1 min-w-0"><strong>${UI.esc(d.name)}</strong> <span class="text-soft small">${UI.esc(d.state)} · ${UI.esc(d.category)}</span>
          <div class="small ${d.within_budget ? 'text-success' : 'text-danger'}">Baseline ~${UI.money(d.estimated_cost.total)}</div></div>
        ${UI.scoreRing(d.score_pct)}</div>
      <details class="mt-2 small"><summary>Score breakdown</summary><div class="mt-2">${UI.factors(d.breakdown)}${UI.reasons(d.breakdown)}</div></details></div>`;
  }

  function render(r) {
    const d = r.recommended_destination, b = r.estimated_budget, ag = r.agency, h = r.recommended_hotel;
    const COLORS = ['#0F6E78', '#F2A007', '#B4235A', '#1E2148'];
    const totalBar = Math.max(b.core_total, b.budget);
    out.innerHTML = `
    <div class="row g-4">
      <div class="col-lg-4">
        <div class="panel panel-pad mb-3"><div class="d-flex align-items-center gap-3">
          <button type="button" class="btn btn-link p-0 border-0 position-relative" id="recAvatarBtn" title="Change avatar" aria-label="Change avatar">
            ${UI.avatar(me, 56)}
          </button>
          <div class="min-w-0"><div class="h5 mb-0 text-truncate">${UI.esc(r.tourist.name)}</div>
            <div class="small text-soft">${r.tourist.age} years${me.city ? ' · ' + UI.esc(me.city) : ''}</div>
            ${me.email ? `<div class="small text-soft text-truncate">${UI.esc(me.email)}</div>` : ''}</div></div>
          <div class="small mt-2">Interests: ${r.tourist.interests.map((i) => `<span class="badge text-bg-light">${UI.esc(i)}</span>`).join(' ') || 'none selected'}</div>
          <div class="small text-soft mt-2">${UI.date(r.request.start_date)} - ${UI.date(r.request.end_date)} · ${r.request.days} days · ${r.request.travelers} people · ${UI.money(r.request.budget)}</div></div>
        <h2 class="h5">Top destinations for you</h2>
        <p class="small text-soft">Click a destination to plan it.</p>
        ${r.destinations.map((x) => destRow(x, d.destination_id)).join('')}
      </div>
      <div class="col-lg-8">
        <div class="panel mb-3 overflow-hidden">${UI.cover(d.category, 'Recommended destination').replace('class="cover ', 'class="cover cover-banner ')}
          <div class="panel-pad"><div class="d-flex flex-wrap justify-content-between gap-3">
            <div><h2 class="mb-1">${UI.esc(d.name)}</h2><div class="text-soft">${UI.esc(d.city)}, ${UI.esc(d.state)} · Best time: ${UI.esc(d.best_time_to_visit || '-')}</div>
              <p class="mt-2 mb-0 measure">${UI.esc(d.description || '')}</p></div>
            <div class="text-center">${UI.scoreRing(d.score_pct)}<div class="small text-soft mt-1">match score</div></div></div>
            <div class="row g-3 mt-1"><div class="col-md-6">${UI.factors(d.breakdown)}</div><div class="col-md-6">${UI.reasons(d.breakdown)}</div></div>
          </div></div>

        <div class="row g-3 mb-3">
          <div class="col-md-6"><div class="panel panel-pad h-100"><h3 class="h5">Estimated budget</h3>
            <div class="display-font" style="font-size:1.8rem">${UI.money(b.core_total)} <small class="fs-6 text-soft">of ${UI.money(b.budget)}</small></div>
            <div class="budget-bar my-2">${b.breakdown.map((x, i) => `<i style="width:${100 * x.amount / totalBar}%;background:${COLORS[i]}"></i>`).join('')}</div>
            <table class="table table-sm money-table mb-0"><tbody>${b.breakdown.map((x, i) => `<tr><td><span class="legend-dot" style="background:${COLORS[i]}"></span>${x.label}</td><td>${UI.money(x.amount)}</td></tr>`).join('')}
            <tr><td class="fw-bold">${b.within_budget ? 'Left over' : 'Over budget by'}</td><td class="fw-bold ${b.within_budget ? 'text-success' : 'text-danger'}">${UI.money(Math.abs(b.remaining))}</td></tr></tbody></table>
            <div class="text-soft small mt-2">Based on the selected hotel, local expenses, and planned itinerary (quick destination estimates use the cheapest room and average fees).</div>
            ${b.agency_cost ? `<p class="small mt-2 mb-0 ${b.within_budget_with_agency ? 'text-soft' : 'text-danger'}"><i class="bi bi-briefcase"></i> Optional guided package: + ${UI.money(b.agency_cost)}
              = ${UI.money(b.total)} ${b.within_budget_with_agency ? '(still within budget)' : '(over budget with the agency)'}</p>` : ''}</div></div>
          <div class="col-md-6"><div class="panel panel-pad h-100"><h3 class="h5">Recommended stay</h3>
            ${h ? `<strong>${UI.esc(h.name)}</strong><div>${UI.stars(h.star_rating)} <span class="small text-soft">guest rating ${Number(h.avg_rating).toFixed(1)}${h.score_pct ? ` · match ${h.score_pct}%` : ''}</span></div>
              <p class="small text-soft mt-2">${UI.money(h.price_per_night)}/night × ${UI.plural(h.nights, 'night')} × ${UI.plural(h.rooms, 'room')} = <strong>${UI.money(h.stay_cost)}</strong>.
              Selected using our hotel recommender score (rating, budget fit, star rating, and availability).</p>
              <a class="btn btn-sm btn-outline-primary" href="hotel.html?id=${h.hotel_id}&check_in=${r.request.start_date}&check_out=${r.request.end_date}">View rooms</a>`
              : '<p class="text-soft">No hotel with free rooms found.</p>'}</div></div>
        </div>

        <div class="panel panel-pad mb-3" id="agencyPanel"><h3 class="h5"><i class="bi bi-briefcase"></i> Best available travel agency</h3>
          ${ag.best ? `<div class="d-flex flex-wrap gap-3 align-items-center mb-2">${UI.scoreRing(ag.best.score_pct)}
              <div class="flex-grow-1"><div class="h4 mb-0"><button type="button" class="btn btn-link p-0 h4 mb-0 text-decoration-none text-start" data-agency-id="${ag.best.agency_id}">${UI.esc(ag.best.name)} <i class="bi bi-info-circle small text-primary"></i></button></div>
              <div class="small text-soft">${ag.best.rating}★ · ${ag.best.years_experience} yrs · ${UI.money(ag.best.price_per_day)}/person/day · total ${UI.money(ag.best.estimated_cost)}</div></div></div>
            <p class="mb-3">${UI.esc(ag.summary)}</p>
            <div class="row g-3"><div class="col-md-6">${UI.factors(ag.best.breakdown)}</div><div class="col-md-6">${UI.reasons(ag.best.breakdown)}</div></div>
            ${ag.ranking.length > 1 ? `<h4 class="h6 mt-3">Other eligible agencies</h4><div class="table-responsive"><table class="table table-sm mb-0"><thead><tr><th>#</th><th>Agency</th><th>Rating</th><th>Cost</th><th class="text-end">Score</th></tr></thead><tbody>
              ${ag.ranking.slice(1).map((a) => `<tr><td>${a.rank}</td><td><button type="button" class="btn btn-link p-0 text-decoration-none fw-semibold text-start" data-agency-id="${a.agency_id}">${UI.esc(a.name)}</button></td><td>${a.rating}</td><td>${UI.money(a.estimated_cost)}</td><td class="text-end fw-semibold">${a.score_pct}%</td></tr>`).join('')}</tbody></table></div>` : ''}
            ` : UI.empty('No agency is available', 'No active agency covers this destination with a free slot on your dates.', 'briefcase')}
          ${ag.ineligible.length ? `<details class="small mt-3"><summary>Excluded agencies (${ag.ineligible.length})</summary><ul class="reason-list neg mt-2">${ag.ineligible.map((a) =>
            `<li><button type="button" class="btn btn-link btn-sm p-0 fw-semibold text-decoration-none align-baseline" data-agency-id="${a.agency_id}">${UI.esc(a.name)}</button> (${a.rating}★): ${UI.esc(a.reasons.join(', '))}</li>`).join('')}</ul></details>` : ''}
          <details class="small mt-2"><summary>How agencies are matched</summary><p class="mt-2 mb-1"><strong>Eligibility:</strong> ${ag.rules.eligibility.join('; ')}.</p>
            <p class="mb-0"><strong>Tie-break:</strong> ${ag.rules.tie_break.join(' → ')}.</p></details>
        </div>

        <h3 class="h5">Recommended attractions</h3>
        <div class="row g-2 mb-3">${r.recommended_attractions.map((a) => `<div class="col-md-6"><div class="panel p-3 h-100 d-flex gap-3 align-items-start">
          <div class="score-ring" style="--p:${a.score_pct};width:52px;height:52px"><span style="width:40px;height:40px;font-size:.95rem">${Math.round(a.score_pct)}</span></div>
          <div><a class="fw-semibold" href="attraction.html?id=${a.attraction_id}">${UI.esc(a.name)}</a><div class="small text-soft">${UI.esc(a.category)} · ${Number(a.entry_fee) ? UI.money(a.entry_fee) : 'Free'} · ~${a.visit_hours}h</div>
          <ul class="reason-list small mt-1 mb-0">${a.reasons.map((x) => `<li>${UI.esc(x)}</li>`).join('')}</ul></div></div></div>`).join('')}</div>

        <div class="d-flex justify-content-between align-items-center flex-wrap gap-2"><h3 class="h5 mb-0">Suggested itinerary</h3>
          <button class="btn btn-primary" id="saveTrip"><i class="bi bi-bookmark-plus"></i> Save as my trip${ag.best ? ' with ' + UI.esc(ag.best.name) : ''}</button></div>
        <div class="row g-3 mt-1">${r.suggested_itinerary.map((day) => `<div class="col-md-6"><div class="day-col h-100">
          <div class="day-head"><h3>Day ${day.day}</h3><span class="small text-soft">${UI.date(day.date, { weekday: 'short', day: 'numeric', month: 'short' })}</span></div>
          ${day.items.map((it) => `<div class="stop"><span class="time">${it.start_time}</span><div><div class="name">${UI.esc(it.name)}</div>
            <div class="sub"><i class="bi bi-${UI.icon(it.category, 'geo')}"></i> ${UI.esc(it.category || UI.title(it.item_type))} · ${Number(it.estimated_cost) ? UI.money(it.estimated_cost) + ' pp' : 'Free'}</div></div><span></span></div>`).join('')}
        </div></div>`).join('')}</div>
      </div>
    </div>`;

    out.querySelectorAll('[data-dest]').forEach((el) => {
      const go = () => { form.destination_id.value = el.dataset.dest; run({ destination_id: +el.dataset.dest }); };
      el.addEventListener('click', (e) => { if (!e.target.closest('details')) go(); });
      el.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
    });
    const avBtn = document.getElementById('recAvatarBtn');
    if (avBtn) avBtn.onclick = () => UI.pickAvatar(me, () => { avBtn.innerHTML = UI.avatar(me, 56); });
    document.getElementById('saveTrip').onclick = (e) => UI.busy(e.currentTarget, saveTrip);
  }

  async function saveTrip() {
    const r = last;
    const items = r.suggested_itinerary.flatMap((day) => day.items.map((it) => ({
      day: day.day, item_type: it.item_type, ref_id: it.ref_id, custom_title: it.custom_title, start_time: it.start_time, name: it.name,
    })));
    try {
      const res = await API.post('/trips', {
        destination_id: r.recommended_destination.destination_id, title: `${r.recommended_destination.city} - smart plan`,
        start_date: r.request.start_date, end_date: r.request.end_date, budget: r.request.budget, travelers: r.request.travelers,
        agency_id: r.agency.best ? r.agency.best.agency_id : null, items,
      });
      sessionStorage.setItem('st_flash', res.warnings.length ? `Trip saved. ${res.warnings.join(' ')}` : 'Trip saved with the suggested itinerary!');
      location.href = `trip.html?id=${res.trip_id}`;
    } catch (e) { UI.fail(e); }
  }

  form.addEventListener('submit', (e) => { e.preventDefault(); UI.clearErrors(form); UI.busy(document.getElementById('goBtn'), () => run()); });
  if (p.destination_id || p.auto) run();
})();
