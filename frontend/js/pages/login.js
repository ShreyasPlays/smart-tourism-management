/* Login page */
(() => {
  const form = document.getElementById('loginForm');
  const next = UI.params().next;
  const wantsAdmin = next && /(^|\/)admin(\/|$)/.test(next);

  // Only redirect automatically when the requested role session is already signed in,
  // so users can keep both an admin tab and a tourist tab open simultaneously.
  if (wantsAdmin && Auth.loggedIn('admin') && Auth.isAdmin('admin')) {
    location.href = next;
  }

  async function login(body) {
    const res = await API.post('/auth/login', body);
    Auth.save(res.token, res.user);
    sessionStorage.setItem('st_flash', `Welcome back, ${res.user.full_name.split(' ')[0]}!`);
    const dest = (res.user.role === 'ADMIN')
      ? (wantsAdmin ? next : 'admin/index.html')
      : (next && !wantsAdmin ? next : 'index.html');
    location.href = dest;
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
