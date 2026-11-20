/* Attraction detail: category, entry fee, timings, ratings & reviews, add to trip */
(async () => {
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let a;
  try { a = await API.get(`/attractions/${id}`); } catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
  document.title = `${a.name} | Smart Tourism`;
  box.innerHTML = `
  <div class="container pt-4">${UI.cover(a.category, a.category, true)}</div>
  <div class="container section-tight"><div class="row g-4">
    <div class="col-lg-8">
      <nav aria-label="breadcrumb"><ol class="breadcrumb small mb-1"><li class="breadcrumb-item"><a href="destination.html?id=${a.destination_id}">${UI.esc(a.destination)}</a></li>
        <li class="breadcrumb-item active">${UI.esc(a.name)}</li></ol></nav>
      <h1 class="mb-1">${UI.esc(a.name)}</h1>
      <div class="mb-3">${UI.rating(a.avg_rating, a.review_count)} <span class="text-soft ms-2"><i class="bi bi-${UI.icon(a.category)}"></i> ${UI.esc(a.category)}</span></div>
      <p class="measure">${UI.esc(a.description || '')}</p>
      ${a.nearby.length ? `<h2 class="h5 mt-4">Also in ${UI.esc(a.destination)}</h2><ul class="list-unstyled">${a.nearby.map((n) =>
        `<li class="py-1"><a href="attraction.html?id=${n.attraction_id}">${UI.esc(n.name)}</a> <span class="text-soft small">· ${Number(n.entry_fee) ? UI.money(n.entry_fee) : 'Free'}</span></li>`).join('')}</ul>` : ''}
    </div>
    <div class="col-lg-4"><div class="panel panel-pad sticky-side">
      <dl class="kv mb-3"><dt>Entry fee</dt><dd>${Number(a.entry_fee) ? UI.money(a.entry_fee) + ' per person' : 'Free'}</dd>
        <dt>Opens</dt><dd>${a.opening_time ? UI.time(a.opening_time) : 'Open all day'}</dd>
        <dt>Closes</dt><dd>${a.closing_time ? UI.time(a.closing_time) : '-'}</dd>
        <dt>Time needed</dt><dd>~${a.visit_hours} hours</dd>
        <dt>Location</dt><dd>${UI.esc(a.city)}, ${UI.esc(a.state)}</dd></dl>
      <button class="btn btn-primary w-100" id="addBtn"><i class="bi bi-calendar-plus"></i> Add to my trip</button>
    </div></div>
  </div>
  <h2 class="h4 mt-4">Ratings & reviews</h2><div id="reviews"></div></div>`;
  document.getElementById('addBtn').onclick = () => UI.addToTrip('ATTRACTION', a.attraction_id, a.destination_id, a.name);
  UI.reviews(document.getElementById('reviews'), 'ATTRACTION', id);
})();
