/* Admin: payment records and transaction tracking */
(async () => {
  if (!AdminShell.guard()) return;
  AdminShell.render('Payments');
  const f = document.getElementById('filters');
  const fv = (n) => f.querySelector(`[name=${n}]`);
  f.innerHTML = `<input class="form-control w-auto flex-grow-1" name="q" type="search" placeholder="Tourist or transaction reference" aria-label="Search">
    <select class="form-select w-auto" name="status" aria-label="Status"><option value="">Any status</option><option>PENDING</option><option>SUCCESSFUL</option><option>FAILED</option><option>REFUNDED</option><option>CANCELLED</option></select>
    <span class="text-soft small ms-auto" id="count"></span>`;
  const table = document.getElementById('table');
  let page = 1;
  async function load() {
    const q = { q: fv('q').value, status: fv('status').value, page };
    try {
      const d = await API.get('/admin/payments', q);
      document.getElementById('count').textContent = `${d.total} payments`;
      document.getElementById('extra').innerHTML = `<div class="row g-3 mb-3">${d.totals.map((t) => `<div class="col-6 col-md"><div class="kpi">
        ${UI.status(t.status)}<div class="v mt-1">${UI.money(t.amount)}</div><div class="l">${t.n} payment(s)</div></div></div>`).join('')}</div>`;
      table.innerHTML = `<thead><tr><th>#</th><th>Tourist</th><th>For</th><th>Method</th><th>Status</th><th>Attempts</th><th>Reference</th><th>Paid at</th><th class="text-end">Amount</th></tr></thead>
        <tbody>${d.items.map((p) => `<tr><td>${p.payment_id}</td><td>${UI.esc(p.tourist)}</td><td class="wrap">${UI.esc(p.item_name)}<div class="small text-soft">${UI.title(p.booking_type)}</div></td>
          <td>${UI.esc(p.method || '-')}</td><td>${UI.status(p.status)}</td><td>${p.attempts}</td><td class="small">${UI.esc(p.transaction_ref || '-')}</td>
          <td class="small">${UI.dateTime(p.paid_at)}</td><td class="text-end">${UI.money(p.amount)}</td></tr>`).join('') || `<tr><td colspan="9">${UI.empty('No payments')}</td></tr>`}</tbody>`;
      UI.pager(document.getElementById('pager'), d, (pg) => { page = pg; load(); });
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }
  f.addEventListener('change', () => { page = 1; load(); });
  fv('q').addEventListener('input', UI.debounce(() => { page = 1; load(); }));
  load();
})();
