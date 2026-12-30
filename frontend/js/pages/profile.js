/* Profile page: personal info, interests, password */
(async () => {
  if (!Auth.require()) return;
  const form = document.getElementById('profileForm');
  const pw = document.getElementById('pwForm');
  const [me, cats] = await Promise.all([API.get('/auth/me'), UI.categories()]);

  function summary(u) {
    document.getElementById('summary').innerHTML = `
      <div class="d-flex align-items-center gap-3 mb-3">
        <button type="button" class="btn btn-link p-0 border-0" id="profileAvatarBtn" title="Change avatar" aria-label="Change avatar">${UI.avatar(u, 60)}</button>
        <div class="min-w-0"><h2 class="h5 mb-0 text-truncate">${UI.esc(u.full_name)}</h2><span class="text-soft small text-truncate d-block">${UI.esc(u.email)}</span>
          <button type="button" class="btn btn-link btn-sm p-0 text-decoration-none" id="changeAvatarLink">Change avatar</button></div></div>
      <dl class="kv"><dt>Age</dt><dd>${u.age} years</dd>${u.city ? `<dt>City</dt><dd>${UI.esc(u.city)}</dd>` : ''}
        <dt>Role</dt><dd>${UI.status(u.role)}</dd><dt>Member since</dt><dd>${UI.date(u.created_at)}</dd>
        <dt>Interests</dt><dd>${u.interests.map((i) => UI.esc(i.name)).join(', ') || '-'}</dd></dl>
      <a class="btn btn-primary w-100 mt-3" href="recommendations.html"><i class="bi bi-stars"></i> Get recommendations</a>`;
    const openPicker = () => UI.pickAvatar(u, () => summary(u));
    document.getElementById('profileAvatarBtn').onclick = openPicker;
    document.getElementById('changeAvatarLink').onclick = openPicker;
  }
  function fill(u) {
    ['full_name', 'date_of_birth', 'phone', 'gender', 'city'].forEach((k) => { form[k].value = u[k] || ''; });
    form.querySelector('#email').value = u.email;
    const mine = new Set(u.interests.map((i) => i.category_id));
    document.getElementById('interests').innerHTML = cats.map((c) => `<input type="checkbox" name="interests" value="${c.category_id}"
      id="i${c.category_id}" ${mine.has(c.category_id) ? 'checked' : ''}><label class="chip chip-light" for="i${c.category_id}">
      <i class="bi bi-${c.icon}"></i>${UI.esc(c.name)}</label>`).join('');
  }
  summary(me); fill(me);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const d = UI.formData(form);
    d.interests = [].concat(d.interests || []).map(Number);
    try {
      const res = await UI.busy(form.querySelector('button'), () => API.put('/auth/profile', d));
      UI.clearErrors(form); Auth.updateUser(res.user); summary(res.user); UI.navbar(); UI.toast('Profile saved');
    } catch (err) { UI.showErrors(form, err); }
  });
  pw.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await UI.busy(pw.querySelector('button'), () => API.put('/auth/password', UI.formData(pw)));
      UI.clearErrors(pw); pw.reset(); UI.toast('Password changed');
    } catch (err) { UI.showErrors(pw, err); }
  });
})();
