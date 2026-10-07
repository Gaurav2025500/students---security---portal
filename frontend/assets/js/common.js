/* UIVP shared script: API calls, page shell (top bar + nav), toast, modal, camera. */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const wait = ms => new Promise(r => setTimeout(r, ms));
const initials = n => (n || '?').split(' ').filter(w => !w.endsWith('.')).map(w => w[0]).slice(0, 2).join('').toUpperCase();
const pctClass = p => p >= 75 ? '' : (p >= 70 ? 'warn' : 'low');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------- API ---------- */
class ApiError extends Error { constructor(msg, status, data) { super(msg); this.status = status; this.data = data; } }
async function api(path, opts = {}) {
  const init = { method: opts.method || 'GET', credentials: 'same-origin', headers: {} };
  if (opts.json !== undefined) { init.method = opts.method || 'POST'; init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(opts.json); }
  if (opts.form) { init.method = opts.method || 'POST'; init.body = opts.form; }
  let res;
  try { res = await fetch(path, init); }
  catch (e) { throw new ApiError('Cannot reach the server. Is it running?', 0); }
  let data = null; try { data = await res.json(); } catch (e) {}
  if (res.status === 401 && !opts.quiet401) { location.href = ROOT + 'auth/login.html'; throw new ApiError('Please sign in.', 401); }
  if (!res.ok) throw new ApiError((data && data.error) || 'Something went wrong.', res.status, data);
  return data;
}
/* run an action, show errors as a toast, disable the button meanwhile */
async function guard(btn, fn) {
  if (btn) btn.disabled = true;
  try { return await fn(); }
  catch (e) { if (e.status !== 401) toast(e.message); }
  finally { if (btn) btn.disabled = false; }
}

/* ---------- page shell ---------- */
const ROOT = document.body.dataset.root || '../';
const NAV = {
  student:  [['attendance','📊','Attendance'],['profile','👤','Profile'],['password','🔒','Security']],
  security: [['scan','📷','Scan'],['log','🕒','Today']],
  faculty:  [['take-attendance','🧑‍🏫','Attendance'],['students','🎓','Students'],['issues','⚠️','Issues']],
  hod:      [['dashboard','🏠','Home'],['students','🎓','People'],['register-user','➕','Register'],['approvals','✅','Approvals'],['audit','📜','Activity']]
};
let ME = null;
const READY = (async function buildShell() {
  const role = document.body.dataset.role;
  if (!role) return null;
  ME = await api('/api/auth/me');
  if (ME.role !== role && !(role === 'faculty' && ME.role === 'hod' && document.body.dataset.allowHod)) { location.href = ROOT + ME.home; return new Promise(() => {}); }
  const top = document.createElement('div'); top.className = 'topbar';
  top.innerHTML = `<div class="brand"><div class="logo">V</div><span>VIT Pune</span></div>
    <div class="who"><div><b>${esc(ME.name)}</b><small>${esc(ME.tag)}</small></div><div class="avatar">${esc(initials(ME.name))}</div></div>`;
  const nav = document.createElement('nav'); nav.className = 'nav';
  nav.innerHTML = NAV[role].map(([f, ic, l]) => `<a href="${ROOT}${role}/${f}.html" class="${f === document.body.dataset.active ? 'active' : ''}"><span class="ic">${ic}</span>${l}</a>`).join('')
    + `<a href="#" id="signout"><span class="ic">🚪</span>Sign out</a>`;
  document.body.prepend(nav); document.body.prepend(top);
  $('#signout').onclick = async e => { e.preventDefault(); await api('/api/auth/logout', { method: 'POST', quiet401: true }); location.href = ROOT + 'auth/login.html'; };
  return ME;
})();

/* ---------- toast + modal ---------- */
function toast(msg) {
  let t = $('#toast'); if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
  t.textContent = msg; t.classList.add('show'); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 3200);
}
const openModal = id => $('#' + id).classList.add('show');
const closeModal = id => $('#' + id).classList.remove('show');

/* ---------- camera ----------
   Frames are captured UNMIRRORED (the server expects that); the preview is mirrored like a selfie. */
async function startCamera(box) {
  const ph = box.querySelector('.ph');
  try {
    if (!navigator.mediaDevices) throw new Error('no camera api');
    const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
    const v = document.createElement('video'); v.autoplay = true; v.playsInline = true; v.muted = true; v.srcObject = stream;
    box.classList.add('mirror'); box.prepend(v); if (ph) ph.classList.add('hide');
    await new Promise(r => v.onloadedmetadata = r);
    return { video: v, stream, live: true };
  } catch (e) {
    if (ph) ph.innerHTML = 'Camera is not available.<br>Allow camera access in the browser, and open this site as <b>localhost</b> or https.';
    return { video: null, live: false };
  }
}
function stopCamera(cam) { if (cam && cam.stream) cam.stream.getTracks().forEach(t => t.stop()); }
function grabFrame(cam, maxW = 640, quality = 0.85) {
  return new Promise(res => {
    const v = cam.video, k = Math.min(1, maxW / (v.videoWidth || maxW));
    const c = document.createElement('canvas'); c.width = Math.round((v.videoWidth || 640) * k); c.height = Math.round((v.videoHeight || 480) * k);
    c.getContext('2d').drawImage(v, 0, 0, c.width, c.height);
    c.toBlob(b => res(b), 'image/jpeg', quality);
  });
}
/* no camera? pick a photo from the device instead */
function pickPhoto() {
  return new Promise(res => {
    const i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.capture = 'user';
    i.onchange = () => res(i.files[0] || null); i.click();
  });
}
const blobUrl = b => URL.createObjectURL(b);
