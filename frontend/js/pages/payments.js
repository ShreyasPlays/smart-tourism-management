/* Payment page: ?payment_id=N shows the checkout; otherwise the payment history.
   SIMULATED - only the method name is sent; card numbers are never collected or stored. */
(async () => {
  if (!Auth.require()) return;
  const box = document.getElementById('content');
  const pid = +UI.params().payment_id;

  async function history() {
    box.innerHTML = UI.loader();
    try {
      const rows = await API.get('/payments');
      box.innerHTML = rows.length ? `<div class="table-responsive panel"><table class="table align-middle mb-0">
        <thead><tr><th>#</th><th>For</th><th>Method</th><th>Status</th><th>Reference</th><th>Date</th><th class="text-end">Amount</th><th></th></tr></thead><tbody>
        ${rows.map((p) => `<tr><td>${p.payment_id}</td><td>${UI.esc(p.item_name)}<div class="small text-soft">${UI.title(p.booking_type)} booking</div></td>
          <td>${UI.esc(p.method || '-')}</td><td>${UI.status(p.status)}</td><td class="small">${UI.esc(p.transaction_ref || '-')}</td>
          <td class="small">${UI.dateTime(p.paid_at || p.created_at)}</td><td class="text-end price">${UI.money(p.amount)}</td>
          <td>${['PENDING', 'FAILED'].includes(p.status) && p.booking_status === 'CONFIRMED' ? `<a class="btn btn-sm btn-accent" href="payments.html?payment_id=${p.payment_id}">Pay</a>` : ''}</td></tr>`).join('')}
        </tbody></table></div>` : UI.empty('No payments yet', 'Payments appear here after you book a room or tickets.', 'credit-card');
    } catch (e) { box.innerHTML = UI.errorBox(e.message); }
  }

  async function checkout() {
    let p;
    try { p = await API.get(`/payments/${pid}`); } catch (e) { box.innerHTML = UI.errorBox(e.message); return; }
    const payable = ['PENDING', 'FAILED'].includes(p.status) && p.booking_status === 'CONFIRMED';
    const methods = [['UPI', 'phone', 'UPI'], ['CARD', 'credit-card', 'Card'], ['NETBANKING', 'bank', 'Net banking'], ['WALLET', 'wallet2', 'Wallet']];
    box.innerHTML = `<div class="row g-4 justify-content-center"><div class="col-lg-7">
      <div class="panel panel-pad">
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2"><div><div class="small text-soft">Payment #${p.payment_id} · ${UI.title(p.booking_type)} booking #${p.booking_id}</div>
          <h2 class="h4 mb-0">${UI.esc(p.item_name)}</h2><div class="small text-soft">${UI.date(p.service_date)}</div></div>${UI.status(p.status)}</div>
        <div class="d-flex justify-content-between align-items-center p-3 rounded my-3" style="background:var(--mist)"><span>Amount payable</span>
          <span class="display-font" style="font-size:2rem">${UI.money(p.amount)}</span></div>
        ${payable ? `<form id="payForm" novalidate>
          <span class="form-label d-block">Payment method</span>
          <div class="row g-2 pay-method mb-3">${methods.map(([v, i, l], k) => `<div class="col-6 col-md-3"><input type="radio" name="method" id="m${v}" value="${v}" ${k ? '' : 'checked'}>
            <label for="m${v}"><i class="bi bi-${i}"></i>${l}</label></div>`).join('')}</div>
          <div class="form-check mb-3"><input class="form-check-input" type="checkbox" id="simulate_failure" name="simulate_failure" data-bool>
            <label class="form-check-label" for="simulate_failure">Simulate a failed payment (demo)</label></div>
          <button class="btn btn-accent btn-lg w-100" id="payBtn"><i class="bi bi-lock"></i> Pay ${UI.money(p.amount)}</button>
          <p class="small text-soft mt-2 mb-0"><i class="bi bi-info-circle"></i> Demo gateway: no card number or CVV is asked for or stored - only the method and outcome are recorded.</p>
        </form>` : `<div class="alert ${p.status === 'SUCCESSFUL' ? 'alert-success' : 'alert-secondary'} mb-0">
            ${p.status === 'SUCCESSFUL' ? `<i class="bi bi-check-circle"></i> Paid on ${UI.dateTime(p.paid_at)} via ${UI.esc(p.method)}. Reference <strong>${UI.esc(p.transaction_ref)}</strong>`
            : `This payment is ${UI.title(p.status).toLowerCase()}${p.booking_status !== 'CONFIRMED' ? ' (booking ' + UI.title(p.booking_status).toLowerCase() + ')' : ''}.`}</div>`}
        ${p.transactions.length ? `<h3 class="h6 mt-4">Attempts</h3><ul class="list-unstyled small mb-0">${p.transactions.map((t) =>
          `<li class="py-1">${UI.status(t.outcome)} #${t.attempt_no} · ${UI.esc(t.method)} · ${UI.dateTime(t.created_at)} · ${UI.esc(t.message)}</li>`).join('')}</ul>` : ''}
        <div class="d-flex gap-2 mt-4"><a class="btn btn-ghost" href="bookings.html">My bookings</a><a class="btn btn-ghost" href="payments.html">All payments</a></div>
      </div></div></div>`;
    const form = document.getElementById('payForm');
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const r = await UI.busy(document.getElementById('payBtn'), () => API.post('/payments', { payment_id: pid, ...UI.formData(form) }));
        UI.toast(r.message, r.status === 'SUCCESSFUL' ? 'success' : 'danger');
        checkout();
      } catch (err) { UI.showErrors(form, err); }
    });
  }

  pid ? checkout() : history();
})();
