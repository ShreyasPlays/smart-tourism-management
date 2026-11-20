/* Registration page - client-side checks first, then the API validates again */
(async () => {
  const form = document.getElementById('regForm');
  const box = document.getElementById('interests');
  form.date_of_birth.max = UI.isoDate(-1);
  const cats = await UI.categories();
  box.innerHTML = cats.map((c) => `<input type="checkbox" name="interests" value="${c.category_id}" id="i${c.category_id}">
    <label class="chip chip-light" for="i${c.category_id}"><i class="bi bi-${c.icon}"></i>${UI.esc(c.name)}</label>`).join('');

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const d = UI.formData(form);
    const errors = {};
    if (!d.full_name || d.full_name.trim().length < 2) errors.full_name = 'Please enter your name';
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email || '')) errors.email = 'Enter a valid email';
    if (!/^(?=.*[A-Za-z])(?=.*\d).{8,}$/.test(d.password || '')) errors.password = '8+ characters with letters and numbers';
    if (d.password !== d.confirm) errors.confirm = 'Passwords do not match';
    if (!d.date_of_birth) errors.date_of_birth = 'Required';
    if (Object.keys(errors).length) return UI.showErrors(form, { message: 'Please correct the highlighted fields', details: errors });
    d.interests = [].concat(d.interests || []).map(Number);
    delete d.confirm;
    try {
      const res = await UI.busy(form.querySelector('button'), () => API.post('/auth/register', d));
      Auth.save(res.token, res.user);
      sessionStorage.setItem('st_flash', `Welcome, ${res.user.full_name.split(' ')[0]}! You are in the ${res.user.age_group} group.`);
      location.href = 'recommendations.html';
    } catch (err) { UI.showErrors(form, err); }
  });
})();
