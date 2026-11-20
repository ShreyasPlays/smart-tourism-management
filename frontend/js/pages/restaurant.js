/* Restaurant detail */
(async () => {
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let r;
  try { r = await API.get(`/restaurants/${id}`); } catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
  document.title = `${r.name} | Smart Tourism`;
  box.innerHTML = `
  <div class="container pt-4">${UI.cover('Restaurant', r.cuisine, true)}</div>
  <div class="container section-tight"><div class="row g-4">
    <div class="col-lg-8">
      <nav aria-label="breadcrumb"><ol class="breadcrumb small mb-1"><li class="breadcrumb-item"><a href="destination.html?id=${r.destination_id}">${UI.esc(r.destination)}</a></li>
        <li class="breadcrumb-item active">${UI.esc(r.name)}</li></ol></nav>
      <h1 class="mb-1">${UI.esc(r.name)}</h1>
      <div class="mb-3">${UI.rating(r.avg_rating, r.review_count)} <span class="text-soft ms-2">${UI.esc(r.cuisine)} · ${UI.esc(r.price_range)}</span>
        ${r.is_pure_veg ? '<span class="status status-Available ms-2">Pure veg</span>' : ''}</div>
    </div>
    <div class="col-lg-4"><div class="panel panel-pad">
      <dl class="kv mb-3"><dt>Cost for two</dt><dd>${UI.money(r.avg_cost_for_two)}</dd><dt>Hours</dt><dd>${UI.time(r.opening_time) || '-'} - ${UI.time(r.closing_time) || '-'}</dd>
        <dt>Address</dt><dd>${UI.esc(r.address || '-')}</dd></dl>
      <button class="btn btn-primary w-100" id="addBtn"><i class="bi bi-calendar-plus"></i> Add a meal to my trip</button>
    </div></div>
  </div>
  <h2 class="h4 mt-4">Ratings & reviews</h2><div id="reviews"></div></div>`;
  document.getElementById('addBtn').onclick = () => UI.addToTrip('RESTAURANT', r.restaurant_id, r.destination_id, r.name);
  UI.reviews(document.getElementById('reviews'), 'RESTAURANT', id);
})();
