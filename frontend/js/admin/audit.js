/* Admin: audit trail written automatically by MySQL triggers */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('Audit log');
  const f = document.getElementById('filters');
  const fv = (n) => f.querySelector(`[name=${n}]`);
  f.innerHTML = `<select class="form-select w-auto" name="table" aria-label="Table"><option value="">All tables</option>
    ${['hotel_booking', 'event_booking', 'payment', 'review', 'users', 'travel_agency'].map((t) => `<option>${t}</option>`).join('')}</select>
    <span class="small text-soft">Rows are inserted by triggers such as <code>trg_hotel_booking_after_insert</code> - the application cannot edit them.</span>
    <span class="text-soft small ms-auto" id="count"></span>`;
  const table = document.getElementById('table');
  let page = 1;
  async function load() {
    try {
      const d = await API.get('/admin/audit', { table: fv('table').value, page });
      document.getElementById('count').textContent = `${d.total} entries`;
      table.innerHTML = `<thead><tr><th>#</th><th>When</th><th>Table</th><th>Record</th><th>Action</th><th>Details</th><th>DB user</th></tr></thead>
        <tbody>${d.items.map((a) => `<tr><td>${a.audit_id}</td><td class="small">${UI.dateTime(a.changed_at)}</td><td><code>${UI.esc(a.table_name)}</code></td>
          <td>${a.record_id}</td><td><span class="badge text-bg-${{ INSERT: 'success', UPDATE: 'warning', DELETE: 'danger' }[a.action]}">${a.action}</span></td>
          <td class="wrap small">${UI.esc(a.details)}</td><td class="small text-soft">${UI.esc(a.db_user)}</td></tr>`).join('')}</tbody>`;
      UI.pager(document.getElementById('pager'), d, (p) => { page = p; load(); });
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }
  f.addEventListener('change', () => { page = 1; load(); });
  load();
})();
