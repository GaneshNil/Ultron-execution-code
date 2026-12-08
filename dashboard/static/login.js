const inp = document.getElementById('key');
    localStorage.removeItem('ultron_device_token');
    sessionStorage.removeItem('ultron_key');
    sessionStorage.removeItem('ultron_token');
    const code = new URLSearchParams(location.hash.slice(1)).get('pair');
    history.replaceState(null, '', location.pathname);
    let pending = false;
    async function doLogin() {
      if (pending || !/^\d{6}$/.test(inp.value)) return;
      pending = true;
      try {
        const r = await fetch('/login', {method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({pin:inp.value})});
        if (r.ok) {
          sessionStorage.setItem('ultron_proof', (await r.json()).proof);
          return location.replace('/');
        }
        document.getElementById('err').textContent = r.status === 429 ? 'Too many attempts. Wait one minute.' : 'Invalid or expired code.';
      } catch { document.getElementById('err').textContent = 'Connection unavailable.'; }
      finally { pending = false; inp.value = ''; }
    }
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') doLogin(); });
    if (code) { inp.value = code; doLogin(); }
    inp.focus();

document.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  switch (target.dataset.action) {
    case "doLogin": doLogin(); break;
  }
});
