'use strict';

// Pastikan token JWT lama di localStorage dibersihkan agar sesi login role tidak pernah bentrok
try { localStorage.removeItem('campuslms_uas_jwt'); } catch {}

const icons = {
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  book: 'M12 5v16 M3 4c4-1 7 0 9 2 2-2 5-3 9-2v15c-4-1-7 0-9 2-2-2-5-3-9-2z',
  users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M16 3a4 4 0 0 1 0 8 M22 21v-2a4 4 0 0 0-3-3.87 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  user: 'M20 21v-2a7 7 0 0 0-14 0v2 M17 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  folder: 'M3 7V4h6l2 3h10v13H3z',
  chart: 'M4 3v17h17 M8 15v-4 M13 15V7 M18 15V4',
  pulse: 'M2 12h5l3-8 4 16 3-8h5',
  settings: 'M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8 M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1z',
  building: 'M4 21V4h12v17 M16 10h4v11 M8 8h4 M8 12h4 M8 16h4 M2 21h20',
  map: 'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15',
  pin: 'M12 21s-7-5.8-7-11a7 7 0 1 1 14 0c0 5.2-7 11-7 11z M12 10a2.5 2.5 0 1 0 0-.01',
  calendar: 'M4 5h16v16H4z M16 3v4 M8 3v4 M4 10h16',
  terminal: 'M4 5h16v14H4z M8 9l3 3-3 3 M13 15h4',
  chevron: 'm9 5 7 7-7 7',
  refresh: 'M20 7v5h-5 M4 17v-5h5 M6 6a8 8 0 0 1 13 3 M18 18a8 8 0 0 1-13-3',
  plus: 'M12 5v14 M5 12h14',
  menu: 'M4 6h16 M4 12h16 M4 18h16',
  search: 'M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
  arrow: 'M5 12h14 m-5-5 5 5-5 5',
  check: 'm5 12 4 4L19 6',
  wallet: 'M3 5h16v15H3z M3 5V3h13 M15 10h6v5h-6z',
  file: 'M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2'
};

const icon = (n) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[n] || icons.book}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach((el) => { el.innerHTML = icon(el.dataset.icon); });

const e = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const money = (v) => (v === null || v === undefined ? '—' : 'Rp ' + Number(v).toLocaleString('id-ID', { maximumFractionDigits: 0 }));
const num = (v) => Number(v || 0).toLocaleString('id-ID', { maximumFractionDigits: 2 });
const initial = (v) => e(String(v || 'C').slice(0, 2).toUpperCase());
const safeURL = (v) => {
  try {
    const u = new URL(v, location.origin);
    return ['http:', 'https:'].includes(u.protocol) ? u.href : '#';
  } catch {
    return '#';
  }
};

// Role dan identitas pengguna diverifikasi langsung oleh backend Django pada render halaman
const currentRole = document.body.dataset.role || 'guest';
const currentRoleLabel = document.body.dataset.roleLabel || 'Guest';
const currentUsername = document.body.dataset.username || 'guest';
const currentFullName = document.body.dataset.fullName || 'Pengunjung Guest';
const isGuest = currentRole === 'guest';
const isStudent = currentRole === 'student';
const isTeacher = currentRole === 'teacher';
const isAdmin = currentRole === 'admin';
const isTeacherOrAdmin = isTeacher || isAdmin;

const section = document.body.dataset.section || 'dashboard';
const params = new URLSearchParams(location.search);
const nowDate = new Date();

const state = {
  summary: null,
  profile: null,
  teacherInsights: null,
  courses: [],
  people: [],
  peopleScope: 'all_users',
  stats: {},
  userStats: {},
  members: [],
  materials: [],
  buildings: [],
  schedules: [],
  events: [],
  tasks: [],
  selectedBuildingCode: params.get('building') || '',
  mapMode: 'svg',
  mapCategory: 'all',
  calYear: nowDate.getFullYear(),
  calMonth: nowDate.getMonth(),
  selectedDate: '',
  eventTypeFilter: 'all',
  dayFilter: 'all',
  sessionFilter: 'all',
  query: params.get('q') || '',
  sort: 'default',
  role: 'all',
  courseFilter: 'all',
  leafletMap: null
};

const pages = {
  dashboard: [
    isAdmin ? 'PANEL ADMINISTRATOR' : isTeacher ? 'PORTAL DOSEN' : isStudent ? 'PORTAL MAHASISWA' : 'INFORMASI UMUM KAMPUS',
    isAdmin ? 'Dashboard Administrator' : isTeacher ? 'Dashboard Dosen' : isStudent ? 'Dashboard Mahasiswa' : 'Beranda Kampus (Guest)',
    isAdmin
      ? 'Pantau seluruh aktivitas kampus, statistik sistem, optimasi ORM, dan kendali API.'
      : isTeacher
        ? 'Kelola mata kuliah yang Anda ampu, pantau mahasiswa kelas, dan jadwal mengajar.'
        : isStudent
          ? 'Pantau kelas yang Anda ikuti, target belajar pribadi, jadwal kuliah, dan fasilitas kampus.'
          : 'Lihat informasi umum seputar gedung kampus, jadwal perkuliahan, dan katalog mata kuliah.',
    '/api/v1/summary/'
  ],
  campus_map: ['PETA KAMPUS UDINUS SEMARANG', 'Peta Kampus UDINUS Semarang', 'Jelajahi peta satelit & denah gedung Universitas Dian Nuswantoro (Jl. Imam Bonjol No. 207 & Jl. Nakula I).', '/api/v1/buildings/?page_size=20'],
  calendar: ['JADWAL & AGENDA', 'Kalender Matkul & Akademik', 'Lihat kalender ujian UTS/UAS, deadline tugas, seminar, serta jadwal kuliah mingguan.', '/api/v1/events/?page_size=50'],
  planner: ['PRODUKTIVITAS PRIBADI', 'Target Belajar Saya', 'Kelola daftar tugas dan persiapan UAS pribadi khusus untuk akun Anda.', '/api/v1/tasks/'],
  profile: ['AKUN PRIBADI', 'Profil Saya', 'Informasi data diri, status peran akun, dan daftar kelas yang relevan dengan akun Anda.', '/api/v1/auth/me/'],
  teacher_insights: ['INSIGHT PENGAJARAN', 'Insight Kelas Saya', 'Ringkasan partisipasi mahasiswa, materi, dan jadwal khusus mata kuliah yang Anda ampu.', '/api/teacher-insights/'],
  playground: ['DEVELOPER · ADMIN ONLY', 'Live API Playground', 'Uji langsung endpoint REST API v1, Pagination, Filtering, Sorting, dan Rate-Limit Throttling.', '/api/v1/openapi.json'],
  courses: ['KATALOG AKADEMIK', 'Mata Kuliah', 'Temukan mata kuliah, jumlah SKS, semester, dosen pengampu, dan jadwal ruang.', '/api/v1/courses/'],
  members: ['KOMUNITAS KELAS', isTeacher ? 'Peserta Kelas Saya' : 'Peserta Kelas', isTeacher ? 'Daftar mahasiswa dan asisten pada mata kuliah yang sedang Anda ampu.' : 'Lihat daftar mahasiswa dan asisten di seluruh mata kuliah.', '/api/course-members/?optimized=1'],
  users: [
    isTeacher ? 'MAHASISWA KELAS SAYA' : 'MANAJEMEN PENGGUNA',
    isTeacher ? 'Mahasiswa Saya' : 'Semua Pengguna',
    isTeacher ? 'Daftar mahasiswa yang terdaftar pada mata kuliah yang sedang Anda ampu.' : 'Kelola seluruh akun dosen pengajar dan mahasiswa dalam sistem.',
    '/api/people/'
  ],
  materials: ['PERPUSTAKAAN KELAS', 'Materi Belajar', 'Kumpulan modul, tautan video, dan bahan ajar perkuliahan.', '/api/v1/materials/'],
  statistics: ['ADMIN INSIGHTS', 'Statistik Sistem', 'Analisis distribusi mata kuliah, rentang biaya, dan partisipasi sivitas akademika secara menyeluruh.', '/api/course-stat/'],
  people_stats: ['ADMIN INSIGHTS', 'Statistik Pengguna', 'Analisis keterlibatan seluruh pengguna sebagai pengajar dan peserta.', '/api/user-stats/'],
  profiling: ['ADMIN PERFORMANCE LAB', 'Optimasi ORM', 'Bandingkan pengurangan query N+1 dengan select_related & prefetch_related.', '/api/query-comparison/'],
  teacher: ['PROFIL PENGAJAR', 'Kelas Pengajar', 'Daftar mata kuliah yang diampu oleh dosen terkait.', '/api/user-courses/' + document.body.dataset.objectId + '/']
};

const meta = pages[section] || pages.dashboard;
document.title = `${meta[1]} · CampusLMS`;
document.querySelector('#page-eyebrow').textContent = meta[0];
document.querySelector('#page-title').textContent = meta[1];
document.querySelector('#page-subtitle').textContent = meta[2];
document.querySelector('#breadcrumb-title').textContent = meta[1];
const jsonLink = document.querySelector('#json-link');
if (jsonLink) jsonLink.href = meta[3];

const activeNav = ({ people_stats: 'statistics', teacher: 'courses' })[section] || section;
document.querySelector(`[data-nav="${activeNav}"]`)?.classList.add('active');
document.querySelector(`[data-nav="${activeNav}"]`)?.setAttribute('aria-current', 'page');

const primary = document.querySelector('#primary-action');
if (section === 'campus_map') { primary.href = '/calendar/'; primary.innerHTML = icon('calendar') + ' Jadwal Kuliah'; }
else if (section === 'calendar') { primary.href = '/campus-map/'; primary.innerHTML = icon('map') + ' Peta Gedung'; }
else if (section === 'planner') { primary.href = '/profile/'; primary.innerHTML = icon('user') + ' Profil Saya'; }
else if (section === 'profile') { primary.href = isTeacher ? '/users/' : '/all-courses/'; primary.innerHTML = icon(isTeacher ? 'users' : 'book') + (isTeacher ? ' Mahasiswa Saya' : ' Mata Kuliah'); }
else if (section === 'playground') { primary.href = '/api/docs/'; primary.innerHTML = icon('file') + ' Swagger Docs ↗'; }
else if (section === 'courses') { primary.href = '/calendar/'; primary.innerHTML = icon('calendar') + ' Lihat Jadwal'; }
else if (section === 'profiling') { primary.href = '/course-stat/'; primary.innerHTML = icon('chart') + ' Statistik Sistem'; }
else if (section === 'teacher_insights') { primary.href = '/users/'; primary.innerHTML = icon('users') + ' Mahasiswa Saya'; }
else if (section === 'dashboard' && isGuest) { primary.href = '/login/'; primary.innerHTML = icon('user') + ' Masuk Akun'; }
else if (section === 'dashboard' && isStudent) { primary.href = '/profile/'; primary.innerHTML = icon('user') + ' Profil & Kelas Saya'; }
else if (section === 'dashboard' && isTeacher) { primary.href = '/users/'; primary.innerHTML = icon('users') + ' Mahasiswa Saya'; }
else if (section === 'dashboard' && isAdmin) { primary.href = '/course-stat/'; primary.innerHTML = icon('chart') + ' Statistik Sistem'; }

const content = document.querySelector('#content');
const statusEl = document.querySelector('#load-status');
const refreshBtn = document.querySelector('#refresh');
const rateIndicator = document.querySelector('#rate-indicator');

function updateRateBadge(headers) {
  if (!isAdmin || !rateIndicator) return;
  const rem = headers.get('X-RateLimit-Remaining');
  const lim = headers.get('X-RateLimit-Limit');
  const scope = headers.get('X-RateLimit-Scope');
  if (rem !== null && lim !== null) {
    rateIndicator.textContent = `Quota (${scope || 'api'}): ${rem}/${lim}`;
  }
}

async function apiFetch(path, options = {}) {
  const headers = Object.assign({ Accept: 'application/json' }, options.headers || {});
  if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.body);
  }
  const resp = await fetch(path, Object.assign({ cache: 'no-store', credentials: 'same-origin' }, options, { headers }));
  updateRateBadge(resp.headers);
  const isJson = (resp.headers.get('Content-Type') || '').includes('application/json');
  const data = isJson ? await resp.json() : await resp.text();
  if (!resp.ok) {
    const msg = (data && data.detail) ? data.detail : `Permintaan ditolak (HTTP ${resp.status})`;
    const err = new Error(msg);
    err.status = resp.status;
    err.payload = data;
    throw err;
  }
  return data;
}

// Komponen UI Dasar
function metric(label, value, foot, ic = 'book', tone = '', isMoney = false) {
  return `<article class="metric"><div class="metric-top"><span>${e(label)}</span><span class="metric-icon ${tone}">${icon(ic)}</span></div><div class="metric-value ${isMoney ? 'money' : ''}">${e(value)}</div><div class="metric-foot">${e(foot)}</div></article>`;
}
function empty(title, desc, href = '', label = 'Buka halaman') {
  return `<div class="empty-state">${icon('folder')}<h3>${e(title)}</h3><p>${e(desc)}</p>${href ? `<a class="button secondary" href="${e(href)}">${e(label)} ↗</a>` : ''}</div>`;
}
function statRow(label, value) {
  return `<div class="stat-row"><span>${e(label)}</span><strong>${e(value)}</strong></div>`;
}
function badge(p) {
  const result = [];
  if (p.teaching) result.push('<span class="pill">Dosen</span>');
  if (p.enrolled) result.push('<span class="pill purple">Mahasiswa</span>');
  return result.join(' ') || '<span class="pill neutral">Pengguna Baru</span>';
}
function person(p, i = 0, extra = '') {
  const tones = ['', 'purple', 'blue', 'peach'];
  const fullName = [p.first_name, p.last_name].filter(Boolean).join(' ') || p.username;
  return `<div class="person"><span class="avatar ${tones[i % 4]}">${initial(p.username)}</span><div class="person-details"><strong>${e(fullName)}</strong><small>@${e(p.username)}</small></div>${extra || badge(p)}</div>`;
}
function chart(courses) {
  if (!courses.length) return empty('Belum ada data mata kuliah', 'Data akan tampil setelah mata kuliah tersedia.');
  const max = Math.max(...courses.map((c) => c.member_count), 1);
  return `<div class="chart-list">${courses.map((c) => `<div class="chart-row"><span class="chart-label" title="${e(c.name)}">${e(c.name)}</span><div class="chart-track"><div class="chart-fill" style="width:${(c.member_count / max) * 100}%"></div></div><strong>${num(c.member_count)}</strong></div>`).join('')}</div><div class="chart-bottom"><span>Jumlah peserta terdaftar</span><span>Termasuk asisten praktikum</span></div>`;
}
function courseArt(c, index, extra = '') {
  const tone = ['', 'lilac', 'sand'][index % 3];
  const monogram = /server|api/i.test(c.name) ? 'API' : /python/i.test(c.name) ? 'Py' : /django|orm/i.test(c.name) ? 'ORM' : /data/i.test(c.name) ? 'SQL' : String(c.name).slice(0, 2).toUpperCase();
  const codeLabel = c.code ? `${c.code} · ${c.credits || 3} SKS` : `COURSE / ${String(c.id).padStart(2, '0')}`;
  return `<div class="course-art ${tone} ${extra}">${c.image ? `<img src="${e(safeURL(c.image))}" alt="" loading="lazy">` : `<span class="course-monogram">${e(monogram)}</span>`}<span class="course-number">${e(codeLabel)}</span><span class="pill">Sem ${num(c.semester || 4)} · ${num(c.content_count)} materi</span></div>`;
}
function courseCard(c, index) {
  const tName = typeof c.teacher === 'object' ? (c.teacher.full_name || c.teacher.username) : c.teacher;
  let actionHtml = `<button type="button" data-detail="${c.id}">Detail ↗</button>`;
  if (!isGuest) {
    if (c.is_mine) {
      actionHtml = `<span class="pill" style="margin-right:4px">Diampu</span>` + actionHtml;
    } else if (isTeacher) {
      actionHtml = `<button type="button" data-enroll="${c.id}" data-course-name="${e(c.name)}">+ Jadi Pengajar</button>` + actionHtml;
    } else if (c.is_enrolled) {
      actionHtml = `<span class="pill purple" style="margin-right:4px">Terdaftar ✓</span>` + actionHtml;
    } else {
      actionHtml = `<button type="button" data-enroll="${c.id}">+ Daftar</button>` + actionHtml;
    }
  }
  return `<article class="course-card">${courseArt(c, index)}<div class="course-body"><h3>${e(c.name)}</h3><p>${e(c.description)}</p><div class="course-teacher">${icon('user')}<span>${e(tName)}</span><span>·</span><span>${num(c.member_count)} peserta</span></div><div class="course-bottom"><span class="course-price">${money(c.price)}</span><div>${actionHtml}</div></div></div></article>`;
}
function toolbar(placeholder, extraControls = '') {
  return `<div class="toolbar"><label class="search-wrap">${icon('search')}<input id="search" type="search" aria-label="${e(placeholder)}" placeholder="${e(placeholder)}" value="${e(state.query)}"></label>${extraControls}<span class="result-count" id="result-count"></span></div>`;
}
function setupSearch(draw) {
  document.querySelector('#search')?.addEventListener('input', (ev) => {
    state.query = ev.target.value;
    draw();
  });
}

const eventTypeMeta = {
  exam: { label: 'Ujian UTS/UAS', pill: 'red' },
  assignment: { label: 'Deadline Tugas', pill: 'purple' },
  seminar: { label: 'Seminar / Workshop', pill: 'blue' },
  holiday: { label: 'Libur Akademik', pill: 'gold' },
  announcement: { label: 'Agenda Kampus', pill: '' }
};

const categoryColors = {
  academic: { label: 'Gedung Kuliah', fill: '#087d72', soft: '#e5f4ef' },
  lab: { label: 'Laboratorium', fill: '#6c56a8', soft: '#f0ecfa' },
  library: { label: 'Perpustakaan', fill: '#2c6ea3', soft: '#e7f1fa' },
  admin: { label: 'Rektorat & Admin', fill: '#b57b28', soft: '#fcf3e3' },
  facility: { label: 'Fasilitas Kampus', fill: '#2a8a56', soft: '#e7f6ed' }
};

function fmtDateTime(iso) {
  try {
    const d = new Date(iso);
    return d.toLocaleDateString('id-ID', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }) +
      ' · ' + d.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' });
  } catch { return iso; }
}

function renderUpcomingEventsList(eventsList) {
  return (eventsList || []).map((ev) => {
    const metaEv = eventTypeMeta[ev.event_type] || eventTypeMeta.announcement;
    return `<div class="event-card ${ev.is_important ? 'important' : ''}">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap">
        <span class="pill ${metaEv.pill}">${e(metaEv.label)}</span>
        <small style="color:var(--muted)">${e(fmtDateTime(ev.start_date))}</small>
      </div>
      <strong style="font-size:13px">${e(ev.title)}</strong>
      <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:11px;color:var(--muted)">
        ${ev.course ? `<span>Matkul: <strong>${e(ev.course.name)}</strong></span>` : '<span>Agenda Umum Kampus</span>'}
        ${ev.building ? `<a class="text-link" href="/campus-map/?building=${encodeURIComponent(ev.building.code)}">${icon('pin')} ${e(ev.building.code)}</a>` : ''}
      </div>
    </div>`;
  }).join('') || empty('Belum ada agenda terdekat', 'Buka Kalender Akademik untuk melihat seluruh jadwal.');
}

// ============================================================================
// 1. ROLE-SPECIFIC DASHBOARDS
// ============================================================================
function renderDashboard() {
  const sum = state.summary || { counts: {}, upcoming_events: [], today_schedules: [] };
  const counts = sum.counts || {};
  const upcomingHtml = renderUpcomingEventsList(sum.upcoming_events);

  if (isGuest) {
    const todayHtml = (sum.today_schedules || []).map((s) => `
      <div class="sched-item">
        <div class="sched-time"><span>${e(s.start_time)} – ${e(s.end_time)} WIB</span><span class="pill blue">${e(s.session_type_label)}</span></div>
        <strong>${e(s.course.name)}</strong>
        <small style="color:var(--muted)">${e(s.course.teacher)} · ${s.room ? `Ruang ${e(s.room.code)} (${e(s.room.building_code)})` : 'TBA'}</small>
      </div>
    `).join('') || '<p style="font-size:12px;color:var(--muted);margin-top:8px">Tidak ada jadwal kuliah terjadwal hari ini. Cek jadwal lengkap di menu Kalender &amp; Jadwal.</p>';

    content.innerHTML = `
      <section class="hero">
        <div class="hero-copy">
          <p class="eyebrow">MODE GUEST · INFORMASI UMUM KAMPUS</p>
          <h2>Selamat Datang di<br>Portal Akademik CampusLMS.</h2>
          <p>Anda sedang menjelajah sebagai <strong>Guest</strong>. Anda dapat melihat peta gedung kampus, kalender perkuliahan, katalog mata kuliah, dan materi belajar umum.</p>
          <div class="hero-actions">
            <a class="button primary" href="/campus-map/">${icon('map')} Peta Kampus</a>
            <a class="button secondary" href="/calendar/">${icon('calendar')} Kalender &amp; Jadwal</a>
            <a class="button secondary" href="/login/">${icon('user')} Masuk dengan Akun</a>
          </div>
        </div>
        <div class="hero-art" aria-hidden="true">
          <div class="orbit"></div><div class="book-art"></div>
          <div class="art-card">${icon('map')}<strong>Akses Guest</strong>Info Kampus</div>
        </div>
      </section>

      <section class="metrics" aria-label="Informasi Kampus">
        ${metric('Mata Kuliah', num(counts.courses ?? state.courses.length), 'Tersedia di katalog akademik', 'book')}
        ${metric('Gedung & Ruang', `${num(counts.buildings || 0)} / ${num(counts.rooms || 0)}`, 'Terpetakan di Peta Kampus', 'map', 'purple')}
        ${metric('Jadwal Mingguan', num(counts.schedules || 0), 'Perkuliahan teori & praktikum', 'clock', 'blue')}
        ${metric('Agenda Kampus', num(counts.upcoming_events || 0), 'Ujian, seminar & kegiatan aktif', 'calendar', 'gold')}
      </section>

      <div class="dashboard-grid">
        <section class="panel">
          <div class="panel-head"><div><h2>Jadwal Perkuliahan Hari Ini</h2><p>Informasi ruang kelas &amp; praktikum kampus</p></div><a class="text-link" href="/calendar/">Jadwal Lengkap ↗</a></div>
          ${todayHtml}
        </section>
        <section class="panel">
          <div class="panel-head"><div><h2>Agenda Akademik Terdekat</h2><p>Kalender kegiatan &amp; jadwal ujian kampus</p></div><a class="text-link" href="/calendar/">Lihat Kalender ↗</a></div>
          <div class="event-feed">${upcomingHtml}</div>
        </section>
      </div>

      <div class="section-heading">
        <div><h2>Katalog Mata Kuliah Umum</h2><p>Masuk sebagai Mahasiswa untuk mendaftar kelas dan menggunakan Target Belajar pribadi.</p></div>
        <a class="text-link" href="/all-courses/">Semua mata kuliah ↗</a>
      </div>
      <div class="course-grid">${state.courses.slice(0, 3).map(courseCard).join('')}</div>
    `;
    return;
  }

  if (isStudent) {
    const prof = state.profile || { enrolled_courses: [], stats: {} };
    const enrolled = prof.enrolled_courses || [];
    const st = prof.stats || {};
    content.innerHTML = `
      <section class="hero">
        <div class="hero-copy">
          <p class="eyebrow">PORTAL MAHASISWA · @${e(currentUsername)}</p>
          <h2>Halo, ${e(currentFullName)}.<br>Siap belajar hari ini?</h2>
          <p>Pantau mata kuliah yang Anda ikuti, jadwal ruang kelas di peta kampus, kalender ujian, dan target belajar pribadi Anda.</p>
          <div class="hero-actions">
            <a class="button primary" href="/profile/">${icon('user')} Profil &amp; Kelas Saya</a>
            <a class="button secondary" href="/study-planner/">${icon('check')} Target Belajar</a>
            <a class="button secondary" href="/campus-map/">${icon('map')} Peta Kampus</a>
          </div>
        </div>
        <div class="hero-art" aria-hidden="true">
          <div class="orbit"></div><div class="book-art"></div>
          <div class="art-card">${icon('check')}<strong>Mahasiswa</strong>${num(enrolled.length)} Kelas Aktif</div>
        </div>
      </section>

      <section class="metrics" aria-label="Ringkasan Mahasiswa">
        ${metric('Kelas Saya', num(st.enrolled_courses || 0), 'Mata kuliah yang Anda ikuti', 'book')}
        ${metric('Target Belum Selesai', num(st.study_tasks_pending || 0), `${num(st.study_tasks_done || 0)} target telah selesai`, 'check', 'purple')}
        ${metric('Gedung & Ruang', `${num(counts.buildings || 0)} / ${num(counts.rooms || 0)}`, 'Tersedia di Peta Kampus', 'map', 'blue')}
        ${metric('Agenda Terdekat', num(counts.upcoming_events || 0), 'Ujian, tugas & seminar kampus', 'calendar', 'gold')}
      </section>

      <div class="dashboard-grid">
        <section class="panel">
          <div class="panel-head">
            <div><h2>Kelas yang Saya Ikuti</h2><p>Daftar mata kuliah terdaftar atas akun Anda</p></div>
            <a class="text-link" href="/profile/">Detail di Profil ↗</a>
          </div>
          <div class="event-feed">
            ${enrolled.map((c) => `
              <div class="event-card">
                <div style="display:flex;justify-content:space-between;gap:8px;align-items:center">
                  <span class="pill">${e(c.code || 'MATKUL')} · ${num(c.credits)} SKS</span>
                  <span class="pill purple">${e(c.member_role_label)}</span>
                </div>
                <strong>${e(c.name)}</strong>
                <small style="color:var(--muted)">Dosen: ${e(c.teacher_name)} · ${(c.schedules || []).map((s) => `${s.day_name} ${s.start_time} (${s.room_code})`).join(', ') || 'Jadwal fleksibel'}</small>
              </div>
            `).join('') || empty('Belum terdaftar di kelas mana pun', 'Jelajahi katalog mata kuliah lalu klik "+ Daftar".', '/all-courses/', 'Jelajahi Mata Kuliah')}
          </div>
        </section>
        <section class="panel">
          <div class="panel-head"><div><h2>Agenda &amp; Deadline Terdekat</h2><p>Sinkron dengan Kalender Akademik</p></div><a class="text-link" href="/calendar/">Kalender Penuh ↗</a></div>
          <div class="event-feed">${upcomingHtml}</div>
        </section>
      </div>

      <div class="section-heading">
        <div><h2>Jelajahi Katalog Mata Kuliah</h2><p>Klik "+ Daftar" untuk mendaftar mata kuliah baru.</p></div>
        <a class="text-link" href="/all-courses/">Lihat semua ↗</a>
      </div>
      <div class="course-grid">${state.courses.slice(0, 3).map(courseCard).join('')}</div>
    `;
    return;
  }

  if (isTeacher) {
    const ins = state.teacherInsights || { summary: {}, courses: [] };
    const s = ins.summary || {};
    const myCourses = ins.courses || [];
    content.innerHTML = `
      <section class="hero">
        <div class="hero-copy">
          <p class="eyebrow">PORTAL DOSEN PENGAJAR · @${e(currentUsername)}</p>
          <h2>Selamat datang, ${e(currentFullName)}.</h2>
          <p>Kelola mata kuliah yang Anda ampu, pantau daftar mahasiswa kelas Anda, serta lihat ringkasan partisipasi kelas secara langsung.</p>
          <div class="hero-actions">
            <a class="button primary" href="/users/">${icon('users')} Mahasiswa Saya</a>
            <a class="button secondary" href="/teacher-insights/">${icon('chart')} Insight Kelas Saya</a>
            <a class="button secondary" href="/calendar/">${icon('calendar')} Kelola Jadwal &amp; Agenda</a>
          </div>
        </div>
        <div class="hero-art" aria-hidden="true">
          <div class="orbit"></div><div class="book-art"></div>
          <div class="art-card">${icon('users')}<strong>Dosen</strong>${num(s.unique_students || 0)} Mahasiswa</div>
        </div>
      </section>

      <section class="metrics" aria-label="Ringkasan Pengajaran">
        ${metric('Kelas Diampu', num(s.total_courses || 0), 'Mata kuliah aktif Anda', 'book')}
        ${metric('Mahasiswa Saya', num(s.unique_students || 0), `${num(s.total_enrollments || 0)} total pendaftaran kelas`, 'users', 'purple')}
        ${metric('Jadwal Mengajar', num(s.total_schedules || 0), 'Sesi mingguan ruang & lab', 'clock', 'blue')}
        ${metric('Materi Belajar', num(s.total_materials || 0), 'Modul pada kelas Anda', 'folder', 'gold')}
      </section>

      <div class="dashboard-grid">
        <section class="panel">
          <div class="panel-head">
            <div><h2>Partisipasi Mahasiswa per Kelas Saya</h2><p>Khusus mata kuliah yang Anda ampu</p></div>
            <a class="text-link" href="/course-members/">Peserta Kelas ↗</a>
          </div>
          ${chart(myCourses)}
        </section>
        <section class="panel">
          <div class="panel-head"><div><h2>Agenda &amp; Deadline Terdekat</h2><p>Anda dapat menambah agenda di menu Kalender</p></div><a class="text-link" href="/calendar/">Buka Kalender ↗</a></div>
          <div class="event-feed">${upcomingHtml}</div>
        </section>
      </div>
    `;
    return;
  }

  // ADMINISTRATOR DASHBOARD (Akses Penuh)
  const ranked = [...state.courses].sort((a, b) => b.member_count - a.member_count).slice(0, 5);
  content.innerHTML = `
    <section class="hero">
      <div class="hero-copy">
        <p class="eyebrow">PANEL ADMINISTRATOR · AKSES PENUH SISTEM</p>
        <h2>Kendali Penuh Portal Akademik,<br>Statistik, ORM &amp; REST API.</h2>
        <p>Anda login sebagai <strong>Administrator</strong> dengan akses penuh ke seluruh data pengguna, statistik keseluruhan sistem, laboratorium optimasi ORM, API Playground, dan Swagger OpenAPI.</p>
        <div class="hero-actions">
          <a class="button primary" href="/course-stat/">${icon('chart')} Statistik Sistem</a>
          <a class="button secondary" href="/profiling/">${icon('pulse')} Optimasi ORM</a>
          <a class="button secondary" href="/api-playground/">${icon('terminal')} API Playground</a>
          <a class="button secondary" href="/api/docs/">${icon('file')} Swagger Docs</a>
        </div>
      </div>
      <div class="hero-art" aria-hidden="true">
        <div class="orbit"></div><div class="book-art"></div>
        <div class="art-card">${icon('settings')}<strong>Admin</strong>Full Control</div>
      </div>
    </section>

    <section class="metrics" aria-label="Ringkasan Sistem">
      ${metric('Mata Kuliah', num(counts.courses ?? state.courses.length), 'Total seluruh katalog', 'book')}
      ${metric('Gedung & Ruang', `${num(counts.buildings || 0)} / ${num(counts.rooms || 0)}`, 'Terpetakan di Peta Kampus', 'map', 'purple')}
      ${metric('Total Pengguna', num(counts.users || 0), 'Akun dosen & mahasiswa', 'users', 'blue')}
      ${metric('Total Pendaftaran', num(counts.enrollments || 0), 'Partisipasi seluruh kelas', 'chart', 'gold')}
    </section>

    <div class="dashboard-grid">
      <section class="panel">
        <div class="panel-head"><div><h2>Partisipasi Seluruh Mata Kuliah</h2><p>Ringkasan pendaftaran lintas kelas</p></div><a class="text-link" href="/course-stat/">Statistik Lengkap ↗</a></div>
        ${chart(ranked)}
      </section>
      <section class="panel">
        <div class="panel-head"><div><h2>Agenda &amp; Deadline Terdekat</h2><p>Sinkron dengan Kalender Akademik</p></div><a class="text-link" href="/calendar/">Kalender Penuh ↗</a></div>
        <div class="event-feed">${upcomingHtml}</div>
      </section>
    </div>
  `;
}

// ============================================================================
// 2. HALAMAN PROFIL SAYA (/profile/) — REQUIREMENT #5
// ============================================================================
function renderProfilePage() {
  const p = state.profile;
  if (!p) {
    content.innerHTML = empty('Profil tidak tersedia', 'Silakan masuk menggunakan akun Anda.');
    return;
  }
  const st = p.stats || {};
  const roleTone = p.role === 'admin' ? 'red' : p.role === 'teacher' ? 'blue' : 'purple';
  const joinedStr = p.date_joined ? new Date(p.date_joined).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' }) : '—';

  const enrolledSection = `
    <section class="panel" style="margin-top:18px">
      <div class="panel-head">
        <div><h2>Daftar Kelas yang Saya Ikuti</h2><p>Mata kuliah yang terdaftar atas akun Anda sendiri</p></div>
        <a class="text-link" href="/all-courses/">Cari Mata Kuliah Lain ↗</a>
      </div>
      <div class="course-grid">
        ${(p.enrolled_courses || []).map((c) => `
          <article class="material-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:8px">
              <span class="pill">${e(c.code || 'MATKUL')} · ${num(c.credits)} SKS</span>
              <span class="pill purple">${e(c.member_role_label)}</span>
            </div>
            <h3>${e(c.name)}</h3>
            <p style="font-size:12px;color:var(--muted);margin-bottom:8px">Dosen Pengampu: <strong>${e(c.teacher_name)}</strong> · Semester ${num(c.semester)}</p>
            <div style="font-size:11px;color:#4f6870;margin-bottom:12px">
              ${(c.schedules || []).map((s) => `<div>• ${e(s.day_name)} ${e(s.start_time)}–${e(s.end_time)} · Ruang ${e(s.room_code)}</div>`).join('') || '<div>• Jadwal fleksibel</div>'}
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="button secondary small" data-detail="${c.id}">Detail Kelas</button>
              <button type="button" class="button danger small" data-unenroll="${c.id}">Keluar Kelas</button>
            </div>
          </article>
        `).join('') || empty('Belum ada kelas yang diikuti', 'Buka menu Mata Kuliah lalu klik "+ Daftar" untuk mengikuti kelas.', '/all-courses/', 'Jelajahi Mata Kuliah')}
      </div>
    </section>
  `;

  const teachingSection = `
    <section class="panel" style="margin-top:18px">
      <div class="panel-head">
        <div><h2>Daftar Kelas yang Saya Ampu</h2><p>Mata kuliah di mana Anda tercatat sebagai Dosen Pengampu</p></div>
        <a class="text-link" href="/users/">Lihat Mahasiswa Saya ↗</a>
      </div>
      <div class="course-grid">
        ${(p.teaching_courses || []).map((c) => `
          <article class="material-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:8px">
              <span class="pill blue">${e(c.code || 'MATKUL')} · ${num(c.credits)} SKS</span>
              <span class="pill">${num(c.member_count)} mahasiswa</span>
            </div>
            <h3>${e(c.name)}</h3>
            <p style="font-size:12px;color:var(--muted);margin-bottom:8px">Semester ${num(c.semester)} · ${num(c.content_count)} materi belajar</p>
            <div style="font-size:11px;color:#4f6870;margin-bottom:12px">
              ${(c.schedules || []).map((s) => `<div>• ${e(s.day_name)} ${e(s.start_time)}–${e(s.end_time)} · Ruang ${e(s.room_code)}</div>`).join('') || '<div>• Belum ada jadwal ruang</div>'}
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <a class="button primary small" href="/course-members/?q=${encodeURIComponent(c.name)}">Daftar Peserta</a>
              <button type="button" class="button secondary small" data-detail="${c.id}">Detail</button>
            </div>
          </article>
        `).join('') || empty('Belum ada mata kuliah yang diampu', 'Hubungi administrator untuk penugasan mata kuliah.')}
      </div>
    </section>
  `;

  const adminShortcutSection = `
    <section class="panel" style="margin-top:18px">
      <div class="panel-head">
        <div><h2>Pintasan Kendali Administrator</h2><p>Fitur khusus yang hanya tersedia untuk peran Administrator</p></div>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <a class="button primary" href="/course-stat/">${icon('chart')} Statistik Sistem</a>
        <a class="button secondary" href="/profiling/">${icon('pulse')} Optimasi ORM</a>
        <a class="button secondary" href="/users/">${icon('users')} Semua Pengguna</a>
        <a class="button secondary" href="/api-playground/">${icon('terminal')} API Playground</a>
        <a class="button secondary" href="/api/docs/">${icon('file')} Swagger OpenAPI</a>
        <a class="button secondary" href="/admin/">${icon('settings')} Django Admin</a>
      </div>
    </section>
  `;

  content.innerHTML = `
    <div class="dashboard-grid">
      <section class="panel">
        <div style="display:flex;align-items:center;gap:16px;margin-bottom:18px">
          <span class="avatar" style="width:62px;height:62px;font-size:22px;border-radius:16px">${initial(p.username)}</span>
          <div>
            <span class="pill ${roleTone}" style="margin-bottom:6px">${e(p.role_label)}</span>
            <h2 style="font-size:21px;margin:0">${e(p.full_name)}</h2>
            <small style="color:var(--muted)">@${e(p.username)} · Bergabung ${e(joinedStr)}</small>
          </div>
        </div>
        ${statRow('Username', '@' + p.username)}
        ${statRow('Nama Lengkap', p.full_name)}
        ${statRow('Email', p.email || 'Belum diisi')}
        ${statRow('Status Peran', p.role_label)}
        ${p.role === 'student' ? statRow('Jumlah Kelas Diikuti', num(st.enrolled_courses) + ' mata kuliah') : ''}
        ${p.role === 'teacher' ? statRow('Jumlah Kelas Diampu', num(st.teaching_courses) + ' mata kuliah') : ''}
        ${p.role === 'teacher' ? statRow('Total Mahasiswa di Kelas Saya', num(st.total_students_in_my_classes) + ' mahasiswa') : ''}
        ${statRow('Target Belajar Selesai', `${num(st.study_tasks_done)} dari ${num(st.study_tasks_total)} target`)}

        <div class="notice" style="margin-top:16px">
          <strong>Cakupan Hak Akses (${e(p.role_label)}):</strong>
          <ul style="margin:6px 0 0;padding-left:18px">
            ${(p.access_scope || []).map((line) => `<li>${e(line)}</li>`).join('')}
          </ul>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div><h2>Perbarui Data Profil Saya</h2><p>Anda hanya dapat mengubah data diri milik akun sendiri.</p></div>
        </div>
        <form id="profile-edit-form" class="form-grid">
          <label class="form-field">Nama Depan
            <input name="first_name" value="${e(p.first_name || '')}" placeholder="Nama depan">
          </label>
          <label class="form-field">Nama Belakang
            <input name="last_name" value="${e(p.last_name || '')}" placeholder="Nama belakang">
          </label>
          <label class="form-field full">Alamat Email
            <input type="email" name="email" value="${e(p.email || '')}" placeholder="nama@campus.ac.id">
          </label>
          <div class="form-field full" id="profile-save-msg"></div>
          <div class="form-field full" style="flex-direction:row;gap:10px">
            <button type="submit" class="button primary">Simpan Perubahan</button>
          </div>
        </form>
      </section>
    </div>

    ${p.role === 'student' ? enrolledSection : ''}
    ${p.role === 'teacher' ? teachingSection : ''}
    ${p.role === 'admin' ? adminShortcutSection + (p.teaching_courses.length ? teachingSection : '') : ''}
  `;

  document.querySelector('#profile-edit-form')?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.currentTarget);
    const msgBox = document.querySelector('#profile-save-msg');
    try {
      state.profile = await apiFetch('/api/v1/auth/me/', {
        method: 'PATCH',
        body: {
          first_name: fd.get('first_name'),
          last_name: fd.get('last_name'),
          email: fd.get('email')
        }
      });
      renderProfilePage();
      const refreshedMsg = document.querySelector('#profile-save-msg');
      if (refreshedMsg) refreshedMsg.innerHTML = '<div class="notice">Data profil Anda berhasil diperbarui.</div>';
    } catch (err) {
      msgBox.innerHTML = `<div class="notice error">${e(err.message)}</div>`;
    }
  });
}

// ============================================================================
// 3. INSIGHT KELAS DOSEN (/teacher-insights/)
// ============================================================================
function renderTeacherInsightsPage() {
  const ins = state.teacherInsights || { summary: {}, courses: [] };
  const s = ins.summary || {};
  const list = ins.courses || [];
  content.innerHTML = `
    <section class="metrics">
      ${metric('Kelas Diampu', num(s.total_courses || 0), 'Mata kuliah aktif Anda', 'book')}
      ${metric('Mahasiswa Unik', num(s.unique_students || 0), 'Terdaftar pada kelas Anda', 'users', 'purple')}
      ${metric('Total Pendaftaran', num(s.total_enrollments || 0), 'Akumulasi peserta kelas', 'chart', 'blue')}
      ${metric('Materi & Jadwal', `${num(s.total_materials || 0)} / ${num(s.total_schedules || 0)}`, 'Modul ajar & sesi ruang', 'folder', 'gold')}
    </section>
    <div class="dashboard-grid">
      <section class="panel">
        <div class="panel-head"><div><h2>Distribusi Peserta di Kelas Saya</h2><p>Hanya menampilkan mata kuliah yang Anda ampu</p></div></div>
        ${chart(list)}
      </section>
      <section class="panel table-panel">
        <div class="panel-head" style="padding:20px 20px 10px;margin:0"><div><h2>Rincian Mata Kuliah</h2><p>Ringkasan kapasitas &amp; materi per kelas</p></div></div>
        <div class="table-scroll">
          <table>
            <thead><tr><th>MATA KULIAH</th><th>SKS</th><th>PESERTA</th><th>MATERI</th><th>JADWAL</th></tr></thead>
            <tbody>
              ${list.map((c) => `<tr><td><strong>${e(c.name)}</strong><br><small>${e(c.code || '')}</small></td><td>${num(c.credits)}</td><td><span class="pill">${num(c.member_count)}</span></td><td>${num(c.content_count)}</td><td>${num(c.schedule_count)} sesi</td></tr>`).join('') || '<tr><td colspan="5">Belum ada kelas yang diampu.</td></tr>'}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  `;
}

// ============================================================================
// 4. PETA KAMPUS INTERAKTIF (/campus-map/)
// ============================================================================
function renderCampusMap() {
  if (!state.selectedBuildingCode && state.buildings.length) {
    state.selectedBuildingCode = state.buildings[0].code;
  }

  content.innerHTML = `
    ${toolbar(
      'Cari gedung, fasilitas, atau kode ruang (mis. H.4.5, Lab PSS)…',
      `<select id="map-cat" aria-label="Filter kategori gedung">
        <option value="all">Semua Kategori Gedung</option>
        <option value="academic">Gedung Kuliah</option>
        <option value="lab">Laboratorium Komputer</option>
        <option value="library">Perpustakaan</option>
        <option value="admin">Rektorat &amp; Administrasi</option>
        <option value="facility">Fasilitas Kampus</option>
      </select>`
    )}
    <div class="map-layout">
      <section class="panel map-stage-card">
        <div class="map-stage-bar">
          <div>
            <strong style="font-size:14px">Peta Satelit &amp; Denah Universitas Dian Nuswantoro Semarang</strong>
            <div style="font-size:11px;color:var(--muted)">Jl. Imam Bonjol No. 207 &amp; Jl. Nakula I, Semarang · Klik pin gedung untuk melihat ruangan &amp; jadwal.</div>
          </div>
          <div class="segmented" role="tablist" aria-label="Mode tampilan peta">
            <button type="button" id="mode-svg" class="${state.mapMode === 'svg' ? 'active' : ''}">Denah Interaktif</button>
            <button type="button" id="mode-osm" class="${state.mapMode === 'osm' ? 'active' : ''}">Peta Satelit UDINUS</button>
          </div>
        </div>
        <div id="svg-map-box" class="campus-svg-wrap"></div>
        <div id="osm-map-box" class="leaflet-box"></div>
        <div class="map-legend">
          ${Object.values(categoryColors).map((c) => `<span><i class="legend-dot" style="background:${c.fill}"></i>${e(c.label)}</span>`).join('')}
        </div>
      </section>

      <aside class="panel" id="building-inspector" aria-live="polite"></aside>
    </div>

    <div class="section-heading">
      <div><h2>Direktori Gedung &amp; Ruangan</h2><p>Klik kartu gedung untuk memfokuskan lokasi dan jadwal ruangannya.</p></div>
    </div>
    <div class="building-cards" id="building-card-list"></div>
  `;

  const catSelect = document.querySelector('#map-cat');
  catSelect.value = state.mapCategory;
  catSelect.addEventListener('change', (ev) => {
    state.mapCategory = ev.target.value;
    drawMapElements();
  });

  document.querySelector('#mode-svg').addEventListener('click', () => switchMapMode('svg'));
  document.querySelector('#mode-osm').addEventListener('click', () => switchMapMode('osm'));

  setupSearch(drawMapElements);
  drawMapElements();
}

function getFilteredBuildings() {
  const q = state.query.toLowerCase().trim();
  return state.buildings.filter((b) => {
    if (state.mapCategory !== 'all' && b.category !== state.mapCategory) return false;
    if (!q) return true;
    const roomText = (b.rooms || []).map((r) => `${r.code} ${r.name}`).join(' ');
    return `${b.code} ${b.name} ${b.facilities} ${b.description} ${roomText}`.toLowerCase().includes(q);
  });
}

function drawSvgBlueprint(filtered) {
  const box = document.querySelector('#svg-map-box');
  if (!box) return;
  const nodes = filtered.map((b) => {
    const col = categoryColors[b.category] || categoryColors.academic;
    const isSel = b.code === state.selectedBuildingCode;
    const cx = Math.min(90, Math.max(10, Number(b.map_x || 50))) * 8;
    const cy = Math.min(88, Math.max(12, Number(b.map_y || 50))) * 5;
    return `
      <g class="b-node" data-bcode="${e(b.code)}" transform="translate(${cx}, ${cy})">
        ${isSel ? `<circle r="44" fill="${col.fill}" opacity="0.16"></circle><circle r="36" fill="none" stroke="${col.fill}" stroke-width="2" stroke-dasharray="5 4"></circle>` : ''}
        <rect class="b-box" x="-46" y="-24" width="92" height="48" rx="11" fill="${isSel ? col.fill : '#ffffff'}" stroke="${col.fill}" stroke-width="${isSel ? 3 : 2}"></rect>
        <text x="0" y="-4" text-anchor="middle" font-size="12" font-weight="700" fill="${isSel ? '#ffffff' : col.fill}">${e(b.code)}</text>
        <text x="0" y="12" text-anchor="middle" font-size="9.5" font-weight="600" fill="${isSel ? '#e6faf5' : '#4a626a'}">${num(b.room_count)} ruang · ${num(b.floors)} lt</text>
      </g>
    `;
  }).join('');

  box.innerHTML = `
    <svg class="campus-svg" viewBox="0 0 800 500" role="img" aria-label="Denah Interaktif Kampus">
      <defs>
        <pattern id="grid-pat" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#d9eae3" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="800" height="500" fill="url(#grid-pat)"/>
      <rect x="130" y="110" width="540" height="310" rx="34" fill="#dfeee7" stroke="#c7dfd4" stroke-width="2"/>
      <ellipse cx="410" cy="265" rx="115" ry="62" fill="#cde5d9"/>
      <text x="410" y="269" text-anchor="middle" font-size="11" font-weight="700" fill="#4e7c6a" letter-spacing="1.2">PLAZA &amp; TAMAN KAMPUS</text>
      <path d="M 0 52 L 800 52" stroke="#ffffff" stroke-width="24"/>
      <path d="M 0 52 L 800 52" stroke="#b6cbc4" stroke-width="2" stroke-dasharray="10 8"/>
      <text x="26" y="34" font-size="10" font-weight="700" fill="#5e7873">JL. IMAM BONJOL (GERBANG UTAMA UTARA)</text>
      <path d="M 742 52 L 742 500" stroke="#ffffff" stroke-width="20"/>
      <text x="724" y="476" text-anchor="end" font-size="10" font-weight="700" fill="#5e7873">ZONA TIMUR · JL. NAKULA I</text>
      <path d="M 408 52 L 408 440 M 170 255 L 660 255" stroke="#f6faf8" stroke-width="11" stroke-linecap="round"/>
      ${nodes}
    </svg>
  `;

  box.querySelectorAll('[data-bcode]').forEach((el) => {
    el.addEventListener('click', () => {
      state.selectedBuildingCode = el.dataset.bcode;
      drawMapElements();
    });
  });
}

async function ensureLeafletLoaded() {
  if (window.L) return true;
  return new Promise((resolve) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
    document.head.appendChild(link);

    const script = document.createElement('script');
    script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
    script.onload = () => resolve(Boolean(window.L));
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
  });
}

async function switchMapMode(mode) {
  state.mapMode = mode;
  document.querySelector('#mode-svg')?.classList.toggle('active', mode === 'svg');
  document.querySelector('#mode-osm')?.classList.toggle('active', mode === 'osm');
  const svgBox = document.querySelector('#svg-map-box');
  const osmBox = document.querySelector('#osm-map-box');
  if (mode === 'svg') {
    svgBox.style.display = 'block';
    osmBox.style.display = 'none';
    if (state.leafletMap) { state.leafletMap.remove(); state.leafletMap = null; }
    state.leafletMarkers = {};
    drawMapElements();
    return;
  }
  svgBox.style.display = 'none';
  osmBox.style.display = 'block';
  osmBox.innerHTML = '<div style="padding:36px;text-align:center;color:var(--muted)">Memuat Citra Satelit Universitas Dian Nuswantoro Semarang…</div>';
  const ok = await ensureLeafletLoaded();
  if (!ok) {
    osmBox.innerHTML = empty('Peta Satelit membutuhkan koneksi internet', 'Gunakan tab "Denah Interaktif" yang berjalan 100% tanpa internet.');
    return;
  }
  osmBox.innerHTML = '';
  if (state.leafletMap) { state.leafletMap.remove(); state.leafletMap = null; }

  // Koordinat pusat Kampus Universitas Dian Nuswantoro (UDINUS) Semarang
  const centerBuilding = state.buildings.find((b) => b.code === state.selectedBuildingCode) || state.buildings[0];
  const lat = centerBuilding ? centerBuilding.latitude : -6.98260;
  const lng = centerBuilding ? centerBuilding.longitude : 110.40905;

  state.leafletMap = window.L.map(osmBox, { zoomControl: true }).setView([lat, lng], 18);

  // Layer 1 (Default): Citra Satelit Resolusi Tinggi Esri World Imagery + Label Jalan
  const esriSat = window.L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {
      maxZoom: 19,
      attribution: 'Citra Satelit &copy; Esri · Kampus UDINUS Semarang'
    }
  );
  const esriLabels = window.L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}',
    { maxZoom: 19, opacity: 0.85 }
  );
  const satelliteGroup = window.L.layerGroup([esriSat, esriLabels]).addTo(state.leafletMap);

  // Layer 2 (Alternatif): Peta Jalan CartoDB Voyager (bebas blokir localhost)
  const cartoStreets = window.L.tileLayer(
    'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png',
    {
      maxZoom: 20,
      subdomains: 'abcd',
      attribution: '&copy; OpenStreetMap &copy; CARTO · UDINUS Semarang'
    }
  );

  window.L.control.layers(
    { 'Satelit UDINUS (Esri)': satelliteGroup, 'Peta Jalan (Carto)': cartoStreets },
    null,
    { position: 'topright' }
  ).addTo(state.leafletMap);

  state.leafletMarkers = {};
  const filtered = getFilteredBuildings();
  filtered.forEach((b) => {
    const col = categoryColors[b.category] || categoryColors.academic;
    const pinIcon = window.L.divIcon({
      className: 'udinus-pin-wrap',
      html: `<div class="udinus-pin ${b.code === state.selectedBuildingCode ? 'active' : ''}" style="--pin-color:${col.fill}"><span>${e(b.code)}</span></div>`,
      iconSize: [64, 30],
      iconAnchor: [32, 30],
      popupAnchor: [0, -28]
    });
    const marker = window.L.marker([b.latitude, b.longitude], { icon: pinIcon }).addTo(state.leafletMap);
    marker.bindPopup(
      `<div style="min-width:190px;font-family:'Segoe UI',sans-serif">` +
      `<strong style="color:#142b36">${e(b.code)} — ${e(b.name)}</strong><br>` +
      `<span style="font-size:11px;color:#5c7078">${e(b.address)}</span><br>` +
      `<span style="font-size:11px;color:#087d72;font-weight:600">${e(b.open_hours)} · ${num(b.room_count)} ruangan</span>` +
      `</div>`
    );
    marker.on('click', () => {
      state.selectedBuildingCode = b.code;
      renderBuildingInspector(b);
      highlightSelectedMapCard();
    });
    state.leafletMarkers[b.code] = marker;
    if (b.code === state.selectedBuildingCode) marker.openPopup();
  });

  if (filtered.length > 1) {
    const bounds = window.L.latLngBounds(filtered.map((b) => [b.latitude, b.longitude]));
    state.leafletMap.fitBounds(bounds.pad(0.28), { maxZoom: 18 });
  }
}

function highlightSelectedMapCard() {
  document.querySelectorAll('[data-pick-b]').forEach((card) => {
    card.classList.toggle('selected', card.dataset.pickB === state.selectedBuildingCode);
  });
}

function renderBuildingInspector(building) {
  const panel = document.querySelector('#building-inspector');
  if (!panel) return;
  if (!building) {
    panel.innerHTML = empty('Gedung tidak ditemukan', 'Ubah kata kunci pencarian atau pilih kategori lain.');
    return;
  }
  const col = categoryColors[building.category] || categoryColors.academic;
  const bSchedules = state.schedules.filter((s) => s.room && s.room.building_code === building.code);

  panel.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
      <span class="pill" style="background:${col.soft};color:${col.fill}">${e(building.category_label)}</span>
      <span class="code-tag">${e(building.code)} · ${num(building.floors)} Lantai</span>
    </div>
    <h2 style="font-size:18px;margin-bottom:6px">${e(building.name)}</h2>
    <p style="font-size:12px;color:var(--muted);margin-bottom:12px">${e(building.description)}</p>
    ${statRow('Alamat / Zona', building.address)}
    ${statRow('Jam Operasional', building.open_hours)}
    ${statRow('Koordinat GPS', `${building.latitude.toFixed(5)}, ${building.longitude.toFixed(5)}`)}
    <div style="margin:12px 0">
      <small style="font-weight:700;color:var(--muted);display:block;margin-bottom:6px">FASILITAS GEDUNG</small>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        ${building.facilities.split(',').map((f) => `<span class="pill neutral">${e(f.trim())}</span>`).join('')}
      </div>
    </div>

    <div style="margin-top:14px">
      <small style="font-weight:700;color:var(--muted);display:block">DAFTAR RUANG (${num((building.rooms || []).length)})</small>
      <div class="room-chip-list">
        ${(building.rooms || []).map((r) => `
          <div class="room-item">
            <div><strong>${e(r.code)}</strong> · ${e(r.name)}<br><small style="color:var(--muted)">Lantai ${num(r.floor)} · ${e(r.room_type_label)}</small></div>
            <span class="pill">${num(r.capacity)} kursi</span>
          </div>
        `).join('') || '<small style="color:var(--muted)">Belum ada data ruang spesifik.</small>'}
      </div>
    </div>

    <div style="margin-top:14px">
      <small style="font-weight:700;color:var(--muted);display:block">JADWAL KULIAH DI GEDUNG INI (${num(bSchedules.length)})</small>
      <div class="room-chip-list">
        ${bSchedules.map((s) => `
          <div class="room-item">
            <div><strong>${e(s.course.name)}</strong><br><small style="color:var(--muted)">${e(s.day_name)} ${e(s.start_time)}–${e(s.end_time)} · Ruang ${e(s.room.code)}</small></div>
            <span class="pill blue">${e(s.session_type_label)}</span>
          </div>
        `).join('') || '<small style="color:var(--muted)">Tidak ada jadwal kuliah mingguan di gedung ini.</small>'}
      </div>
    </div>

    <div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap">
      <a class="button primary small" href="${e(safeURL(building.google_maps_url))}" target="_blank" rel="noopener noreferrer">${icon('pin')} Buka Google Maps ↗</a>
    </div>
  `;
}

function drawMapElements() {
  const filtered = getFilteredBuildings();
  document.querySelector('#result-count').textContent = `${filtered.length} gedung`;
  if (!filtered.some((b) => b.code === state.selectedBuildingCode)) {
    state.selectedBuildingCode = filtered[0] ? filtered[0].code : '';
  }
  const selected = filtered.find((b) => b.code === state.selectedBuildingCode) || null;

  if (state.mapMode === 'svg') {
    drawSvgBlueprint(filtered);
  } else if (state.leafletMap && selected && state.leafletMarkers && state.leafletMarkers[selected.code]) {
    state.leafletMap.flyTo([selected.latitude, selected.longitude], 18, { duration: 0.6 });
    state.leafletMarkers[selected.code].openPopup();
  }
  renderBuildingInspector(selected);

  const listEl = document.querySelector('#building-card-list');
  if (listEl) {
    listEl.innerHTML = filtered.map((b) => {
      const col = categoryColors[b.category] || categoryColors.academic;
      return `<article class="b-card ${b.code === state.selectedBuildingCode ? 'selected' : ''}" data-pick-b="${e(b.code)}">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
          <span class="pill" style="background:${col.soft};color:${col.fill}">${e(b.code)}</span>
          <small style="color:var(--muted)">${num(b.floors)} lantai · ${num(b.room_count)} ruang</small>
        </div>
        <h3 style="font-size:14px;margin-bottom:4px">${e(b.name)}</h3>
        <p style="font-size:11px;color:var(--muted);margin-bottom:8px">${e(b.open_hours)}</p>
        <span class="text-link">Lihat ruangan &amp; jadwal →</span>
      </article>`;
    }).join('') || empty('Tidak ada gedung yang cocok', 'Coba hapus filter kategori atau kata kunci pencarian.');

    listEl.querySelectorAll('[data-pick-b]').forEach((card) => {
      card.addEventListener('click', () => {
        state.selectedBuildingCode = card.dataset.pickB;
        drawMapElements();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    });
  }
}

// ============================================================================
// 5. KALENDER MATKUL & JADWAL MINGGUAN (/calendar/)
// ============================================================================
function renderCalendarPage() {
  content.innerHTML = `
    <div class="cal-grid-layout">
      <section class="panel">
        <div class="panel-head">
          <div>
            <h2 id="cal-month-label">Kalender Akademik</h2>
            <p>Klik tanggal untuk memfilter agenda ujian, tugas, seminar, dan libur kampus.</p>
          </div>
          <div style="display:flex;gap:6px">
            <button type="button" class="button secondary small" id="cal-prev">←</button>
            <button type="button" class="button secondary small" id="cal-today">Bulan Ini</button>
            <button type="button" class="button secondary small" id="cal-next">→</button>
          </div>
        </div>
        <div class="month-grid" id="month-grid"></div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <h2>Agenda &amp; Deadline</h2>
            <p id="selected-date-caption">Menampilkan agenda bulan berjalan</p>
          </div>
          ${isTeacherOrAdmin ? `<button type="button" class="button primary small" id="btn-add-event">${icon('plus')} Agenda</button>` : ''}
        </div>
        <div style="display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap">
          <select id="event-type-filter" aria-label="Filter jenis agenda" style="height:34px;border:1px solid #d7e3e3;border-radius:8px;padding:0 10px;font-size:11.5px;flex:1">
            <option value="all">Semua Jenis Agenda</option>
            <option value="exam">Ujian (UTS / UAS)</option>
            <option value="assignment">Deadline Tugas</option>
            <option value="seminar">Seminar &amp; Workshop</option>
            <option value="holiday">Libur Akademik</option>
            <option value="announcement">Agenda Kampus</option>
          </select>
          <button type="button" class="button secondary small" id="clear-date-filter" style="display:none">Reset Tanggal</button>
        </div>
        <div class="event-feed" id="calendar-event-list"></div>
      </section>
    </div>

    <div class="section-heading">
      <div>
        <h2>Jadwal Mingguan Mata Kuliah</h2>
        <p>Terintegrasi dengan ruang laboratorium &amp; gedung pada Peta Kampus.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <select id="day-filter" aria-label="Filter hari kuliah" style="height:36px;border:1px solid #d7e3e3;border-radius:8px;padding:0 10px;font-size:12px;background:#fff">
          <option value="all">Senin – Sabtu</option>
          <option value="1">Senin</option>
          <option value="2">Selasa</option>
          <option value="3">Rabu</option>
          <option value="4">Kamis</option>
          <option value="5">Jumat</option>
          <option value="6">Sabtu</option>
        </select>
        <select id="session-filter" aria-label="Filter jenis sesi" style="height:36px;border:1px solid #d7e3e3;border-radius:8px;padding:0 10px;font-size:12px;background:#fff">
          <option value="all">Semua Sesi</option>
          <option value="lecture">Kuliah Teori</option>
          <option value="lab">Praktikum Lab</option>
          <option value="responsi">Responsi</option>
        </select>
      </div>
    </div>
    <div class="timetable-grid" id="timetable-grid"></div>
  `;

  document.querySelector('#cal-prev').addEventListener('click', () => {
    state.calMonth -= 1;
    if (state.calMonth < 0) { state.calMonth = 11; state.calYear -= 1; }
    state.selectedDate = '';
    drawMonthAndEvents();
  });
  document.querySelector('#cal-next').addEventListener('click', () => {
    state.calMonth += 1;
    if (state.calMonth > 11) { state.calMonth = 0; state.calYear += 1; }
    state.selectedDate = '';
    drawMonthAndEvents();
  });
  document.querySelector('#cal-today').addEventListener('click', () => {
    const t = new Date();
    state.calYear = t.getFullYear();
    state.calMonth = t.getMonth();
    state.selectedDate = '';
    drawMonthAndEvents();
  });
  document.querySelector('#event-type-filter').addEventListener('change', (ev) => {
    state.eventTypeFilter = ev.target.value;
    drawMonthAndEvents();
  });
  document.querySelector('#clear-date-filter').addEventListener('click', () => {
    state.selectedDate = '';
    drawMonthAndEvents();
  });
  document.querySelector('#day-filter').addEventListener('change', (ev) => {
    state.dayFilter = ev.target.value;
    drawTimetable();
  });
  document.querySelector('#session-filter').addEventListener('change', (ev) => {
    state.sessionFilter = ev.target.value;
    drawTimetable();
  });
  document.querySelector('#btn-add-event')?.addEventListener('click', openAddEventModal);

  drawMonthAndEvents();
  drawTimetable();
}

function drawMonthAndEvents() {
  const monthNames = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
  document.querySelector('#cal-month-label').textContent = `${monthNames[state.calMonth]} ${state.calYear}`;

  const firstDay = new Date(state.calYear, state.calMonth, 1);
  const startOffset = (firstDay.getDay() + 6) % 7;
  const daysInMonth = new Date(state.calYear, state.calMonth + 1, 0).getDate();
  const todayStr = `${nowDate.getFullYear()}-${String(nowDate.getMonth() + 1).padStart(2, '0')}-${String(nowDate.getDate()).padStart(2, '0')}`;

  const dows = ['SEN', 'SEL', 'RAB', 'KAM', 'JUM', 'SAB', 'MIN'].map((d) => `<div class="month-dow">${d}</div>`).join('');
  const cells = [];
  for (let i = 0; i < startOffset; i++) cells.push('<div class="month-cell muted"></div>');

  for (let d = 1; d <= daysInMonth; d++) {
    const dateKey = `${state.calYear}-${String(state.calMonth + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    const dayEvents = state.events.filter((ev) => ev.date_only === dateKey && (state.eventTypeFilter === 'all' || ev.event_type === state.eventTypeFilter));
    const isToday = dateKey === todayStr;
    const isSel = dateKey === state.selectedDate;
    cells.push(`
      <div class="month-cell ${isToday ? 'today' : ''} ${isSel ? 'selected' : ''}" data-date="${dateKey}">
        <span class="day-num">${d}</span>
        ${dayEvents.slice(0, 2).map((ev) => `<span class="ev-mini ${e(ev.event_type)}" title="${e(ev.title)}">${e(ev.title)}</span>`).join('')}
        ${dayEvents.length > 2 ? `<small style="font-size:8.5px;color:var(--muted)">+${dayEvents.length - 2} lagi</small>` : ''}
      </div>
    `);
  }

  const grid = document.querySelector('#month-grid');
  grid.innerHTML = dows + cells.join('');
  grid.querySelectorAll('[data-date]').forEach((cell) => {
    cell.addEventListener('click', () => {
      state.selectedDate = state.selectedDate === cell.dataset.date ? '' : cell.dataset.date;
      drawMonthAndEvents();
    });
  });

  const clearBtn = document.querySelector('#clear-date-filter');
  const caption = document.querySelector('#selected-date-caption');
  const activeMonthPrefix = `${state.calYear}-${String(state.calMonth + 1).padStart(2, '0')}`;
  if (state.selectedDate) {
    clearBtn.style.display = 'inline-flex';
    caption.textContent = `Agenda pada tanggal ${state.selectedDate}`;
  } else {
    clearBtn.style.display = 'none';
    caption.textContent = `Agenda bulan ${monthNames[state.calMonth]} ${state.calYear}`;
  }

  const filteredEvents = state.events.filter((ev) => {
    if (state.eventTypeFilter !== 'all' && ev.event_type !== state.eventTypeFilter) return false;
    if (state.selectedDate) return ev.date_only === state.selectedDate;
    return (ev.date_only || '').startsWith(activeMonthPrefix);
  });

  document.querySelector('#calendar-event-list').innerHTML = filteredEvents.map((ev) => {
    const m = eventTypeMeta[ev.event_type] || eventTypeMeta.announcement;
    return `<article class="event-card ${ev.is_important ? 'important' : ''}">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
        <span class="pill ${m.pill}">${e(m.label)}</span>
        ${ev.is_important ? '<span class="pill red">PENTING</span>' : ''}
      </div>
      <strong style="font-size:13.5px">${e(ev.title)}</strong>
      <p style="font-size:11.5px;color:var(--muted);margin:0">${e(ev.description)}</p>
      <div style="font-size:11px;color:#556d74;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-top:4px">
        <span>${icon('clock')} ${e(fmtDateTime(ev.start_date))}</span>
        ${ev.building ? `<a class="text-link" href="/campus-map/?building=${encodeURIComponent(ev.building.code)}">${icon('pin')} ${e(ev.building.code)}</a>` : ''}
      </div>
    </article>`;
  }).join('') || empty('Tidak ada agenda pada periode ini', 'Pilih tanggal atau bulan lain untuk melihat jadwal.');
}

function drawTimetable() {
  const days = [
    [1, 'Senin'], [2, 'Selasa'], [3, 'Rabu'],
    [4, 'Kamis'], [5, 'Jumat'], [6, 'Sabtu']
  ].filter(([numDay]) => state.dayFilter === 'all' || Number(state.dayFilter) === numDay);

  const el = document.querySelector('#timetable-grid');
  if (!el) return;
  el.innerHTML = days.map(([dayNum, dayLabel]) => {
    const items = state.schedules.filter((s) =>
      s.day_of_week === dayNum && (state.sessionFilter === 'all' || s.session_type === state.sessionFilter)
    );
    return `<section class="day-column">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding-bottom:10px">
        <h3 style="margin:0;font-size:15px">${e(dayLabel)}</h3>
        <span class="pill ${items.length ? '' : 'neutral'}">${items.length} sesi</span>
      </div>
      ${items.map((s) => `
        <div class="sched-item">
          <div class="sched-time">
            <span>${e(s.start_time)} – ${e(s.end_time)} WIB</span>
            <span class="pill ${s.session_type === 'lab' ? 'purple' : s.session_type === 'responsi' ? 'gold' : 'blue'}">${e(s.session_type_label)}</span>
          </div>
          <strong style="font-size:13px">${e(s.course.name)}</strong>
          <small style="color:var(--muted)">${e(s.course.code || '')} · ${num(s.course.credits)} SKS · ${e(s.course.teacher)}</small>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-top:4px;font-size:11px">
            ${s.room ? `<a class="text-link" href="/campus-map/?building=${encodeURIComponent(s.room.building_code)}">Ruang ${e(s.room.code)} (${e(s.room.building_code)}) ↗</a>` : '<span>Daring / TBA</span>'}
          </div>
        </div>
      `).join('') || '<p style="font-size:11.5px;color:var(--muted);margin:14px 0 0">Tidak ada perkuliahan terjadwal.</p>'}
    </section>`;
  }).join('');
}

function openAddEventModal() {
  if (!isTeacherOrAdmin) return;
  const dlg = document.querySelector('#course-dialog');
  const defDate = state.selectedDate || new Date().toISOString().slice(0, 10);
  document.querySelector('#dialog-content').innerHTML = `
    <div class="dialog-body">
      <p class="eyebrow">KALENDER AKADEMIK · KHUSUS DOSEN &amp; ADMIN</p>
      <h2 id="dialog-title">Tambah Agenda Baru</h2>
      <form id="event-create-form" class="form-grid" style="margin-top:14px">
        <label class="form-field full">Judul Agenda
          <input name="title" required placeholder="Mis. Presentasi Proyek 3 Mandiri PSS">
        </label>
        <label class="form-field">Jenis Agenda
          <select name="event_type">
            <option value="exam">Ujian (UTS / UAS)</option>
            <option value="assignment">Deadline Tugas</option>
            <option value="seminar">Seminar &amp; Workshop</option>
            <option value="announcement">Agenda Kampus</option>
            <option value="holiday">Libur Akademik</option>
          </select>
        </label>
        <label class="form-field">Lokasi Gedung
          <select name="building_id">
            <option value="">— Tanpa Gedung Spesifik —</option>
            ${state.buildings.map((b) => `<option value="${b.id}">${e(b.code)} - ${e(b.name)}</option>`).join('')}
          </select>
        </label>
        <label class="form-field">Waktu Mulai
          <input type="datetime-local" name="start_date" value="${defDate}T09:00" required>
        </label>
        <label class="form-field">Waktu Selesai
          <input type="datetime-local" name="end_date" value="${defDate}T11:00" required>
        </label>
        <label class="form-field full">Mata Kuliah Terkait (Opsional)
          <select name="course_id">
            <option value="">— Umum / Semua Mata Kuliah —</option>
            ${state.courses.map((c) => `<option value="${c.id}">${e(c.name)}</option>`).join('')}
          </select>
        </label>
        <label class="form-field full">Deskripsi
          <textarea name="description" rows="2" placeholder="Catatan ruang, link pengumpulan KULINO, dsb."></textarea>
        </label>
        <label class="form-field full" style="flex-direction:row;align-items:center;gap:8px">
          <input type="checkbox" name="is_important" checked> Tandai sebagai agenda prioritas penting
        </label>
        <div class="form-field full" id="ev-form-msg"></div>
        <div class="form-field full" style="flex-direction:row;gap:10px">
          <button type="submit" class="button primary">Simpan Agenda</button>
        </div>
      </form>
    </div>
  `;
  dlg.showModal();
  document.querySelector('#event-create-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.currentTarget);
    const msgBox = document.querySelector('#ev-form-msg');
    try {
      await apiFetch('/api/v1/events/', {
        method: 'POST',
        body: {
          title: fd.get('title'),
          event_type: fd.get('event_type'),
          building_id: fd.get('building_id') || null,
          course_id: fd.get('course_id') || null,
          start_date: fd.get('start_date'),
          end_date: fd.get('end_date'),
          description: fd.get('description') || '-',
          is_important: fd.get('is_important') === 'on'
        }
      });
      dlg.close();
      await load();
    } catch (err) {
      msgBox.innerHTML = `<div class="notice error">${e(err.message)}</div>`;
    }
  });
}

// ============================================================================
// 6. TARGET BELAJAR PRIBADI (/study-planner/)
// ============================================================================
async function renderStudyPlanner() {
  const res = await apiFetch('/api/v1/tasks/?page_size=50');
  state.tasks = res.results || [];

  const columns = [
    ['todo', 'Belum Mulai', 'neutral'],
    ['in_progress', 'Sedang Dikerjakan', 'blue'],
    ['done', 'Selesai', '']
  ];

  content.innerHTML = `
    <section class="panel">
      <div class="panel-head">
        <div>
          <h2>Tambah Target Belajar Pribadi</h2>
          <p>Tersimpan khusus untuk akun <strong>@${e(currentUsername)}</strong> (tidak terlihat oleh pengguna lain).</p>
        </div>
        <span class="pill">${state.tasks.length} target</span>
      </div>
      <form id="task-add-form" class="form-grid">
        <label class="form-field">Judul Tugas / Target
          <input name="title" required placeholder="Mis. Review materi sebelum UAS">
        </label>
        <label class="form-field">Mata Kuliah
          <select name="course_id">
            <option value="">— Target Umum —</option>
            ${state.courses.map((c) => `<option value="${c.id}">${e(c.name)}</option>`).join('')}
          </select>
        </label>
        <label class="form-field">Prioritas
          <select name="priority">
            <option value="high">Tinggi</option>
            <option value="medium" selected>Sedang</option>
            <option value="low">Rendah</option>
          </select>
        </label>
        <label class="form-field">Target Tanggal Selesai
          <input type="date" name="due_date" value="${new Date().toISOString().slice(0, 10)}">
        </label>
        <div class="form-field full" style="flex-direction:row;justify-content:flex-end">
          <button type="submit" class="button primary">${icon('plus')} Tambah Target</button>
        </div>
      </form>
    </section>

    <div class="kanban-grid">
      ${columns.map(([stKey, stLabel, pillTone]) => {
        const items = state.tasks.filter((t) => t.status === stKey);
        return `<section class="panel">
          <div class="panel-head" style="margin-bottom:8px">
            <h3 style="margin:0">${e(stLabel)}</h3>
            <span class="pill ${pillTone}">${items.length}</span>
          </div>
          ${items.map((t) => {
            const prTone = t.priority === 'high' ? 'red' : t.priority === 'medium' ? 'gold' : 'neutral';
            const nextStatus = stKey === 'todo' ? 'in_progress' : stKey === 'in_progress' ? 'done' : 'todo';
            const nextLabel = stKey === 'todo' ? 'Mulai →' : stKey === 'in_progress' ? 'Selesai ✓' : 'Buka Lagi';
            return `<article class="task-card">
              <div style="display:flex;justify-content:space-between;gap:6px;align-items:center">
                <span class="pill ${prTone}">Prioritas ${e(t.priority_label)}</span>
                ${t.due_date ? `<small style="color:var(--muted)">${e(t.due_date)}</small>` : ''}
              </div>
              <strong style="font-size:13px">${e(t.title)}</strong>
              ${t.course ? `<small style="color:var(--teal);font-weight:600">${e(t.course.name)}</small>` : ''}
              <div style="display:flex;justify-content:space-between;gap:6px;margin-top:4px">
                <button type="button" class="button secondary small" data-task-move="${t.id}" data-next="${nextStatus}">${nextLabel}</button>
                <button type="button" class="button danger small" data-task-del="${t.id}">Hapus</button>
              </div>
            </article>`;
          }).join('') || '<p style="font-size:11.5px;color:var(--muted);margin-top:12px">Belum ada item pada kolom ini.</p>'}
        </section>`;
      }).join('')}
    </div>
  `;

  document.querySelector('#task-add-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.currentTarget);
    await apiFetch('/api/v1/tasks/', {
      method: 'POST',
      body: {
        title: fd.get('title'),
        course_id: fd.get('course_id') || null,
        priority: fd.get('priority'),
        due_date: fd.get('due_date') || null
      }
    });
    await renderStudyPlanner();
  });

  content.querySelectorAll('[data-task-move]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      await apiFetch(`/api/v1/tasks/${btn.dataset.taskMove}/`, {
        method: 'PATCH',
        body: { status: btn.dataset.next }
      });
      await renderStudyPlanner();
    });
  });

  content.querySelectorAll('[data-task-del]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      await apiFetch(`/api/v1/tasks/${btn.dataset.taskDel}/`, { method: 'DELETE' });
      await renderStudyPlanner();
    });
  });
}

// ============================================================================
// 7. LIVE API PLAYGROUND (/api-playground/) — ADMIN ONLY
// ============================================================================
function renderPlayground() {
  const presets = [
    { label: '1. Healthcheck & Fitur API', method: 'GET', url: '/api/v1/health/', body: '' },
    { label: '2. Pagination & Sorting Harga Tertinggi', method: 'GET', url: '/api/v1/courses/?page=1&page_size=3&ordering=-price', body: '' },
    { label: '3. Filter Matkul Sem 4 + Search', method: 'GET', url: '/api/v1/courses/?semester=4&search=server', body: '' },
    { label: '4. Peta Kampus — Filter Gedung Lab', method: 'GET', url: '/api/v1/buildings/?category=lab', body: '' },
    { label: '5. Filter Ruang Kapasitas >= 40', method: 'GET', url: '/api/v1/rooms/?min_capacity=40&ordering=-capacity', body: '' },
    { label: '6. Jadwal Kuliah Hari Senin', method: 'GET', url: '/api/v1/schedules/?day=1', body: '' },
    { label: '7. Kalender — Filter Ujian Penting', method: 'GET', url: '/api/v1/events/?event_type=exam&important=true', body: '' },
    { label: '8. Profil Akun Saya (/auth/me/)', method: 'GET', url: '/api/v1/auth/me/', body: '' },
    { label: '9. Daftar Mahasiswa (/my-students/)', method: 'GET', url: '/api/v1/my-students/', body: '' }
  ];

  content.innerHTML = `
    <div class="playground-grid">
      <aside class="panel">
        <div class="panel-head" style="margin-bottom:10px">
          <div><h2>Skenario Uji Cepat</h2><p>Khusus Administrator</p></div>
        </div>
        ${presets.map((p, idx) => `
          <button type="button" class="preset-btn" data-preset="${idx}">
            <strong>${e(p.label)}</strong>
            <code>${e(p.method)} ${e(p.url)}</code>
          </button>
        `).join('')}
      </aside>

      <section class="panel">
        <div class="panel-head">
          <div><h2>HTTP Request &amp; Rate-Limit Inspector</h2><p>Menggunakan sesi Administrator aktif Anda secara otomatis.</p></div>
          <a class="text-link" href="/api/docs/" target="_blank">Buka Swagger UI ↗</a>
        </div>

        <form id="pg-form" style="display:grid;gap:10px;margin-bottom:16px">
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <select id="pg-method" aria-label="HTTP Method" style="height:40px;border:1px solid #d4e1e1;border-radius:8px;padding:0 12px;font-weight:700">
              <option>GET</option><option>POST</option><option>PATCH</option><option>DELETE</option>
            </select>
            <input id="pg-url" value="/api/v1/courses/?page=1&page_size=3&ordering=-price" aria-label="Endpoint URL" style="flex:1;min-width:220px;height:40px;border:1px solid #d4e1e1;border-radius:8px;padding:0 12px;font-family:Consolas,monospace;font-size:12.5px">
            <button type="submit" class="button primary">Kirim Request</button>
          </div>
          <label class="form-field" id="pg-body-wrap" style="display:none">JSON Body Payload
            <textarea id="pg-body" rows="4" style="font-family:Consolas,monospace;font-size:12px" placeholder='{"name": "Contoh"}'></textarea>
          </label>
        </form>

        <div id="pg-meta" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px"></div>
        <pre class="code-box" id="pg-output">Klik "Kirim Request" atau pilih salah satu skenario uji di sebelah kiri…</pre>
        <div style="margin-top:12px">
          <small style="font-weight:700;color:var(--muted);display:block;margin-bottom:5px">PERINTAH CURL SETARA</small>
          <pre class="code-box" id="pg-curl" style="max-height:110px;font-size:11px;background:#19313d"></pre>
        </div>
      </section>
    </div>
  `;

  const methodEl = document.querySelector('#pg-method');
  const urlEl = document.querySelector('#pg-url');
  const bodyWrap = document.querySelector('#pg-body-wrap');
  const bodyEl = document.querySelector('#pg-body');

  methodEl.addEventListener('change', () => {
    bodyWrap.style.display = ['POST', 'PATCH', 'PUT'].includes(methodEl.value) ? 'flex' : 'none';
  });

  async function runRequest() {
    const method = methodEl.value;
    const url = urlEl.value.trim();
    const headers = { Accept: 'application/json' };
    const opts = { method, headers, credentials: 'same-origin' };
    if (['POST', 'PATCH', 'PUT'].includes(method) && bodyEl.value.trim()) {
      headers['Content-Type'] = 'application/json';
      opts.body = bodyEl.value.trim();
    }
    const fullUrl = new URL(url, location.origin).href;
    document.querySelector('#pg-curl').textContent = `curl -i -X ${method} -H "Authorization: Bearer <ACCESS_TOKEN>" "${fullUrl}"`;

    const started = performance.now();
    const resp = await fetch(url, opts);
    const elapsed = Math.round(performance.now() - started);
    updateRateBadge(resp.headers);

    const limit = resp.headers.get('X-RateLimit-Limit') || '—';
    const rem = resp.headers.get('X-RateLimit-Remaining') || '—';
    const scope = resp.headers.get('X-RateLimit-Scope') || '—';
    const tone = resp.status < 300 ? '' : resp.status === 429 ? 'gold' : 'red';

    document.querySelector('#pg-meta').innerHTML = `
      <span class="pill ${tone}">HTTP ${resp.status} ${e(resp.statusText)}</span>
      <span class="pill blue">${elapsed} ms</span>
      <span class="pill purple">X-RateLimit-Remaining: ${e(rem)} / ${e(limit)} (${e(scope)})</span>
    `;
    const text = await resp.text();
    try {
      document.querySelector('#pg-output').textContent = JSON.stringify(JSON.parse(text), null, 2);
    } catch {
      document.querySelector('#pg-output').textContent = text;
    }
  }

  document.querySelector('#pg-form').addEventListener('submit', (ev) => {
    ev.preventDefault();
    runRequest();
  });

  content.querySelectorAll('[data-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const p = presets[Number(btn.dataset.preset)];
      methodEl.value = p.method;
      urlEl.value = p.url;
      bodyEl.value = p.body;
      bodyWrap.style.display = ['POST', 'PATCH', 'PUT'].includes(p.method) ? 'flex' : 'none';
      runRequest();
    });
  });

  runRequest();
}

// ============================================================================
// 8. COURSES, USERS (ROLE-SCOPED!), MEMBERS, MATERIALS, STATS, PROFILING
// ============================================================================
function coursesPage(teacherId = null) {
  const subset = teacherId ? state.courses.filter((c) => c.teacher_id === teacherId) : state.courses;
  content.innerHTML = toolbar(
    'Cari kode, nama mata kuliah, atau dosen…',
    `<select id="sort" aria-label="Urutkan mata kuliah">
      <option value="default">Urutan terbaru</option>
      <option value="popular">Peserta terbanyak</option>
      <option value="price">Harga terendah</option>
      <option value="name">Nama A–Z</option>
    </select>`
  ) + '<div class="course-grid" id="course-list"></div>';

  function draw() {
    const q = state.query.toLowerCase();
    const list = subset.filter((c) => (`${c.code || ''} ${c.name} ${c.teacher} ${c.description}`).toLowerCase().includes(q));
    list.sort((a, b) =>
      state.sort === 'popular' ? b.member_count - a.member_count :
      state.sort === 'price' ? a.price - b.price :
      state.sort === 'name' ? a.name.localeCompare(b.name) : b.id - a.id
    );
    document.querySelector('#course-list').innerHTML = list.map(courseCard).join('') || empty('Mata kuliah tidak ditemukan', 'Coba kata kunci pencarian lain.');
    document.querySelector('#result-count').textContent = `${list.length} mata kuliah`;
  }
  setupSearch(draw);
  document.querySelector('#sort').value = state.sort;
  document.querySelector('#sort').addEventListener('change', (ev) => { state.sort = ev.target.value; draw(); });
  draw();
}

function usersPage() {
  // MODE DOSEN: Hanya menampilkan mahasiswa yang terdaftar di kelas yang sedang mereka ampu
  if (state.peopleScope === 'teacher_students' || isTeacher) {
    const courseNames = Array.from(
      new Set(state.people.flatMap((u) => (u.courses || []).map((c) => c.name)))
    ).sort();
    const totalEnrollments = state.people.reduce((acc, u) => acc + (u.courses || []).length, 0);

    content.innerHTML = `
      <section class="metrics">
        ${metric('Mahasiswa Saya', num(state.people.length), 'Mahasiswa unik di kelas Anda', 'users')}
        ${metric('Kelas Diampu', num(courseNames.length), 'Kelas yang memiliki peserta', 'book', 'purple')}
        ${metric('Total Pendaftaran', num(totalEnrollments), 'Akumulasi partisipasi kelas', 'check', 'blue')}
        ${metric('Batasan Akses', 'Kelas Sendiri', 'Terisolasi khusus pengampu', 'user', 'gold')}
      </section>
    ` + toolbar(
      'Cari nama, username, atau email mahasiswa…',
      `<select id="course-filter" aria-label="Filter mata kuliah yang diampu">
        <option value="all">Semua Kelas Saya</option>
        ${courseNames.map((n) => `<option value="${e(n)}">${e(n)}</option>`).join('')}
      </select>`
    ) + `
      <section class="panel table-panel">
        <div class="table-scroll">
          <table>
            <thead><tr><th>MAHASISWA</th><th>EMAIL</th><th>KELAS YANG DIIKUTI (MILIK ANDA)</th><th>JUMLAH KELAS</th></tr></thead>
            <tbody id="user-list"></tbody>
          </table>
        </div>
        <div class="table-footer">Menampilkan khusus mahasiswa yang terdaftar pada mata kuliah yang Anda ampu.</div>
      </section>
    `;

    function drawTeacherStudents() {
      const q = state.query.toLowerCase();
      const list = state.people
        .filter((p) => (`${p.username} ${p.first_name} ${p.last_name} ${p.email || ''}`).toLowerCase().includes(q))
        .filter((p) => state.courseFilter === 'all' || (p.courses || []).some((c) => c.name === state.courseFilter));
      document.querySelector('#user-list').innerHTML = list.map((p, i) => `
        <tr>
          <td>${person(p, i, '<span></span>')}</td>
          <td>${e(p.email || '—')}</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              ${(p.courses || []).map((c) => `<span class="pill ${c.role === 'ast' ? 'gold' : 'purple'}">${e(c.name)} (${e(c.role_label)})</span>`).join('')}
            </div>
          </td>
          <td><strong>${num((p.courses || []).length)} kelas</strong></td>
        </tr>
      `).join('') || '<tr><td colspan="4">Belum ada mahasiswa yang cocok pada kelas yang Anda ampu.</td></tr>';
      document.querySelector('#result-count').textContent = `${list.length} mahasiswa`;
    }
    setupSearch(drawTeacherStudents);
    document.querySelector('#course-filter').addEventListener('change', (ev) => {
      state.courseFilter = ev.target.value;
      drawTeacherStudents();
    });
    drawTeacherStudents();
    return;
  }

  // MODE ADMIN: Melihat seluruh pengguna sistem
  const teachers = state.people.filter((p) => p.teaching).length;
  const students = state.people.filter((p) => p.enrolled).length;
  content.innerHTML = `
    <section class="metrics">
      ${metric('Total Pengguna', num(state.people.length), 'Akun dosen & mahasiswa', 'users')}
      ${metric('Dosen Pengajar', num(teachers), 'Mengampu minimal satu kelas', 'book', 'purple')}
      ${metric('Mahasiswa Aktif', num(students), 'Terdaftar minimal satu kelas', 'user', 'blue')}
      ${metric('Belum Mengikuti', num(state.people.length - students), 'Belum memiliki kelas', 'folder', 'gold')}
    </section>
  ` + toolbar(
    'Cari nama, username, atau email…',
    `<select id="role" aria-label="Filter peran">
      <option value="all">Semua Peran</option>
      <option value="teacher">Dosen Pengajar</option>
      <option value="student">Mahasiswa</option>
      <option value="none">Belum Terdaftar</option>
    </select>`
  ) + `
    <section class="panel table-panel">
      <div class="table-scroll">
        <table>
          <thead><tr><th>PENGGUNA</th><th>EMAIL</th><th>PERAN</th><th>MENGAJAR</th><th>MENGIKUTI</th><th>PROFIL</th></tr></thead>
          <tbody id="user-list"></tbody>
        </table>
      </div>
      <div class="table-footer">Administrator dapat memantau seluruh pengguna dan mahasiswa di semua kelas.</div>
    </section>
  `;
  function drawAdminUsers() {
    const q = state.query.toLowerCase();
    const list = state.people
      .filter((p) => (`${p.username} ${p.first_name} ${p.last_name} ${p.email || ''}`).toLowerCase().includes(q))
      .filter((p) => state.role === 'teacher' ? p.teaching > 0 : state.role === 'student' ? p.enrolled > 0 : state.role === 'none' ? p.enrolled === 0 : true);
    document.querySelector('#user-list').innerHTML = list.map((p, i) => `
      <tr>
        <td>${person(p, i, '<span></span>')}</td>
        <td>${e(p.email || '—')}</td>
        <td>${badge(p)}</td>
        <td>${num(p.teaching)} kelas</td>
        <td>${num(p.enrolled)} kelas</td>
        <td>${p.teaching ? `<a class="text-link" href="/user-courses/${p.id}/">Kelas diampu ↗</a>` : `<a class="text-link" href="/admin/auth/user/${p.id}/change/">Admin ↗</a>`}</td>
      </tr>
    `).join('') || '<tr><td colspan="6">Tidak ada pengguna yang cocok.</td></tr>';
    document.querySelector('#result-count').textContent = `${list.length} pengguna`;
  }
  setupSearch(drawAdminUsers);
  document.querySelector('#role').value = state.role;
  document.querySelector('#role').addEventListener('change', (ev) => { state.role = ev.target.value; drawAdminUsers(); });
  drawAdminUsers();
}

function membersPage() {
  content.innerHTML = toolbar('Cari mata kuliah atau username peserta…') + '<div class="membership-grid" id="member-list"></div>';
  function draw() {
    const q = state.query.toLowerCase();
    const list = state.members.filter((c) => c.name.toLowerCase().includes(q) || c.members.some((m) => m.username.toLowerCase().includes(q)));
    document.querySelector('#member-list').innerHTML = list.map((c) => `
      <section class="panel">
        <div class="panel-head"><h2>${e(c.name)}</h2><span class="pill">${c.members.length} peserta</span></div>
        <div class="people-list">
          ${c.members.map((m, i) => person(m, i, `<span class="pill ${m.roles === 'ast' ? 'gold' : 'purple'}">${m.roles === 'ast' ? 'Asisten' : 'Mahasiswa'}</span>`)).join('') || empty('Belum ada peserta', 'Belum ada mahasiswa terdaftar di kelas ini.')}
        </div>
      </section>
    `).join('') || empty('Kelas tidak ditemukan', 'Coba kata kunci lain.');
    document.querySelector('#result-count').textContent = `${list.length} kelas`;
  }
  setupSearch(draw);
  draw();
}

function materialsPage() {
  const guestNotice = isGuest
    ? `<div class="notice"><strong>Akses Materi Terbatas (Mode Guest):</strong> Anda dapat melihat daftar dan ringkasan materi perkuliahan. Untuk membuka tautan lampiran file atau video referensi, silakan <a class="text-link" href="/login/" style="display:inline">masuk dengan akun Mahasiswa/Dosen →</a></div>`
    : '';
  content.innerHTML = guestNotice + toolbar('Cari judul modul atau mata kuliah…') + '<div class="course-grid" id="material-list"></div>';
  function draw() {
    const q = state.query.toLowerCase();
    const list = state.materials.filter((m) => (`${m.name} ${m.course}`).toLowerCase().includes(q));
    document.querySelector('#material-list').innerHTML = list.map((m) => {
      const locked = isGuest || m.locked;
      const actionsHtml = locked
        ? `<div class="material-actions" style="align-items:center;justify-content:space-between">
            <span class="pill neutral">Tautan materi &amp; video terkunci (Guest)</span>
            <a class="text-link" href="/login/">Masuk untuk akses →</a>
          </div>`
        : `<div class="material-actions">
            ${m.file ? `<a class="text-link" href="${e(safeURL(m.file))}" target="_blank" rel="noopener noreferrer">Lampiran ↗</a>` : ''}
            ${m.video && safeURL(m.video) !== '#' ? `<a class="text-link" href="${e(safeURL(m.video))}" target="_blank" rel="noopener noreferrer">Referensi / Video ↗</a>` : ''}
          </div>`;
      return `
        <article class="material-card">
          <span class="metric-icon">${icon('file')}</span>
          <p class="eyebrow" style="margin-top:12px">${e(m.course)}</p>
          <h3>${e(m.name)}</h3>
          <p style="font-size:12px;color:var(--muted)">${e(m.description)}</p>
          ${actionsHtml}
        </article>
      `;
    }).join('') || empty('Materi belum tersedia', 'Materi akan tampil setelah ditambahkan oleh pengajar.');
    document.querySelector('#result-count').textContent = `${list.length} materi`;
  }
  setupSearch(draw);
  draw();
}

function statisticsPage() {
  const st = state.stats;
  const us = state.userStats;
  const avg = st.stats || {};
  content.innerHTML = `
    <section class="metrics">
      ${metric('Mata Kuliah', num(st.course_count), 'Aktif di sistem akademik', 'book')}
      ${metric('Biaya Rata-rata', money(avg.avg_price), 'Rata-rata katalog', 'wallet', 'purple', true)}
      ${metric('Biaya Terendah', money(avg.min_price), 'Kelas paling terjangkau', 'wallet', 'blue', true)}
      ${metric('Biaya Tertinggi', money(avg.max_price), 'Kelas spesialis lanjutan', 'wallet', 'gold', true)}
    </section>
    <div class="dashboard-grid">
      <section class="panel">
        <div class="panel-head"><div><h2>Distribusi Peserta</h2><p>Urutan mata kuliah terpopuler</p></div><span class="pill">Semua kelas</span></div>
        ${chart([...state.courses].sort((a, b) => b.member_count - a.member_count))}
      </section>
      <section class="panel">
        <div class="panel-head"><div><h2>Ringkasan Sivitas</h2><p>Pengguna non-admin</p></div></div>
        ${statRow('Total pengguna', num(us.total_non_admin_users))}
        ${statRow('Dosen aktif mengajar', num(us.total_users_with_courses))}
        ${statRow('Pengguna non-pengajar', num(us.total_users_without_courses))}
        ${statRow('Rata-rata kelas / pengguna', num(us.average_courses_per_user))}
        ${statRow('Rata-rata kelas / mahasiswa aktif', num(us.average_courses_per_enrolled_user))}
      </section>
    </div>
  `;
}

function profilingPage() {
  content.innerHTML = `
    <section class="lab-hero">
      <div>
        <p class="eyebrow">KHUSUS ADMINISTRATOR · OPTIMASI ORM</p>
        <h2>Pangkas Query N+1.<br>Data Tetap Konsisten 100%.</h2>
        <p>Bandingkan eksekusi query sebelum dan sesudah optimasi <code>select_related</code> &amp; <code>prefetch_related</code> pada database aktif.</p>
      </div>
      <button class="button white" id="run-profile">${icon('pulse')} Jalankan Pengukuran</button>
    </section>
    <div id="profile-result" aria-live="polite">
      <div class="notice">Klik tombol di atas untuk mengukur perbandingan jumlah query SELECT secara langsung.</div>
    </div>
  `;
  document.querySelector('#run-profile').addEventListener('click', async (ev) => {
    const b = ev.currentTarget;
    b.disabled = true;
    b.textContent = 'Mengukur…';
    try {
      const d = await apiFetch('/api/query-comparison/');
      document.querySelector('#profile-result').innerHTML = `
        <div class="notice">Sampel aktif: ${d.course_count} mata kuliah · ${d.membership_count} pendaftaran peserta.</div>
        <div class="comparison">
          ${d.results.map((r) => `
            <section class="panel">
              <div class="panel-head"><h2>${e(r.label)}</h2><span class="pill">${r.same_data ? 'Output Identik' : 'Berbeda'}</span></div>
              <div class="comparison-values">
                <div class="comparison-value"><small>Sebelum</small><strong>${r.before.queries}</strong><small>query SELECT</small></div>
                <span>→</span>
                <div class="comparison-value optimized"><small>Sesudah</small><strong>${r.after.queries}</strong><small>query SELECT</small></div>
              </div>
              ${statRow('Durasi sebelum optimasi', num(r.before.duration_ms) + ' ms')}
              ${statRow('Durasi sesudah optimasi', num(r.after.duration_ms) + ' ms')}
            </section>
          `).join('')}
        </div>
      `;
    } catch (err) {
      document.querySelector('#profile-result').innerHTML = `<div class="notice error">${e(err.message)}</div>`;
    } finally {
      b.disabled = false;
      b.innerHTML = icon('refresh') + ' Ukur Ulang';
    }
  });
}

// ============================================================================
// MAIN DATA LOADER (Hanya Memanggil Endpoint Sesuai Hak Akses Role!)
// ============================================================================
async function load() {
  refreshBtn.disabled = true;
  content.setAttribute('aria-busy', 'true');
  statusEl.className = 'load-status';
  statusEl.innerHTML = '<span class="live-dot"></span><span>Memuat data sesuai hak akses Anda…</span>';

  try {
    if (section === 'profiling') {
      profilingPage();
    } else if (section === 'playground') {
      renderPlayground();
    } else if (section === 'profile') {
      state.profile = await apiFetch('/api/v1/auth/me/');
      renderProfilePage();
    } else if (section === 'teacher_insights') {
      state.teacherInsights = await apiFetch('/api/teacher-insights/');
      renderTeacherInsightsPage();
    } else if (section === 'campus_map') {
      const [bRes, sRes] = await Promise.all([
        apiFetch('/api/v1/buildings/?page_size=50'),
        apiFetch('/api/v1/schedules/?page_size=100')
      ]);
      state.buildings = bRes.results || [];
      state.schedules = sRes.results || [];
      renderCampusMap();
    } else if (section === 'calendar') {
      const [eRes, sRes, bRes, catRes] = await Promise.all([
        apiFetch('/api/v1/events/?page_size=100'),
        apiFetch('/api/v1/schedules/?page_size=100'),
        apiFetch('/api/v1/buildings/?page_size=50'),
        apiFetch('/api/catalog/')
      ]);
      state.events = eRes.results || [];
      state.schedules = sRes.results || [];
      state.buildings = bRes.results || [];
      state.courses = catRes.courses || [];
      renderCalendarPage();
    } else if (section === 'planner') {
      const catRes = await apiFetch('/api/catalog/');
      state.courses = catRes.courses || [];
      await renderStudyPlanner();
    } else if (section === 'courses') {
      const catRes = await apiFetch('/api/catalog/');
      state.courses = catRes.courses || [];
      coursesPage();
    } else if (section === 'materials') {
      state.materials = (await apiFetch('/api/materials/')).materials || [];
      materialsPage();
    } else if (section === 'members') {
      state.members = await apiFetch('/api/course-members/?optimized=1');
      membersPage();
    } else if (section === 'users') {
      const peopleRes = await apiFetch('/api/people/');
      state.people = peopleRes.users || [];
      state.peopleScope = peopleRes.scope || 'all_users';
      usersPage();
    } else if (section === 'teacher') {
      const teacherId = Number(document.body.dataset.objectId);
      const [catRes] = await Promise.all([
        apiFetch('/api/catalog/'),
        apiFetch(`/api/user-courses/${teacherId}/`)
      ]);
      state.courses = catRes.courses || [];
      coursesPage(teacherId);
    } else if (section === 'statistics' || section === 'people_stats') {
      const [catRes, statRes, uStatRes] = await Promise.all([
        apiFetch('/api/catalog/'),
        apiFetch('/api/course-stat/'),
        apiFetch('/api/user-stats/')
      ]);
      state.courses = catRes.courses || [];
      state.stats = statRes;
      state.userStats = uStatRes;
      statisticsPage();
    } else {
      // Dashboard disesuaikan per role!
      const reqs = [apiFetch('/api/catalog/'), apiFetch('/api/v1/summary/')];
      if (isStudent) reqs.push(apiFetch('/api/v1/auth/me/'));
      else if (isTeacher) reqs.push(apiFetch('/api/teacher-insights/'));
      const results = await Promise.all(reqs);
      state.courses = results[0].courses || [];
      state.summary = results[1];
      if (isStudent) state.profile = results[2];
      else if (isTeacher) state.teacherInsights = results[2];
      renderDashboard();
    }

    statusEl.innerHTML = `<span class="live-dot"></span><span>Masuk sebagai <strong>${e(currentRoleLabel)}</strong> · Diperbarui ${e(new Date().toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }))}</span>`;
  } catch (err) {
    statusEl.className = 'load-status error';
    statusEl.textContent = err.status === 403 ? 'Akses ditolak (HTTP 403)' : 'Gagal memuat data';
    content.innerHTML = empty(err.status === 403 ? 'Akses Dibatasi' : 'Data belum dapat dimuat', err.message, '/', 'Kembali ke Dashboard');
  } finally {
    refreshBtn.disabled = false;
    content.setAttribute('aria-busy', 'false');
  }
}

refreshBtn.addEventListener('click', load);

const courseDialog = document.querySelector('#course-dialog');
document.querySelector('#dialog-close')?.addEventListener('click', () => courseDialog.close());

content.addEventListener('click', async (ev) => {
  const enrollBtn = ev.target.closest('[data-enroll]');
  if (enrollBtn) {
    if (isGuest) {
      location.href = '/login/';
      return;
    }
    if (isTeacher) {
      const cname = enrollBtn.dataset.courseName || 'mata kuliah ini';
      if (!confirm(`Jadikan Anda sebagai dosen pengampu untuk "${cname}"? Nama pengampu sebelumnya akan digantikan dengan nama Anda.`)) {
        return;
      }
    }
    const cid = Number(enrollBtn.dataset.enroll);
    try {
      const res = await apiFetch(`/api/v1/courses/${cid}/enroll/`, { method: 'POST' });
      alert(res.message);
      await load();
    } catch (err) {
      alert(err.message);
    }
    return;
  }

  const unenrollBtn = ev.target.closest('[data-unenroll]');
  if (unenrollBtn) {
    const cid = Number(unenrollBtn.dataset.unenroll);
    try {
      const res = await apiFetch(`/api/v1/courses/${cid}/enroll/`, { method: 'DELETE' });
      alert(res.message);
      await load();
    } catch (err) {
      alert(err.message);
    }
    return;
  }

  const detailBtn = ev.target.closest('[data-detail]');
  if (!detailBtn) return;
  const cid = Number(detailBtn.dataset.detail);
  try {
    const detail = await apiFetch(`/api/v1/courses/${cid}/`);
    const schedList = (detail.schedules || []).map((s) =>
      `${s.day_name} ${s.start_time}–${s.end_time} (${s.room ? s.room.code : 'TBA'})`
    ).join(', ') || 'Belum dijadwalkan';
    const membersHtml = detail.can_view_members && detail.members
      ? `<div style="margin-top:12px"><small style="font-weight:700;color:var(--muted);display:block;margin-bottom:6px">PESERTA TERDAFTAR (${detail.members.length})</small><div style="display:flex;gap:6px;flex-wrap:wrap">${detail.members.map((m) => `<span class="pill ${m.role === 'ast' ? 'gold' : 'purple'}">${e(m.full_name)} (@${e(m.username)})</span>`).join('') || '<small style="color:var(--muted)">Belum ada peserta.</small>'}</div></div>`
      : '';
    document.querySelector('#dialog-content').innerHTML =
      courseArt(detail, 0, 'dialog-art') +
      `<div class="dialog-body">
        <p class="eyebrow">${e(detail.code || 'MATA KULIAH')} · SEMESTER ${num(detail.semester)}</p>
        <h2 id="dialog-title">${e(detail.name)}</h2>
        <p style="font-size:12.5px;color:var(--muted)">${e(detail.description)}</p>
        ${statRow('Dosen Pengampu', detail.teacher.full_name)}
        ${statRow('Beban SKS', num(detail.credits) + ' SKS')}
        ${statRow('Jadwal Ruang', schedList)}
        ${statRow('Peserta Terdaftar', num(detail.member_count) + ' orang')}
        ${statRow('Biaya Katalog', money(detail.price))}
        ${membersHtml}
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:16px">
          <a class="button primary small" href="/calendar/">Lihat Kalender</a>
          ${isAdmin ? `<a class="button secondary small" href="/api/v1/courses/${detail.id}/" target="_blank">JSON Detail ↗</a>` : ''}
        </div>
      </div>`;
    courseDialog.showModal();
  } catch (err) {
    alert(err.message);
  }
});

const toggle = document.querySelector('#menu-toggle');
function closeMenu() {
  document.body.classList.remove('sidebar-open');
  toggle?.setAttribute('aria-expanded', 'false');
}
toggle?.addEventListener('click', () => {
  const opened = document.body.classList.toggle('sidebar-open');
  toggle.setAttribute('aria-expanded', String(opened));
});
document.querySelector('#scrim')?.addEventListener('click', closeMenu);
document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') closeMenu(); });

load();
