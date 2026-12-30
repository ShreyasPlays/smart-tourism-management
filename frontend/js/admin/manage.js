/* Generic admin CRUD screen driven by /api/admin/meta (see backend/models/entities.py).
   One page manages users, destinations, attractions, hotels, rooms, restaurants,
   events, categories, travel agencies, coverage and availability. */
(async () => {
  if (!AdminShell.guard()) return;
  const entity = UI.params().entity || 'destinations';
  const meta = await API.get('/admin/meta');
  const E = meta[entity];
  if (!E) { document.getElementById('main').innerHTML = UI.errorBox('Unknown section'); AdminShell.render('Admin'); return; }
  AdminShell.render(E.label, `<button class="btn btn-primary btn-sm" id="newBtn"><i class="bi bi-plus-lg"></i> Add ${UI.esc(E.singular)}</button>`);
  document.title = `${E.label} | Admin`;

  const table = document.getElementById('table');
  const q = document.getElementById('q');
  let page = 1, rows = [], filters = {};
  const optionCache = {};
  const pkOf = (r) => Array.isArray(E.pk) ? E.pk.map((k) => r[k]).join('-') : r[E.pk];
  const label = (c) => (E.fields.find((f) => f.name === c) || {}).label || UI.title(c);

  async function options(ref) {
    if (!optionCache[ref]) optionCache[ref] = await API.get(`/admin/options/${ref}`);
    return optionCache[ref];
  }

  // optional parent filter (e.g. rooms of one hotel)
  const parent = { attractions: 'destinations', hotels: 'destinations', restaurants: 'destinations', events: 'destinations',
    rooms: 'hotels', agency_services: 'agencies', agency_availability: 'agencies' }[entity];
  if (parent) {
    const key = { destinations: 'destination_id', hotels: 'hotel_id', agencies: 'agency_id' }[parent];
    const opts = await options(parent);
    const sel = document.createElement('select');
    sel.className = 'form-select w-auto'; sel.setAttribute('aria-label', 'Filter');
    sel.innerHTML = `<option value="">All ${parent}</option>` + opts.map((o) => `<option value="${o.id}">${UI.esc(o.label)}</option>`).join('');
    const pre = UI.params()[key];
    if (pre) { sel.value = pre; filters[key] = pre; }
    sel.onchange = () => { filters = sel.value ? { [key]: sel.value } : {}; page = 1; load(); };
    document.getElementById('extraFilter').appendChild(sel);
  }

  const cell = (c, v, r) => {
    if (v === null || v === undefined || v === '') return '<span class="text-soft">-</span>';
    if (entity === 'categories' && c === 'name') {
      const iconName = (r && r.icon) || UI.icon(v, 'tag');
      return `<span class="d-inline-flex align-items-center gap-2"><i class="bi bi-${UI.esc(iconName)} text-primary" aria-hidden="true"></i><span>${UI.esc(v)}</span></span>`;
    }
    if (c === 'is_active' || c === 'is_featured' || c === 'is_pure_veg') return v ? '<i class="bi bi-check-circle-fill text-success"></i>' : '<i class="bi bi-x-circle text-soft"></i>';
    if (c === 'role') return UI.status(v);
    if (/price|cost|fee|amount/.test(c)) return UI.money(v);
    if (c === 'avg_rating' || c === 'rating') return UI.rating(v);
    if (/_date$|^date_/.test(c)) return UI.date(v);
    if (c === 'created_at') return UI.date(v);
    return UI.esc(v);
  };

  async function load() {
    table.innerHTML = `<tbody><tr><td>${UI.loader()}</td></tr></tbody>`;
    try {
      const data = await API.get(`/admin/${entity}`, { q: q.value, page, per_page: 15, ...filters });
      rows = data.items;
      document.getElementById('count').textContent = `${data.total} record${data.total === 1 ? '' : 's'}`;
      table.innerHTML = `<thead><tr>${E.columns.map((c) => `<th>${UI.esc(label(c))}</th>`).join('')}<th class="text-end">Actions</th></tr></thead>
        <tbody>${rows.length ? rows.map((r) => `<tr>${E.columns.map((c) => `<td>${cell(c, r[c], r)}</td>`).join('')}
          <td class="text-end"><button class="btn btn-sm btn-ghost" data-edit="${pkOf(r)}" aria-label="Edit"><i class="bi bi-pencil"></i></button>
          <button class="btn btn-sm btn-ghost text-danger" data-del="${pkOf(r)}" aria-label="Delete"><i class="bi bi-trash"></i></button></td></tr>`).join('')
          : `<tr><td colspan="${E.columns.length + 1}">${UI.empty('No records', q.value ? 'Nothing matches your search.' : 'Add the first one with the button above.', 'inbox')}</td></tr>`}</tbody>`;
      UI.pager(document.getElementById('pager'), data, (p) => { page = p; load(); });
      table.querySelectorAll('[data-edit]').forEach((b) => b.onclick = () => openForm(rows.find((r) => String(pkOf(r)) === b.dataset.edit)));
      table.querySelectorAll('[data-del]').forEach((b) => b.onclick = async () => {
        if (!await UI.confirmDialog('Delete this record permanently? Related records may be deleted too (ON DELETE CASCADE) or the delete may be blocked by a foreign key.', 'Delete')) return;
        try { await API.del(`/admin/${entity}/${b.dataset.del}`); UI.toast('Deleted'); load(); } catch (e) { UI.fail(e); }
      });
    } catch (e) { table.innerHTML = `<tbody><tr><td>${UI.errorBox(e.message)}</td></tr></tbody>`; }
  }

  async function field(f, value, creating) {
    const id = `f_${f.name}`;
    const v = value ?? '';
    const req = f.required ? 'required' : '';
    const ro = f.readonly ? 'disabled' : '';
    let input;
    switch (f.type) {
      case 'textarea': input = `<textarea class="form-control" id="${id}" name="${f.name}" rows="3" ${ro}>${UI.esc(v)}</textarea>`; break;
      case 'bool': return `<div class="col-md-6"><div class="form-check mt-4"><input class="form-check-input" type="checkbox" id="${id}" name="${f.name}" data-bool
          ${(creating ? true : !!value) ? 'checked' : ''} ${ro}><label class="form-check-label" for="${id}">${UI.esc(f.label)}</label></div></div>`;
      case 'select': input = `<select class="form-select" id="${id}" name="${f.name}" ${req} ${ro}>${f.required ? '' : '<option value="">-</option>'}
          ${f.options.map((o) => `<option ${o === v ? 'selected' : ''}>${UI.esc(o)}</option>`).join('')}</select>`; break;
      case 'ref': {
        const opts = await options(f.ref);
        input = `<select class="form-select" id="${id}" name="${f.name}" ${req} ${ro || (!creating && Array.isArray(E.pk) && E.pk.includes(f.name) ? 'disabled' : '')}>
          <option value="">Choose...</option>${opts.map((o) => `<option value="${o.id}" ${String(o.id) === String(v) || (creating && String(o.id) === String(filters[f.name])) ? 'selected' : ''}>${UI.esc(o.label)}</option>`).join('')}</select>`;
        break;
      }
      default: {
        const type = { int: 'number', number: 'number', date: 'date', time: 'time', email: 'email', password: 'password' }[f.type] || 'text';
        const step = f.type === 'number' ? 'step="any"' : '';
        const val = f.type === 'time' ? UI.time(v) : (f.type === 'password' ? '' : v);
        input = `<input class="form-control" type="${type}" id="${id}" name="${f.name}" value="${UI.esc(val)}" ${step}
          ${f.min !== undefined ? `min="${f.min}"` : ''} ${f.max !== undefined ? `max="${f.max}"` : ''} ${req && !(f.type === 'password' && !creating) ? req : ''} ${ro}
          ${f.type === 'password' && !creating ? 'placeholder="Leave blank to keep current"' : ''}>`;
      }
    }
    const wide = f.type === 'textarea' ? 'col-12' : 'col-md-6';
    return `<div class="${wide}"><label class="form-label" for="${id}">${UI.esc(f.label)}${f.required ? ' <span class="text-danger">*</span>' : ''}</label>${input}</div>`;
  }

  async function openForm(row) {
    const creating = !row;
    const fieldsHtml = (await Promise.all(E.fields.map((f) => field(f, row ? row[f.name] : undefined, creating)))).join('');
    const m = UI.modal(`${creating ? 'Add' : 'Edit'} ${E.singular}`,
      `<form novalidate><div class="row g-3">${fieldsHtml}</div>
        <p class="small text-soft mt-3 mb-0">Greyed fields are maintained automatically by database triggers.</p>
        <button class="btn btn-primary w-100 mt-3">${creating ? 'Create' : 'Save changes'}</button></form>`, 'modal-lg');
    const form = m.el.querySelector('form');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const body = UI.formData(form);
      E.fields.filter((f) => f.readonly).forEach((f) => delete body[f.name]);
      if (!creating && body.password === '') delete body.password;
      try {
        await UI.busy(form.querySelector('button'), () => creating ? API.post(`/admin/${entity}`, body) : API.put(`/admin/${entity}/${pkOf(row)}`, body));
        m.close(); UI.toast(creating ? 'Created' : 'Saved'); load();
      } catch (err) { UI.showErrors(form, err); }
    });
  }

  document.getElementById('newBtn').onclick = () => openForm(null);
  q.addEventListener('input', UI.debounce(() => { page = 1; load(); }));
  load();
})();
