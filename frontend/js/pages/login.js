/* Login page */
(() => {
  const form = document.getElementById('loginForm');
  if (Auth.loggedIn()) location.href = Auth.isAdmin() ? 'admin/index.html' : 'index.html';
  const next = UI.params().next;

  async function login(body) {
    const res = await API.post('/auth/login', body);
    Auth.save(res.token, res.user);
    sessionStorage.setItem('st_flash', `Welcome back, ${res.user.full_name.split(' ')[0]}!`);
    location.href = next || (res.user.role === 'ADMIN' ? 'admin/index.html' : 'index.html');
  }
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    try { await UI.busy(form.querySelector('button'), () => login(UI.formData(form))); }
    catch (err) { UI.showErrors(form, err); }
  });
  document.querySelectorAll('[data-demo]').forEach((b) => b.addEventListener('click', () => {
    const [email, password] = b.dataset.demo.split('|');
    form.email.value = email; form.password.value = password;
    form.requestSubmit();
  }));
})();
