/* Admin: review monitoring - hide / show / delete. Hidden reviews are excluded
   from average ratings automatically (trigger -> sp_refresh_rating). */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('Review monitoring');
  const f = document.getElementById('filters');
  const fv = (n) => f.querySelector(`[name=${n}]`);
  f.innerHTML = `<input class="form-control w-auto flex-grow-1" name="q" type="search" placeholder="Search reviewer or text" aria-label="Search">
    <select class="form-select w-auto" name="status" aria-label="Status"><option value="">All</option><option value="VISIBLE">Visible</option><option value="HIDDEN">Hidden</option></select>
    <select class="form-select w-auto" name="rating" aria-label="Rating"><option value="">Any rating</option>${[1, 2, 3, 4, 5].map((r) => `<option value="${r}">${r} star</option>`).join('')}</select>
    <span class="text-soft small ms-auto" id="count"></span>`;
  const table = document.getElementById('table');
  let page = 1;
  async function load() {
    try {
      const d = await API.get('/admin/reviews', { q: fv('q').value, status: fv('status').value, rating: fv('rating').value, page });
      document.getElementById('count').textContent = `${d.total} reviews`;
      table.innerHTML = `<thead><tr><th>Date</th><th>Reviewer</th><th>About</th><th>Rating</th><th>Review</th><th>Status</th><th class="text-end">Actions</th></tr></thead>
        <tbody>${d.items.map((r) => `<tr><td class="small">${UI.date(r.created_at)}</td><td>${UI.esc(r.reviewer)}</td>
          <td>${UI.esc(r.target_name)}<div class="small text-soft">${UI.title(r.target_type)}</div></td><td>${UI.stars(r.rating)}</td>
          <td class="wrap"><strong>${UI.esc(r.title || '')}</strong> <span class="small">${UI.esc(r.comment || '')}</span></td><td>${UI.status(r.status)}</td>
          <td class="text-end"><button class="btn btn-sm btn-ghost" data-toggle="${r.review_id}" data-s="${r.status === 'VISIBLE' ? 'HIDDEN' : 'VISIBLE'}"
            title="${r.status === 'VISIBLE' ? 'Hide' : 'Show'}"><i class="bi bi-eye${r.status === 'VISIBLE' ? '-slash' : ''}"></i></button>
          <button class="btn btn-sm btn-ghost text-danger" data-del="${r.review_id}" title="Delete"><i class="bi bi-trash"></i></button></td></tr>`).join('')
          || `<tr><td colspan="7">${UI.empty('No reviews match')}</td></tr>`}</tbody>`;
      UI.pager(document.getElementById('pager'), d, (p) => { page = p; load(); });
      table.querySelectorAll('[data-toggle]').forEach((b) => b.onclick = async () => {
        try { const r = await API.put(`/admin/reviews/${b.dataset.toggle}`, { status: b.dataset.s }); UI.toast(r.message); load(); } catch (e) { UI.fail(e); }
      });
      table.querySelectorAll('[data-del]').forEach((b) => b.onclick = async () => {
        if (!await UI.confirmDialog('Delete this review?', 'Delete')) return;
        try { await API.del(`/admin/reviews/${b.dataset.del}`); UI.toast('Review deleted'); load(); } catch (e) { UI.fail(e); }
      });
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }
  f.addEventListener('change', () => { page = 1; load(); });
  fv('q').addEventListener('input', UI.debounce(() => { page = 1; load(); }));
  load();
})();
