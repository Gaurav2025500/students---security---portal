  
/* UIVP shared script: API calls, page shell, toast, modal, camera. */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const wait = ms => new Promise(r => setTimeout(r, ms));
const initials = n => (n || '?').split(' ').filter(w => !w.endsWith('.')).map(w => w[0]).slice(0, 2).join('').toUpperCase();
// Restore saved theme
if (localStorage.getItem('uivp-theme') === 'dark') {
  document.body.classList.add('dark');
}

// Toggle theme
function toggleTheme() {
  document.body.classList.toggle('dark');

  localStorage.setItem(
    'uivp-theme',
    document.body.classList.contains('dark') ? 'dark' : 'light'
  );
}
const pctClass = p => p >= 75 ? '' : (p >= 70 ? 'warn' : 'low');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------- API ---------- */
class ApiError extends Error {
  constructor(msg, status, data) {
    super(msg);
    this.status = status;
    this.data = data;
  }
}

async function api(path, opts = {}) {
  const init = {
    method: opts.method || 'GET',
    credentials: 'same-origin',
    headers: {}
  };

  if (opts.json !== undefined) {
    init.method = opts.method || 'POST';
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.json);
  }

  if (opts.form) {
    init.method = opts.method || 'POST';
    init.body = opts.form;
  }

  let res;

  try {
    res = await fetch(path, init);
  } catch (e) {
    throw new ApiError('Cannot reach the server. Please try again.', 0);
  }

  let data = null;
  try {
    data = await res.json();
  } catch (e) {}

  if (res.status === 401 && !opts.quiet401) {
    location.href = ROOT + 'auth/login.html';
    throw new ApiError('Please sign in.', 401);
  }

  if (!res.ok) {
    throw new ApiError(
      (data && data.error) || 'Something went wrong.',
      res.status,
      data
    );
  }

  return data;
}

async function guard(btn, fn) {
  if (btn) btn.disabled = true;

  try {
    return await fn();
  } catch (e) {
    if (e.status !== 401) toast(e.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* ---------- Page shell ---------- */
const ROOT = document.body.dataset.root || '../';


const ICONS = {
  chart: '<svg viewBox="0 0 24 24"><path d="M4 19V5 M4 19H21 M9 16V11 M14 16V7 M19 16V3"/></svg>',
  user: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 3-7 8-7s8 2 8 7"/></svg>',
  shield: '<svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z"/></svg>',
  camera: '<svg viewBox="0 0 24 24"><path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="4"/></svg>',
  clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  users: '<svg viewBox="0 0 24 24"><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 M20 21v-2a4 4 0 0 0-3-3.87"/></svg>',
  home: '<svg viewBox="0 0 24 24"><path d="m3 10 9-7 9 7v10H3z M9 20v-7h6v7"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="m5 12 4 4L19 6"/></svg>',
  logout: '<svg viewBox="0 0 24 24"><path d="M10 17l5-5-5-5 M15 12H3 M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7"/></svg>'
};

const NAV = {
  student: [
    ['attendance', 'chart', 'Attendance'],
    ['profile', 'user', 'Profile'],
    ['password', 'shield', 'Security']
  ],
  security: [
    ['scan', 'camera', 'Scan'],
    ['log', 'clock', 'Today']
  ],
  faculty: [
    ['take-attendance', 'camera', 'Attendance'],
    ['students', 'users', 'Students'],
    ['issues', 'check', 'Issues']
  ],
  hod: [
    ['dashboard', 'home', 'Home'],
    ['students', 'users', 'People'],
    ['register-user', 'user', 'Register'],
    ['approvals', 'check', 'Approvals'],
    ['audit', 'clock', 'Activity']
  ]
};


let ME = null;

const READY = (async function buildShell() {
  const role = document.body.dataset.role;
  if (!role) return null;

  ME = await api('/api/auth/me');

  if (
    ME.role !== role &&
    !(role === 'faculty' && ME.role === 'hod' && document.body.dataset.allowHod)
  ) {
    location.href = ROOT + ME.home;
    return new Promise(() => {});
  }

  const top = document.createElement('div');
  top.className = 'topbar';
  top.innerHTML = `
    <div class="brand">
      <div class="logo">V</div>
      <span>VIT Pune</span>
    </div>
    <div class="who">
      <div>
        <b>${esc(ME.name)}</b>
        <small>${esc(ME.tag)}</small>
      </div>
      <div class="avatar">${esc(initials(ME.name))}</div>
    </div>`;

  const nav = document.createElement('nav');
  nav.className = 'nav';

  nav.innerHTML = NAV[role].map(([f, ic, l]) =>
    `<a href="${ROOT}${role}/${f}.html" class="${f === document.body.dataset.active ? 'active' : ''}">
      <span class="ic">${ICONS[ic]}</span>
    </a>`
  ).join('') +
    `<a href="#" id="signout"><span class="ic">🚪</span>Sign out</a>`;

  document.body.prepend(nav);
  document.body.prepend(top);
  // Restore saved theme
if (localStorage.getItem('uivp-theme') === 'dark') {
  document.body.classList.add('dark');
}

// Toggle theme
function toggleTheme() {
  document.body.classList.toggle('dark');

  localStorage.setItem(
    'uivp-theme',
    document.body.classList.contains('dark') ? 'dark' : 'light'
  );
}

  $('#signout').onclick = async e => {
    e.preventDefault();
    await api('/api/auth/logout', {
      method: 'POST',
      quiet401: true
    });
    location.href = ROOT + 'auth/login.html';
  };

  return ME;
})();

/* ---------- Toast and modal ---------- */
function toast(msg) {
  let t = $('#toast');

  if (!t) {
    t = document.createElement('div');
    t.id = 'toast';
    t.className = 'toast';
    t.setAttribute('role', 'status');
    document.body.appendChild(t);
  }

  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.remove('show'), 3200);
}

const openModal = id => $('#' + id).classList.add('show');
const closeModal = id => $('#' + id).classList.remove('show');

/* ---------- Camera ---------- */

/*
 * The preview may be mirrored for a selfie, but captured frames are not
 * mirrored. The server receives the original camera orientation.
 *
 * Uses deviceId when available and facingMode as a fallback.
 */
async function startCamera(box, opts = {}) {
  const cam = {
    video: null,
    stream: null,
    live: false,
    facing: opts.facing || 'user',
    devices: [],
    deviceIndex: -1
  };
  const ph = box.querySelector('.ph');

  async function listCameras() {
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      cam.devices = devices.filter(d => d.kind === 'videoinput');
      const track = cam.stream && cam.stream.getVideoTracks()[0];
      const settings = track && track.getSettings ? track.getSettings() : {};
      const index = cam.devices.findIndex(d => d.deviceId && d.deviceId === settings.deviceId);
      if (index >= 0) cam.deviceIndex = index;
    } catch (_) {
      cam.devices = [];
    }
  }

  async function open() {
    const oldStream = cam.stream;
cam.stream = null;
cam.live = false;

if (oldStream) {
  oldStream.getTracks().forEach(track => track.stop());
}

const oldVideo = box.querySelector('video');

if (oldVideo) {
  oldVideo.pause();
  oldVideo.srcObject = null;
  oldVideo.remove();
}

cam.video = null;

// Give the mobile browser time to release the previous camera.
await new Promise(resolve => setTimeout(resolve, 300));

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Camera API unavailable. Use HTTPS and allow camera access.');
      }

      const width = opts.hires ? 3840 : 1280;
      const height = opts.hires ? 2160 : 720;
      let stream = null;

      // If the user selected a known physical camera, try that device first.
      if (cam.deviceIndex >= 0 && cam.devices[cam.deviceIndex]?.deviceId) {
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: {
              deviceId: { exact: cam.devices[cam.deviceIndex].deviceId },
              width: { ideal: width },
              height: { ideal: height }
            },
            audio: false
          });
        } catch (_) {
          stream = null;
          cam.deviceIndex = -1;
        }
      }

      // Use facingMode when the device list is incomplete or no device was selected.
      if (!stream) {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: cam.facing },
            width: { ideal: width },
            height: { ideal: height }
          },
          audio: false
        });
      }

      const video = document.createElement('video');
      video.autoplay = true;
      video.playsInline = true;
      video.setAttribute('playsinline', '');
      video.muted = true;
      video.srcObject = stream;
      box.classList.toggle('mirror', cam.facing === 'user');
      box.prepend(video);

      await new Promise((resolve, reject) => {
        if (video.readyState >= 1) return resolve();
        video.onloadedmetadata = resolve;
        video.onerror = () => reject(new Error('Could not load camera video'));
      });
      await video.play();

      Object.assign(cam, { video, stream, live: true });
      if (ph) ph.classList.add('hide');
      await listCameras();
    } catch (e) {
      stopCamera(cam);
      cam.video = null;
      cam.live = false;
      const failedVideo = box.querySelector('video');
      if (failedVideo) failedVideo.remove();
      if (ph) {
        ph.classList.remove('hide');
        ph.textContent = 'Camera unavailable. Allow camera access in your browser settings and open this website over HTTPS. If the camera is already allowed, reload the page and try again.';
      }
    }
  }

  await open();

  // Always show the switch control unless this camera was explicitly configured without one.
  // Some mobile browsers report only one camera even though facingMode can still switch it.
  if (!opts.noFlip) {
    let button = box.querySelector('.cam-flip');
    if (!button) {
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'cam-flip';
      button.setAttribute('aria-label', 'Switch front/rear camera');
      button.title = 'Switch front/rear camera';
      button.textContent = '🔄';
      button.onclick = async e => {
        e.preventDefault();
        e.stopPropagation();
        const targetFacing = cam.facing === 'user' ? 'environment' : 'user';
        await listCameras();

        // Prefer a camera whose label matches the requested direction.
        const targetIndex = cam.devices.findIndex(d => {
          const label = (d.label || '').toLowerCase();
          return targetFacing === 'environment'
            ? /back|rear|environment|world/.test(label)
            : /front|user|facetime|built-in front/.test(label);
        });

        if (targetIndex >= 0) {
          cam.deviceIndex = targetIndex;
        } else if (cam.devices.length > 1 && cam.deviceIndex >= 0) {
          cam.deviceIndex = (cam.deviceIndex + 1) % cam.devices.length;
        } else {
          // Force a facingMode request instead of reusing the current device ID.
          cam.deviceIndex = -1;
        }
        cam.facing = targetFacing;
        await open();
        if (!cam.live) toast('Could not switch camera. Check browser camera permissions and try again.');
      };
      box.appendChild(button);
    }
    button.hidden = false;
  }

  return cam;
}

function stopCamera(cam) {
  if (cam && cam.stream) {
    cam.stream.getTracks().forEach(track => track.stop());
    cam.stream = null;
  }
}

function grabFrame(cam, maxW = 640, quality = 0.85) {
  return new Promise(resolve => {
    const video = cam.video;

    if (!video || !video.videoWidth || !video.videoHeight) {
      resolve(null);
      return;
    }

    const width = video.videoWidth;
    const height = video.videoHeight;
    const scale = Math.min(1, maxW / width);

    const canvas = document.createElement('canvas');
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);

    const context = canvas.getContext('2d');

    if (!context) {
      resolve(null);
      return;
    }

    context.drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    canvas.toBlob(
      blob => resolve(blob),
      'image/jpeg',
      quality
    );
  });
}

/* Fallback: take a photo from the device. */
function pickPhoto() {
  return new Promise(resolve => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    input.capture = 'user';

    input.onchange = () => resolve(input.files[0] || null);
    input.click();
  });
}

const blobUrl = blob => URL.createObjectURL(blob);




