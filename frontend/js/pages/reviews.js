/* My reviews: write, edit, delete reviews and ratings */
(async () => {
  if (!Auth.require()) return;
  const form = document.getElementById('revForm');
  const list = document.getElementById('list');
  const destSel = document.getElementById('dest');
  const pick = (name, selected = 5) => [5, 4, 3, 2, 1].map((s) => `<input class="btn-check" type="radio" name="${name}" id="${name}${s}" value="${s}" ${s === selected ? 'checked' : ''}>
    <label class="btn btn-sm btn-ghost mb-1" for="${name}${s}">${s} <i class="bi bi-star-fill text-warning"></i></label>`).join('');
  document.getElementById('ratingPick').innerHTML = pick('rating');
  await destinationOptions(destSel, null);

  async function items() {
    const type = form.target_type.value, did = destSel.value;
    document.getElementById('itemWrap').hidden = type === 'DESTINATION';
    if (type === 'DESTINATION') { form.target_id.innerHTML = `<option value="${did}">x</option>`; return; }
    const d = await API.get(`/destinations/${did}`);
    const src = { ATTRACTION: [d.attractions, 'attraction_id'], HOTEL: [d.hotels, 'hotel_id'], RESTAURANT: [d.restaurants, 'restaurant_id'] }[type];
    UI.fillSelect(form.target_id, src[0], src[1], 'name');
  }
  form.target_type.onchange = items; destSel.onchange = items;
  await items();

  async function load() {
    list.innerHTML = UI.loader();
    try {
      const rows = await API.get('/reviews/mine');
      list.innerHTML = rows.length ? rows.map((r) => `<div class="panel panel-pad mb-3">
        <div class="d-flex justify-content-between flex-wrap gap-2"><div><span class="small text-soft">${UI.title(r.target_type)}</span>
          <h3 class="h6 mb-0">${UI.esc(r.target_name)}</h3></div><div class="text-end">${UI.stars(r.rating)}<div class="small text-soft">${UI.date(r.created_at)}</div></div></div>
        ${r.title ? `<strong class="d-block mt-2">${UI.esc(r.title)}</strong>` : ''}${r.comment ? `<p class="mb-2">${UI.esc(r.comment)}</p>` : ''}
        ${r.status === 'HIDDEN' ? '<div class="small text-danger mb-2"><i class="bi bi-eye-slash"></i> Hidden by a moderator</div>' : ''}
        <button class="btn btn-sm btn-ghost" data-edit="${r.review_id}">Edit</button>
        <button class="btn btn-sm btn-ghost text-danger" data-del="${r.review_id}">Delete</button></div>`).join('')
        : UI.empty('No reviews yet', 'Your reviews of destinations, attractions, hotels and restaurants appear here.', 'chat-square-text');
      list.querySelectorAll('[data-del]').forEach((b) => b.onclick = async () => {
        if (!await UI.confirmDialog('Delete this review?', 'Delete')) return;
        try { await API.del(`/reviews/${b.dataset.del}`); UI.toast('Review deleted'); load(); } catch (e) { UI.fail(e); }
      });
      list.querySelectorAll('[data-edit]').forEach((b) => b.onclick = () => edit(rows.find((r) => r.review_id === +b.dataset.edit)));
    } catch (e) { list.innerHTML = UI.errorBox(e.message); }
  }

  function edit(r) {
    const m = UI.modal(`Edit review: ${r.target_name}`, `<form novalidate><div class="mb-2">${pick('erating', r.rating)}</div>
      <input class="form-control mb-2" name="title" value="${UI.esc(r.title || '')}" placeholder="Title" maxlength="120">
      <textarea class="form-control mb-3" name="comment" rows="4" maxlength="2000">${UI.esc(r.comment || '')}</textarea>
      <button class="btn btn-primary w-100">Save</button></form>`);
    const f = m.el.querySelector('form');
    f.addEventListener('submit', async (e) => {
      e.preventDefault();
      const d = UI.formData(f);
      try { await UI.busy(f.querySelector('button'), () => API.put(`/reviews/${r.review_id}`, { rating: d.erating, title: d.title, comment: d.comment })); m.close(); UI.toast('Review updated'); load(); }
      catch (err) { UI.showErrors(f, err); }
    });
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const d = UI.formData(form);
    if (d.target_type === 'DESTINATION') d.target_id = destSel.value;
    try {
      const r = await UI.busy(form.querySelector('button'), () => API.post('/reviews', d));
      UI.clearErrors(form); form.title.value = ''; form.comment.value = '';
      UI.toast(`${r.message} New average: ${Number(r.item_rating.avg_rating).toFixed(2)} from ${r.item_rating.review_count} reviews`);
      load();
    } catch (err) { UI.showErrors(form, err); }
  });
  load();
})();
