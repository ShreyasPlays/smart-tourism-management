/* Booking history: hotel + event bookings, payment status, cancellation */
(async () => {
  if (!Auth.require()) return;
  const list = document.getElementById('list');
  const statusSel = document.getElementById('status');

  async function load() {
    const type = document.querySelector('input[name=type]:checked').value;
    list.innerHTML = UI.loader();
    try {
      const data = await API.get('/bookings', { type, status: statusSel.value });
      const s = data.summary;
      document.getElementById('summary').innerHTML = [['ticket-perforated', s.bookings || 0, 'Total bookings'], ['calendar-check', s.upcoming || 0, 'Upcoming'],
        ['hourglass-split', s.unpaid || 0, 'Awaiting payment'], ['wallet2', UI.money(s.spent), 'Total spent']].map(([i, v, l]) =>
        `<div class="col-6 col-md-3"><div class="kpi"><i class="bi bi-${i} text-primary"></i><div class="v">${v}</div><div class="l">${l}</div></div></div>`).join('');
      if (!data.items.length) {
        list.innerHTML = UI.empty('No bookings found', 'Book a hotel room or event tickets to see them here.', 'ticket-perforated',
          '<a class="btn btn-primary" href="hotels.html">Find a hotel</a> <a class="btn btn-ghost" href="events.html">Browse events</a>');
        return;
      }
      const today = UI.isoDate();
      list.innerHTML = data.items.map((b) => {
        const d = new Date(b.service_date);
        const canCancel = b.booking_status === 'CONFIRMED' && b.service_date >= today;
        const canPay = b.booking_status === 'CONFIRMED' && ['PENDING', 'FAILED'].includes(b.payment_status);
        return `<div class="ticket mb-3"><div class="ticket-main">
          <div class="d-flex justify-content-between flex-wrap gap-2"><div class="small text-soft"><i class="bi bi-${b.booking_type === 'HOTEL' ? 'building' : 'ticket'}"></i>
            ${b.booking_type === 'HOTEL' ? 'Hotel stay' : 'Event tickets'} · #${b.booking_id} · booked ${UI.dateTime(b.booked_at)}</div>
            <div class="d-flex gap-1">${UI.status(b.booking_status)} ${UI.status(b.payment_status)}</div></div>
          <div class="ticket-route mt-1">${UI.esc(b.item_name)}</div>
          <div class="text-soft small"><i class="bi bi-geo-alt"></i> ${UI.esc(b.destination)}</div>
          <div class="ticket-fields"><div><span>Amount</span><strong>${UI.money(b.total_amount)}</strong></div>
            <div><span>Paid via</span><strong>${UI.esc(b.payment_method || '-')}</strong></div>
            <div><span>Paid on</span><strong>${b.paid_at ? UI.date(b.paid_at) : '-'}</strong></div></div>
          <div class="d-flex gap-2 mt-3 flex-wrap">
            ${canPay ? `<a class="btn btn-sm btn-accent" href="payments.html?payment_id=${b.payment_id}"><i class="bi bi-credit-card"></i> Pay now</a>` : ''}
            <button class="btn btn-sm btn-ghost" data-view="${b.booking_type}/${b.booking_id}">Details</button>
            ${canCancel ? `<button class="btn btn-sm btn-outline-danger" data-cancel="${b.booking_type}|${b.booking_id}|${b.total_amount}|${b.payment_status}">Cancel booking</button>` : ''}
          </div></div>
          <div class="ticket-stub"><div><div class="ticket-date">${d.getDate()}</div><div class="ticket-month">${d.toLocaleString('en-IN', { month: 'short', year: 'numeric' })}</div></div>
            <div class="small text-soft mt-1">${b.booking_type === 'HOTEL' ? 'Check-in' : 'Event day'}</div></div></div>`;
      }).join('');
      list.querySelectorAll('[data-cancel]').forEach((btn) => btn.onclick = async () => {
        const [type, id, amount, pay] = btn.dataset.cancel.split('|');
        const msg = pay === 'SUCCESSFUL' ? `Cancel this booking? ${UI.money(amount)} will be refunded.` : 'Cancel this booking?';
        if (!await UI.confirmDialog(msg, 'Cancel booking')) return;
        try { const r = await API.post('/bookings/cancel', { booking_type: type, booking_id: +id }); UI.toast(r.message); load(); }
        catch (e) { UI.fail(e); }
      });
      list.querySelectorAll('[data-view]').forEach((btn) => btn.onclick = () => details(btn.dataset.view));
    } catch (e) { list.innerHTML = UI.errorBox(e.message); }
  }

  async function details(path) {
    try {
      const b = await API.get(`/bookings/${path}`);
      const rows = b.booking_type === 'HOTEL'
        ? [['Hotel', b.hotel_name], ['Room', `${b.room_type} × ${b.rooms_booked}`], ['Guests', b.guests], ['Check-in', UI.date(b.check_in)],
          ['Check-out', UI.date(b.check_out)], ['Nights', b.nights], ['Rate', UI.money(b.price_per_night) + ' / night']]
        : [['Event', b.event_name], ['Venue', b.venue], ['Date', UI.date(b.start_date)], ['Tickets', b.tickets], ['Price', UI.money(b.ticket_price) + ' each']];
      rows.push(['Total', UI.money(b.total_amount)], ['Booking', UI.title(b.status)], ['Payment', UI.title(b.payment_status)],
        ['Transaction ref', b.transaction_ref || '-']);
      if (b.cancelled_at) rows.push(['Cancelled on', UI.dateTime(b.cancelled_at)]);
      UI.modal(`Booking #${b.booking_id}`, `<dl class="kv">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${UI.esc(v)}</dd>`).join('')}</dl>
        ${(b.transactions || []).length ? `<h3 class="h6 mt-3">Payment attempts</h3><ul class="small mb-0">${b.transactions.map((t) =>
          `<li>#${t.attempt_no} ${t.method} - ${UI.title(t.outcome)} (${UI.dateTime(t.created_at)})</li>`).join('')}</ul>` : ''}`);
    } catch (e) { UI.fail(e); }
  }

  document.querySelectorAll('input[name=type]').forEach((r) => r.onchange = load);
  statusSel.onchange = load;
  load();
})();
