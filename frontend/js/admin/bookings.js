/* Admin: booking & payment management (cancel with refund, mark completed) */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('Bookings');
  const f = document.getElementById('filters');
  f.innerHTML = `<input class="form-control w-auto flex-grow-1" name="q" type="search" placeholder="Tourist, hotel, event or destination" aria-label="Search">
    <select class="form-select w-auto" name="type" aria-label="Type"><option value="">All types</option><option value="HOTEL">Hotel</option><option value="EVENT">Event</option></select>
    <select class="form-select w-auto" name="status" aria-label="Status"><option value="">Any status</option><option>CONFIRMED</option><option>COMPLETED</option><option>CANCELLED</option></select>
    <select class="form-select w-auto" name="payment" aria-label="Payment"><option value="">Any payment</option><option>PENDING</option><option>SUCCESSFUL</option><option>FAILED</option><option>REFUNDED</option><option>CANCELLED</option></select>
    <span class="text-soft small ms-auto" id="count"></span>`;
  const table = document.getElementById('table');
  let page = 1;
  const query = () => { const o = {}; f.querySelectorAll('[name]').forEach((i) => { if (i.value) o[i.name] = i.value; }); return o; };

  async function load() {
    table.innerHTML = `<tbody><tr><td>${UI.loader()}</td></tr></tbody>`;
    try {
      const d = await API.get('/admin/bookings', { ...query(), page });
      document.getElementById('count').textContent = `${d.total} bookings`;
      table.innerHTML = `<thead><tr><th>#</th><th>Type</th><th>Tourist</th><th>Item</th><th>Destination</th><th>Date</th><th>Status</th><th>Payment</th><th class="text-end">Amount</th><th class="text-end">Actions</th></tr></thead>
      <tbody>${d.items.map((b) => `<tr><td>${b.booking_id}</td><td>${UI.title(b.booking_type)}</td><td>${UI.esc(b.tourist)}<div class="small text-soft">${UI.esc(b.email)}</div></td>
        <td class="wrap">${UI.esc(b.item_name)}</td><td>${UI.esc(b.destination)}</td><td>${UI.date(b.service_date)}</td><td>${UI.status(b.booking_status)}</td>
        <td>${UI.status(b.payment_status)}<div class="small text-soft">${UI.esc(b.payment_method || '')}</div></td><td class="text-end">${UI.money(b.total_amount)}</td>
        <td class="text-end">${b.booking_status === 'CONFIRMED' ? `<button class="btn btn-sm btn-ghost" data-act="complete" data-b="${b.booking_type}/${b.booking_id}" title="Mark completed (check-out)"><i class="bi bi-check2-all"></i></button>
          <button class="btn btn-sm btn-ghost text-danger" data-act="cancel" data-b="${b.booking_type}/${b.booking_id}" title="Cancel & refund"><i class="bi bi-x-circle"></i></button>` : ''}</td></tr>`).join('')
        || `<tr><td colspan="10">${UI.empty('No bookings match')}</td></tr>`}</tbody>`;
      UI.pager(document.getElementById('pager'), d, (p) => { page = p; load(); });
      table.querySelectorAll('[data-act]').forEach((btn) => btn.onclick = async () => {
        const verb = btn.dataset.act === 'cancel' ? 'Cancel this booking and refund any payment?' : 'Mark this booking as completed? Rooms are released back to inventory.';
        if (!await UI.confirmDialog(verb, 'Confirm', btn.dataset.act === 'cancel')) return;
        try { const r = await API.post(`/admin/bookings/${btn.dataset.b}/${btn.dataset.act}`); UI.toast(r.message); load(); } catch (e) { UI.fail(e); }
      });
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }
  f.addEventListener('change', () => { page = 1; load(); });
  f.querySelector('[name=q]').addEventListener('input', UI.debounce(() => { page = 1; load(); }));
  load();
})();
