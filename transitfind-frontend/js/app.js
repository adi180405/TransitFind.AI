// TransitFind AI - shared script. Each page sets <body data-page="..."> and only its own part runs.
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PAGE = document.body.dataset.page;
const PAGES = { home: 'index.html', search: 'search.html', report: 'report.html', operations: 'admin.html', login: 'login.html' };
const go = (v, t) => { location.href = PAGES[v] + (t ? '?type=' + t : ''); };
const qs = new URLSearchParams(location.search);
const safeNext = n => /^[\w-]+\.html(\?[\w=&%.\-]*)?$/.test(n || '') ? n : null;
const LOCAL = ['localhost', '127.0.0.1', ''];
// Backend address: same server when served by FastAPI, otherwise http://localhost:8000. Override with window.TF_API_ORIGIN.
const ORIGIN = window.TF_API_ORIGIN || (location.protocol === 'file:' ? 'http://localhost:8000'
    : (LOCAL.includes(location.hostname) && location.port !== '8000' ? `${location.protocol}//${location.hostname}:8000` : location.origin));
const API = ORIGIN + '/api', WS = ORIGIN.replace(/^http/, 'ws') + '/ws/admin/live';
const PLACEHOLDER = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect width="100%" height="100%" fill="#e2e8f0"/><text x="50%" y="50%" fill="#94a3b8" font-family="sans-serif" font-size="16" text-anchor="middle">No photo</text></svg>');
const STATIONS = ['CSMT Bus Stand', 'Pune Station', 'Dadar Station', 'Andheri Station', 'Thane Station'];
const COLORS = ['Black', 'White', 'Silver', 'Blue', 'Red', 'Green', 'Brown'];
const imgSrc = u => !u ? PLACEHOLDER : u.startsWith('/') ? ORIGIN + u : u;
const fmtDate = d => { const x = new Date(d + 'T00:00:00'); return isNaN(x) ? (d || '') : x.toLocaleDateString('en-IN', {day: 'numeric', month: 'short', year: 'numeric'}); };
const fmtTime = t => { const [h, m] = (t || '').split(':'); return m === undefined ? (t || '') : `${(+h % 12) || 12}:${m} ${+h < 12 ? 'AM' : 'PM'}`; };
const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} }, del: k => { try { localStorage.removeItem(k); } catch {} } };
let token = store.get('tf_token'), user = null;
try { user = JSON.parse(store.get('tf_user') || 'null'); } catch {}
const isAdmin = () => !!(token && user && user.role === 'admin');
const openItem = id => { location.href = 'item.html?id=' + encodeURIComponent(id); };

async function api(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (token) headers.Authorization = 'Bearer ' + token;
    let res;
    try { res = await fetch(API + path, { ...opts, headers }); }
    catch { throw new Error(`Can't reach the server at ${ORIGIN}. Start the backend (uvicorn app.main:app --port 8000) and try again.`); }
    let data = null; try { data = await res.json(); } catch {}
    if (!res.ok) {
        if (res.status === 401 && token) logout(true);
        const d = data && data.detail;
        throw new Error(Array.isArray(d) ? d.map(e => (e.msg || '').replace(/^Value error, /, '')).join(' ') : d || `Request failed (${res.status})`);
    }
    return data;
}
function showToast(message, type = 'success') {
    const t = document.createElement('div');
    const border = type === 'success' ? 'border-emerald-500 text-emerald-900' : type === 'error' ? 'border-red-500 text-red-900' : 'border-slate-300 text-slate-900';
    const icon = type === 'success' ? 'fa-circle-check text-emerald-600' : type === 'error' ? 'fa-circle-exclamation text-red-600' : 'fa-circle-info text-transit-600';
    t.className = `max-w-sm w-full bg-white border ${border} px-4 py-3 rounded-2xl shadow-xl flex items-center gap-3 pointer-events-auto transform translate-y-2 opacity-0 transition-all duration-300`;
    t.innerHTML = `<i class="fa-solid ${icon} text-lg"></i><div class="text-xs font-medium"></div>`;
    t.lastChild.textContent = message;
    $('toast-container').appendChild(t);
    setTimeout(() => t.classList.remove('translate-y-2', 'opacity-0'), 50);
    setTimeout(() => { t.classList.add('translate-y-2', 'opacity-0'); setTimeout(() => t.remove(), 300); }, 4500);
}
const errBox = (msg, retry) => `<div class="col-span-full bg-red-50 border border-red-200 text-red-800 rounded-2xl p-5 text-sm"><i class="fa-solid fa-triangle-exclamation mr-2"></i>${esc(msg)}${retry ? ` <button data-act="retry" class="ml-2 font-semibold underline">Try again</button>` : ''}</div>`;
const emptyBox = (msg, reset) => `<div class="col-span-full bg-white border border-dashed border-slate-300 rounded-2xl p-8 text-center text-sm text-slate-600">${esc(msg)}${reset ? ` <button data-act="reset" class="font-semibold text-transit-600 underline">Clear filters</button>` : ''}</div>`;
document.addEventListener('error', e => { if (e.target.tagName === 'IMG' && !e.target.dataset.fb) { e.target.dataset.fb = 1; e.target.src = PLACEHOLDER; } }, true);

// ---------- Header: sign in / sign out ----------
function renderAuthSlot() {
    const slot = $('auth-slot'); if (!slot) return;
    if (!user) {
        const here = (location.pathname.split('/').pop() || 'index.html') + location.search;
        slot.innerHTML = `<a href="login.html?next=${encodeURIComponent(here)}" class="px-3 py-2 border border-slate-300 rounded-xl text-sm font-semibold text-slate-700 hover:bg-slate-50">Sign in</a>`; return;
    }
    const ini = esc(user.full_name.split(' ').map(w => w[0]).slice(0, 2).join('').toUpperCase());
    slot.innerHTML = `<a href="my-reports.html" class="hidden sm:inline text-sm font-medium text-slate-600 hover:text-slate-900">My reports</a><div class="hidden sm:flex items-center gap-2 border-r border-slate-200 pr-4"><div class="w-8 h-8 rounded-full bg-slate-200 flex items-center justify-center text-slate-700 font-semibold text-xs">${ini}</div><span class="font-medium">Hi, ${esc(user.full_name.split(' ')[0])}</span></div><button onclick="logout()" class="text-xs font-semibold text-slate-500 hover:text-slate-900">Sign out</button>`;
}
function logout(expired) {
    token = null; user = null; store.del('tf_token'); store.del('tf_user'); stopWs();
    if (PAGE === 'operations') { location.href = expired ? 'login.html?role=admin&next=admin.html' : 'index.html'; return; }
    renderAuthSlot(); showToast(expired ? 'Your session expired. Please sign in again.' : 'Signed out', expired ? 'error' : 'info');
}

// ---------- Login page ----------
let authPortal = 'user', authRegister = false;
function setPortal(p) { authPortal = p; if (p === 'admin') authRegister = false; applyAuthMode(); }
function applyAuthMode() {
    $('auth-tab-user').className = 'px-3 py-2 rounded-xl text-sm font-semibold ' + (authPortal === 'user' ? 'bg-transit-600 text-white' : 'bg-slate-100 text-slate-700');
    $('auth-tab-admin').className = 'px-3 py-2 rounded-xl text-sm font-semibold ' + (authPortal === 'admin' ? 'bg-transit-600 text-white' : 'bg-slate-100 text-slate-700');
    $('auth-title').lastChild.textContent = authRegister ? ' Create account' : authPortal === 'admin' ? ' Staff sign in' : ' Sign in';
    $('auth-submit').textContent = authRegister ? 'Create account' : 'Sign in';
    $('auth-name-wrap').classList.toggle('hidden', !authRegister); $('auth-phone-wrap').classList.toggle('hidden', !authRegister);
    $('auth-switch').classList.toggle('hidden', authPortal === 'admin');
    $('auth-switch').innerHTML = authRegister ? 'Already registered? <button type="button" onclick="toggleRegister()" class="text-transit-600 font-semibold hover:underline">Sign in</button>' : 'New here? <button type="button" onclick="toggleRegister()" class="text-transit-600 font-semibold hover:underline">Create a passenger account</button>';
}
const toggleRegister = () => { authRegister = !authRegister; applyAuthMode(); };
function demoLogin(p) { setPortal(p); $('auth-email').value = p === 'admin' ? 'admin@transitfind.ai' : 'passenger@transitfind.ai'; $('auth-password').value = p === 'admin' ? 'Admin@123' : 'User@123'; }
async function submitAuth(e) {
    e.preventDefault();
    const btn = $('auth-submit'), err = $('auth-error'); btn.disabled = true; err.classList.add('hidden');
    try {
        const body = { email: $('auth-email').value.trim(), password: $('auth-password').value };
        if (authRegister) Object.assign(body, { full_name: $('auth-name').value, phone: $('auth-phone').value });
        else body.portal = authPortal;
        const data = await api(authRegister ? '/auth/register' : '/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        token = data.access_token; user = data.user; store.set('tf_token', token); store.set('tf_user', JSON.stringify(user));
        location.href = safeNext(qs.get('next')) || (user.role === 'admin' ? 'admin.html' : 'index.html');
        return;
    } catch (ex) { err.textContent = ex.message; err.classList.remove('hidden'); }
    btn.disabled = false;
}
function initLogin() { authPortal = qs.get('role') === 'admin' ? 'admin' : 'user'; applyAuthMode(); $('auth-email').focus(); }

// ---------- Item cards, home & search ----------
let cache = [], results = [], sImg = null, sSeq = 0, sTimer = null, sCtx = {}, sortMode = 'match';
function fillStations(items) {
    const sel = $('filter-station'); if (!sel) return;
    const list = [...new Set([...STATIONS, ...items.map(i => i.station)])], keep = sel.value;
    sel.innerHTML = '<option value="">All Stations</option>' + list.map(s => `<option value="${esc(s)}">${esc(s)}</option>`).join('');
    sel.value = keep;
}
function itemCard(item, showMatch) {
    const badge = showMatch ? `<i class="fa-solid fa-bolt"></i> AI match ${item.match}%` : `<i class="fa-solid fa-shield-check"></i> Verified`;
    const type = item.report_type === 'Lost' ? 'bg-amber-50 text-amber-800' : 'bg-sky-50 text-sky-800';
    return `<div class="bg-white rounded-2xl p-4 shadow-sm border border-slate-200 hover:shadow-md transition-all flex flex-col justify-between">
        <div><div class="relative rounded-xl overflow-hidden h-44 mb-3 bg-slate-100">
            <img src="${esc(imgSrc(item.image))}" alt="${esc(item.name)}" class="w-full h-full object-cover" loading="lazy">
            <span class="absolute top-3 left-3 bg-emerald-50 text-emerald-800 text-[11px] font-bold px-2.5 py-1 rounded-full shadow-sm">${badge}</span>
            <span class="absolute top-3 right-3 ${type} text-[11px] font-bold px-2.5 py-1 rounded-full shadow-sm">${esc(item.report_type)}</span></div>
            <h4 class="font-bold text-slate-900 text-sm mb-1">${esc(item.name)}</h4>
            <div class="text-xs text-slate-500 space-y-1 mb-3">
                <div class="flex items-center gap-1.5"><i class="fa-solid fa-location-dot text-transit-600"></i> ${esc(item.station)}</div>
                <div class="flex items-center gap-1.5"><i class="fa-regular fa-clock text-slate-400"></i> ${esc(fmtDate(item.date))}</div></div></div>
        <button data-act="open" data-id="${esc(item.id)}" class="w-full py-2 bg-slate-50 hover:bg-transit-50 hover:text-transit-700 text-slate-700 rounded-xl text-xs font-semibold border border-slate-200 transition-all flex items-center justify-center gap-1.5"><span>View details</span> <i class="fa-solid fa-arrow-right text-[10px]"></i></button></div>`;
}
async function initHome() {
    $('home-search-input').addEventListener('keydown', e => { if (e.key === 'Enter') executeQuickSearch(); });
    try {
        cache = await api('/reports/');
        $('hero-count').textContent = `${cache.length} verified item${cache.length === 1 ? '' : 's'} on the board right now.`;
        $('home-matches-grid').innerHTML = cache.slice(0, 3).map(i => itemCard(i, false)).join('') || emptyBox('No verified items yet. Reports appear here once staff approve them.');
    } catch (e) { $('hero-count').textContent = 'Server offline.'; $('home-matches-grid').innerHTML = errBox(e.message, true); }
}
function executeQuickSearch() { const q = $('home-search-input').value.trim(); location.href = 'search.html' + (q ? '?q=' + encodeURIComponent(q) : ''); }

const criteria = () => ({ q: $('search-keyword').value.trim(), cat: $('filter-category').value, mode: $('filter-mode').value, station: $('filter-station').value, color: $('filter-color').value, date: $('filter-date').value, image: !!sImg });
const hasCriteria = c => !!(c && (c.q || c.cat || c.mode || c.station || c.color || c.date || c.image));
function initSearch() {
    $('filter-color').innerHTML = '<option value="">Any Color</option>' + COLORS.map(c => `<option>${c}</option>`).join('');
    fillStations([]); $('search-keyword').value = qs.get('q') || ''; runSearch();
}
function filterItems() { clearTimeout(sTimer); sTimer = setTimeout(runSearch, 300); }
async function runSearch() {
    const c = criteria(), seq = ++sSeq; sCtx = c;
    const fd = new FormData();
    fd.append('query_text', c.q); fd.append('category', c.cat); fd.append('color', c.color); fd.append('station', c.station); fd.append('mode', c.mode);
    if (sImg) fd.append('reference_image', sImg);
    $('results-count-text').textContent = 'Searching…';
    try {
        let items = await api('/search/hybrid', { method: 'POST', body: fd });
        if (seq !== sSeq) return;
        if (c.station) items = items.filter(i => i.station === c.station);
        if (c.mode) items = items.filter(i => i.mode === c.mode);
        if (c.date) items = items.filter(i => i.date >= c.date);
        results = items; fillStations(items); renderResults();
    } catch (e) { if (seq === sSeq) { $('results-count-text').textContent = 'Search unavailable'; $('search-results-grid').innerHTML = errBox(e.message, true); } }
}
function renderResults() {
    const list = [...results].sort((a, b) => sortMode === 'date' ? (b.date + (b.time || '')).localeCompare(a.date + (a.time || '')) : b.match - a.match);
    try { sessionStorage.setItem('tf_ctx', JSON.stringify({ c: sCtx, m: Object.fromEntries(results.map(r => [r.id, r.match])) })); } catch {}
    $('results-count-text').textContent = `Found ${list.length} result${list.length === 1 ? '' : 's'}`;
    $('search-results-grid').innerHTML = list.map(i => itemCard(i, hasCriteria(sCtx))).join('') || emptyBox('No items match yet. New reports appear once staff verify them.', hasCriteria(sCtx));
}
function sortItems(v) { sortMode = v; renderResults(); }
function resetFilters() {
    ['filter-category', 'filter-mode', 'filter-station', 'filter-color', 'filter-date', 'search-keyword'].forEach(id => $(id).value = '');
    clearSearchPhoto(true); runSearch(); showToast('Filters cleared', 'info');
}
function setSearchPhoto(inp) {
    const f = inp.files[0]; if (!f) return;
    if (!f.type.startsWith('image/') || f.size > 5 * 1024 * 1024) { inp.value = ''; return showToast('Choose a JPG or PNG photo under 5 MB.', 'error'); }
    sImg = f; $('photo-search-name').textContent = f.name.length > 18 ? f.name.slice(0, 15) + '…' : f.name; runSearch();
}
function clearSearchPhoto(silent) { sImg = null; $('search-photo').value = ''; $('photo-search-name').textContent = 'Search by photo'; if (!silent) runSearch(); }

// ---------- Item page & claim ----------
let cur = null;
async function initItem() {
    const id = qs.get('id'); if (!id) return go('search');
    try { cur = await api('/reports/' + encodeURIComponent(id)); }
    catch (e) { document.querySelector('main').innerHTML = `<div class="max-w-xl mx-auto p-8">${errBox(e.message)}<a href="search.html" class="inline-block mt-4 text-sm font-semibold text-transit-600 underline">Back to search</a></div>`; return; }
    fillDetails(cur);
}
function fillDetails(it) {
    let ctx = null; try { ctx = JSON.parse(sessionStorage.getItem('tf_ctx') || 'null'); } catch {}
    const c = (ctx && ctx.c) || {}, crit = !!(ctx && hasCriteria(c) && ctx.m && ctx.m[it.id] !== undefined), match = crit ? ctx.m[it.id] : null;
    document.title = it.name + ' - TransitFind AI';
    $('detail-title').textContent = it.name; $('detail-main-img').src = imgSrc(it.image);
    $('detail-category').textContent = it.category; $('detail-color').textContent = it.color || '—';
    $('detail-brand').textContent = it.brand || '—'; $('detail-datetime').textContent = `${fmtDate(it.date)}, ${fmtTime(it.time)}`;
    $('detail-notes').textContent = it.details || 'No extra details were added.';
    $('detail-station').textContent = it.station; $('detail-sub').textContent = [it.mode, it.route_number].filter(Boolean).join(' • ');
    $('detail-map').href = 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(it.station + ' India');
    $('detail-match').innerHTML = crit ? `<i class="fa-solid fa-bolt mr-1"></i> AI match ${match}%` : `<i class="fa-solid fa-shield-check mr-1"></i> Verified by staff • ${esc(it.report_type)}`;
    $('detail-ring').textContent = crit ? match + '%' : '✓';
    $('detail-headline').textContent = crit ? 'This might be yours!' : 'Is this yours?';
    $('detail-sub2').textContent = crit ? 'The item is similar to what you searched for.' : 'Check the details and start a secure claim if it looks right.';
    const row = (label, val, spec, ok) => `<div class="flex items-center gap-2"><i class="fa-solid ${!spec ? 'fa-minus text-slate-300' : ok ? 'fa-check text-emerald-600' : 'fa-xmark text-red-500'}"></i> ${label} (${esc(val || '—')})</div>`;
    $('detail-checks').innerHTML = crit ? row('Category', it.category, c.cat, c.cat === it.category) + row('Color', it.color, c.color, c.color === it.color) + row('Location', it.station, c.station, c.station === it.station) + row('Date', fmtDate(it.date), c.date, it.date >= c.date) : '';
    $('detail-checks').classList.toggle('hidden', !crit);
    if (!$('detail-share')) {
        const sb = document.createElement('button'); sb.id = 'detail-share'; sb.type = 'button';
        sb.className = 'px-4 py-2.5 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-xl text-sm font-semibold'; sb.innerHTML = '<i class="fa-solid fa-link"></i> Copy link'; sb.onclick = copyLink;
        $('detail-claim-btn').after(sb);
    }
    const done = it.status === 'Returned', b = $('detail-claim-btn');
    b.disabled = done; b.classList.toggle('opacity-50', done); b.lastChild.textContent = done ? ' Already returned' : ' Start secure claim';
}
async function copyLink() {
    try { await navigator.clipboard.writeText(location.href); }
    catch { const t = document.createElement('textarea'); t.value = location.href; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); } catch {} t.remove(); }
    showToast('Link copied. Share it with the owner.', 'info');
}
function openClaimModal() {
    if (!cur) return;
    $('claim-item-name').textContent = cur.name; $('claim-item-ref').textContent = '#' + cur.id;
    if (user) { $('claim-name').value = user.full_name || ''; $('claim-phone').value = user.phone || ''; }
    $('claim-modal').classList.remove('hidden'); $('claim-name').focus();
}
const closeClaimModal = () => { const m = $('claim-modal'); if (m) m.classList.add('hidden'); };
async function submitClaim(e) {
    e.preventDefault(); const b = $('claim-submit'); b.disabled = true;
    try {
        const r = await api('/claims/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ item_id: cur.id, claimant_name: $('claim-name').value.trim(), claimant_phone: $('claim-phone').value.trim(), identifying_detail: $('claim-detail').value.trim() }) });
        closeClaimModal(); $('claim-detail').value = ''; showToast(r.message);
    } catch (ex) { showToast(ex.message, 'error'); }
    b.disabled = false;
}

// ---------- Report page ----------
const FIELDS = ['category', 'name', 'color', 'brand', 'details', 'mode', 'station', 'incident_date', 'incident_time', 'route_number', 'reporter_name', 'reporter_phone', 'reporter_email'];
let rType = 'Lost', rPhoto = null, rStep = 1;
const rf = n => $('rf-' + n);
function initReport() {
    const els = [...$('report-form').querySelectorAll('input:not([type=radio]):not([type=file]),select,textarea')];
    FIELDS.forEach((n, i) => { els[i].id = 'rf-' + n; els[i].name = n; });
    ['station', 'incident_date', 'incident_time', 'reporter_name', 'reporter_phone', 'reporter_email'].forEach(n => rf(n).required = true);
    rf('station').outerHTML = `<input id="rf-station" name="station" required list="station-list" placeholder="e.g. Dadar Station" class="${rf('station').className}"><datalist id="station-list">${STATIONS.map(s => `<option value="${s}">`).join('')}</datalist>`;
    rf('color').innerHTML = '<option value="">Select color</option>' + COLORS.map(c => `<option>${c}</option>`).join('');
    rf('incident_date').value = today(); rf('incident_date').max = today();
    rf('incident_time').value = new Date().toTimeString().slice(0, 5);
    ['reporter_name', 'reporter_phone', 'reporter_email'].forEach(n => rf(n).value = '');
    if (user) { rf('reporter_name').value = user.full_name || ''; rf('reporter_phone').value = user.phone || ''; rf('reporter_email').value = user.email || ''; }
    document.querySelectorAll('input[name=reportType]').forEach(r => r.addEventListener('change', () => setReportType(r.value)));
    const dz = $('report-form').querySelector('.border-dashed'), fi = Object.assign(document.createElement('input'), { type: 'file', accept: 'image/*', id: 'rf-photo', className: 'hidden' });
    dz.id = 'dropzone'; dz.after(fi); dz.dataset.html = dz.innerHTML;
    dz.addEventListener('click', e => { if (!e.target.closest('[data-act=rm-photo]')) fi.click(); });
    dz.addEventListener('dragover', e => e.preventDefault());
    dz.addEventListener('drop', e => { e.preventDefault(); setReportPhoto(e.dataTransfer.files[0]); });
    fi.addEventListener('change', () => setReportPhoto(fi.files[0]));
    setReportType(qs.get('type') === 'Found' ? 'Found' : 'Lost');
}
function setReportType(t) {
    rType = t; const r = document.querySelector(`input[name=reportType][value=${t}]`); if (r) r.checked = true;
    $('photo-req').textContent = t === 'Found' ? '* (required for found items)' : '(optional)';
}
function setReportPhoto(f) {
    if (!f) return;
    if (!/^image\/(jpeg|png|webp)$/.test(f.type) || f.size > 5 * 1024 * 1024) return showToast('Use a JPG or PNG photo under 5 MB.', 'error');
    rPhoto = f; $('dropzone').innerHTML = `<img src="${URL.createObjectURL(f)}" alt="Selected photo" class="h-32 mx-auto rounded-xl object-cover"><p class="text-xs font-semibold text-slate-800 mt-2">${esc(f.name)}</p><button type="button" data-act="rm-photo" class="text-[11px] text-red-600 font-semibold underline mt-1">Remove photo</button>`;
}
function clearReportPhoto() { rPhoto = null; $('rf-photo').value = ''; $('dropzone').innerHTML = $('dropzone').dataset.html; }
function validStep(n) {
    for (const el of $('report-step-' + n).querySelectorAll('input,select,textarea')) if (!el.checkValidity()) { el.reportValidity(); return false; }
    if (n === 1 && rType === 'Found' && !rPhoto) { showToast('Found items need a photo so the AI can index them.', 'error'); return false; }
    return true;
}
function nextReportStep(step) {
    if (step > rStep && !validStep(rStep)) return;
    rStep = step;
    [1, 2, 3].forEach(i => $('report-step-' + i).classList.toggle('hidden', i !== step));
    for (let i = 1; i <= 3; i++) {
        const ind = $('step-indicator-' + i), dot = ind.querySelector('div');
        if (i === step) { ind.className = 'flex items-center gap-3 p-3 rounded-2xl bg-transit-600 text-white shadow-sm transition-all'; dot.className = 'w-8 h-8 rounded-full bg-white text-transit-700 font-bold flex items-center justify-center text-sm'; }
        else if (i < step) { ind.className = 'flex items-center gap-3 p-3 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 transition-all'; dot.className = 'w-8 h-8 rounded-full bg-emerald-600 text-white font-bold flex items-center justify-center text-sm'; }
        else { ind.className = 'flex items-center gap-3 p-3 rounded-2xl bg-white border border-slate-200 text-slate-700 transition-all'; dot.className = 'w-8 h-8 rounded-full bg-slate-100 text-slate-600 font-bold flex items-center justify-center text-sm'; }
    }
    if (step === 3 && rType === 'Lost') suggestMatches();
    if (step === 3) $('report-summary').textContent = `${rType}: ${rf('name').value} • ${rf('station').value} • ${fmtDate(rf('incident_date').value)}`;
}
let sugSeq = 0;
async function suggestMatches() {
    let box = $('lost-suggest');
    if (!box) { box = document.createElement('div'); box.id = 'lost-suggest'; box.className = 'hidden mb-4 bg-transit-50 border border-transit-100 rounded-2xl p-4 text-xs text-slate-700'; $('report-summary').parentElement.before(box); }
    const seq = ++sugSeq; box.classList.add('hidden');
    const fd = new FormData(); fd.append('query_text', `${rf('name').value} ${rf('details').value}`); fd.append('report_type', 'Found'); fd.append('station', rf('station').value);
    try {
        const hits = (await api('/search/hybrid', { method: 'POST', body: fd })).slice(0, 3);
        if (seq !== sugSeq || !hits.length) return;
        box.innerHTML = `<div class="font-bold text-slate-900 mb-2"><i class="fa-solid fa-wand-magic-sparkles text-transit-600"></i> It might already be here</div>` + hits.map(h => `<a href="item.html?id=${encodeURIComponent(h.id)}" target="_blank" rel="noopener" class="flex items-center gap-3 bg-white border border-slate-200 rounded-xl p-2 mb-2 hover:border-transit-500"><img src="${esc(imgSrc(h.image))}" alt="" class="w-10 h-10 rounded-lg object-cover"><div><div class="font-semibold text-slate-900">${esc(h.name)}</div><div class="text-slate-500">${esc(h.station)} • ${esc(fmtDate(h.date))}</div></div></a>`).join('') + '<div class="text-slate-500">If one of these is yours, open it and start a claim. Otherwise, submit your report below.</div>';
        box.classList.remove('hidden');
    } catch {}
}
async function handleReportSubmit(e) {
    e.preventDefault();
    for (const n of [1, 2]) if (!validStep(n)) return nextReportStep(n);
    const fd = new FormData(); fd.append('report_type', rType);
    FIELDS.forEach(n => fd.append(n, rf(n).value.trim()));
    if (rPhoto) fd.append('photo', rPhoto);
    const btn = e.target.querySelector('button[type=submit]'); btn.disabled = true;
    try {
        const r = await api('/reports/', { method: 'POST', body: fd });
        const form = $('report-form'); form.classList.add('hidden');
        form.insertAdjacentHTML('afterend', `<div id="report-done" class="text-center py-8 space-y-3"><div class="w-14 h-14 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center mx-auto text-2xl"><i class="fa-solid fa-check"></i></div><h3 class="text-xl font-bold text-slate-900">Report #${esc(r.id)} submitted</h3><p class="text-sm text-slate-600">Status: <b>${esc(r.status)}</b>. Staff review every report, then it appears on the public board.</p><div class="flex justify-center gap-3 pt-2"><button data-act="report-again" class="px-5 py-2.5 border border-slate-300 rounded-xl text-sm font-semibold text-slate-700 hover:bg-slate-50">Report another</button><a href="search.html" class="px-5 py-2.5 bg-transit-600 hover:bg-transit-700 text-white rounded-xl text-sm font-semibold">Browse items</a></div></div>`);
    } catch (ex) { showToast(ex.message, 'error'); }
    btn.disabled = false;
}
function reportAgain() {
    const d = $('report-done'); if (d) d.remove(); $('report-form').classList.remove('hidden');
    ['name', 'brand', 'details', 'route_number'].forEach(n => rf(n).value = ''); rf('category').value = ''; rf('color').value = '';
    clearReportPhoto(); nextReportStep(1);
}

// ---------- My reports page ----------
const STATUS_HELP = {
    'Pending Approval': ['bg-amber-50 text-amber-700 border-amber-200', 'Staff are reviewing your report. It becomes public once approved.'],
    'Approved': ['bg-emerald-50 text-emerald-700 border-emerald-200', 'Live on the public board. Anyone who owns it can start a claim.'],
    'Matched': ['bg-sky-50 text-sky-700 border-sky-200', 'Someone has claimed this item. Staff are verifying the claim.'],
    'Returned': ['bg-sky-50 text-sky-700 border-sky-200', 'This item was handed back to its owner. Thank you!'],
    'Rejected': ['bg-red-50 text-red-700 border-red-200', 'Staff could not accept this report. Submit a new one with clearer details.']
};
async function initMine() {
    if (!token) { location.replace('login.html?next=my-reports.html'); return; }
    $('mine-email').textContent = user.email;
    try {
        const list = await api('/reports/mine');
        $('mine-grid').innerHTML = list.map(i => {
            const [cls, help] = STATUS_HELP[i.status] || STATUS_HELP['Pending Approval'];
            const open = i.is_approved ? `<button data-act="open" data-id="${esc(i.id)}" class="mt-3 w-full py-2 bg-slate-50 hover:bg-transit-50 hover:text-transit-700 text-slate-700 rounded-xl text-xs font-semibold border border-slate-200">View public page</button>` : '';
            return `<div class="bg-white rounded-2xl p-4 shadow-sm border border-slate-200"><div class="flex gap-3"><img src="${esc(imgSrc(i.image))}" alt="" class="w-20 h-20 rounded-xl object-cover bg-slate-100"><div class="min-w-0"><div class="text-[11px] font-bold text-slate-400">#${esc(i.id)} • ${esc(i.report_type)}</div><h4 class="font-bold text-slate-900 text-sm truncate">${esc(i.name)}</h4><div class="text-xs text-slate-500">${esc(i.station)} • ${esc(fmtDate(i.date))}</div></div></div><div class="mt-3 text-xs border ${cls} rounded-xl px-3 py-2"><b>${esc(i.status)}.</b> ${esc(help)}</div>${open}</div>`;
        }).join('') || emptyBox('You have not reported anything with this email yet. Use "Report an item" to start.');
    } catch (e) { $('mine-grid').innerHTML = errBox(e.message, true); }
}

// ---------- Staff page (admin only) ----------
let ops = null, opsTab = 'overview', ws = null, wsTimer = null, opsFilter = { q: '', status: '' };
const OPS_TABS = [['overview', 'fa-house', 'Overview'], ['reports', 'fa-file-lines', 'Reports'], ['claims', 'fa-handshake', 'Claims'], ['users', 'fa-users', 'Users'], ['activity', 'fa-clock-rotate-left', 'Activity']];
function initOps() {
    if (!isAdmin()) { location.replace('login.html?role=admin&next=admin.html'); return; }
    loadOps(); startWs();
}
async function loadOps() {
    try { const [ov, items] = await Promise.all([api('/admin/overview'), api('/admin/items')]); ops = { ov, items }; renderOps(); }
    catch (e) { if (isAdmin()) $('ops-body').innerHTML = errBox(e.message, true); }
}
const statusPill = s => `<span class="px-2.5 py-1 rounded-full text-[11px] font-bold ${s === 'Matched' || s === 'Approved' || s === 'Verified' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : s === 'Returned' ? 'bg-sky-50 text-sky-700 border border-sky-200' : s === 'Rejected' ? 'bg-red-50 text-red-700 border border-red-200' : 'bg-amber-50 text-amber-700 border border-amber-200'}">${esc(s)}</span>`;
function itemsTable(list) {
    const btn = (a, id, label, cls) => `<button data-act="${a}" data-id="${esc(id)}" class="px-3 py-1.5 ${cls} rounded-lg text-xs font-semibold">${label}</button>`;
    return `<div class="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden"><div class="overflow-x-auto"><table class="w-full text-left text-xs text-slate-600"><thead class="bg-slate-50 font-semibold text-slate-500 border-b border-slate-200"><tr><th class="px-5 py-3">Report</th><th class="px-5 py-3">Item</th><th class="px-5 py-3">Location</th><th class="px-5 py-3">Status</th><th class="px-5 py-3">Received</th><th class="px-5 py-3 text-right">Action</th></tr></thead><tbody class="divide-y divide-slate-100">${list.map(i => `<tr class="hover:bg-slate-50"><td class="px-5 py-3 font-bold text-slate-900">${esc(i.id)}<div class="text-[10px] font-medium text-slate-400">${esc(i.report_type)}</div></td><td class="px-5 py-3"><div class="flex items-center gap-3"><img src="${esc(imgSrc(i.image))}" alt="" class="w-9 h-9 rounded-lg object-cover"><div><div class="font-medium text-slate-900">${esc(i.name)}</div><div class="text-[10px] text-slate-400">${i.cnn_predicted_label ? 'AI: ' + esc(i.cnn_predicted_label) + ' • ' : ''}${esc(i.reporter_name || '')} ${i.reporter_phone ? '• ' + esc(i.reporter_phone) : ''}</div></div></div></td><td class="px-5 py-3">${esc(i.station)}<div class="text-[10px] text-slate-400">${esc(i.mode)}</div></td><td class="px-5 py-3">${statusPill(i.status)}</td><td class="px-5 py-3">${esc(i.created_at || fmtDate(i.date))}</td><td class="px-5 py-3"><div class="flex gap-1.5 justify-end flex-wrap">${!i.is_approved && i.status !== 'Rejected' ? btn('approve', i.id, 'Approve', 'bg-transit-600 hover:bg-transit-700 text-white') : ''}${i.status !== 'Rejected' && i.status !== 'Returned' ? btn('reject', i.id, 'Reject', 'bg-white border border-slate-300 text-slate-700 hover:bg-slate-50') : ''}${i.is_approved && i.status !== 'Returned' ? btn('return', i.id, 'Mark returned', 'bg-sky-600 hover:bg-sky-700 text-white') : ''}</div></td></tr>`).join('') || '<tr><td colspan="6" class="px-5 py-8 text-center text-slate-500">Nothing here yet.</td></tr>'}</tbody></table></div></div>`;
}
function renderOps() {
    if (!ops) return;
    const { ov, items } = ops, k = ov.kpis, review = ov.claims.filter(c => c.verification_status === 'Under Review').length;
    const nav = cls => OPS_TABS.map(([t, ic, l]) => `<button data-act="ops-tab" data-tab="${t}" class="${cls} ${t === opsTab ? 'bg-transit-50 text-transit-700 font-semibold' : 'text-slate-600 hover:bg-slate-50 font-medium'}"><i class="fa-solid ${ic}"></i> ${l}${t === 'reports' && k.pending_approval ? ` <span class="ml-auto bg-amber-100 text-amber-800 text-[10px] font-bold px-1.5 rounded-full">${k.pending_approval}</span>` : ''}</button>`).join('');
    $('ops-nav').innerHTML = nav('w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm');
    const kpi = (label, val, sub, ic, tone) => `<div class="bg-white rounded-2xl p-5 shadow-sm border border-slate-200"><div class="flex items-center justify-between text-slate-500 text-xs mb-2"><span class="font-medium">${label}</span><div class="w-8 h-8 rounded-xl ${tone} flex items-center justify-center"><i class="fa-solid ${ic}"></i></div></div><div class="text-3xl font-extrabold text-slate-900 mb-1">${val}</div><div class="text-xs text-slate-500">${sub}</div></div>`;
    const feed = list => list.map(l => `<div class="px-3 py-2 bg-slate-50 border-l-2 border-transit-500 rounded-md text-xs"><div class="flex justify-between text-[10px] text-slate-500"><b>${esc(l.event_type)}</b><span>${esc(l.timestamp)}</span></div>${esc(l.message)}</div>`).join('') || '<p class="text-xs text-slate-500">No activity yet.</p>';
    let body = `<div class="md:hidden flex gap-1 overflow-x-auto mb-4">${nav('shrink-0 flex items-center gap-2 px-3 py-2 rounded-xl text-xs')}</div>`;
    if (opsTab === 'overview') {
        const by = {}; items.forEach(i => by[i.status] = (by[i.status] || 0) + 1);
        body += `<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">${kpi('Awaiting approval', k.pending_approval, `${k.reported_lost} lost • ${k.received_found} found reports in total`, 'fa-folder-open', 'bg-amber-50 text-amber-600')}${kpi('Live on the board', k.approved_live, 'Approved and public', 'fa-eye', 'bg-transit-50 text-transit-600')}${kpi('Claims to review', review, `${ov.claims.length} claim${ov.claims.length === 1 ? '' : 's'} in total`, 'fa-handshake', 'bg-sky-50 text-sky-600')}${kpi('Items returned', k.returned_count, `${k.total_users} registered users`, 'fa-circle-check', 'bg-emerald-50 text-emerald-600')}</div>`;
        body += k.pending_approval ? `<div class="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-center justify-between mb-6 text-sm"><div class="flex items-center gap-3 text-amber-900"><i class="fa-solid fa-triangle-exclamation text-amber-600 text-lg"></i><div><b>Needs attention:</b> ${k.pending_approval} report${k.pending_approval === 1 ? '' : 's'} waiting for review</div></div><button data-act="ops-tab" data-tab="reports" class="text-xs font-bold text-amber-900 bg-amber-100 hover:bg-amber-200 px-3 py-1.5 rounded-lg">Review reports</button></div>` : '';
        body += `<h3 class="font-bold text-slate-900 mb-3">Recent reports</h3>${itemsTable(items.slice(0, 6))}<div class="grid grid-cols-1 lg:grid-cols-3 gap-6 mt-6"><div class="lg:col-span-2 bg-white rounded-2xl p-6 shadow-sm border border-slate-200"><h4 class="font-bold text-slate-900 text-sm mb-3">Live activity</h4><div class="space-y-2 max-h-72 overflow-y-auto">${feed(ov.logs.slice(0, 12))}</div></div><div class="bg-transit-50 rounded-2xl p-6 border border-transit-100"><h4 class="font-bold text-slate-900 text-sm mb-3">Reports by status</h4>${Object.entries(by).map(([s, n]) => `<div class="mb-2"><div class="flex justify-between text-xs text-slate-700 mb-1"><span>${esc(s)}</span><b>${n}</b></div><div class="h-2 bg-white rounded-full"><div class="h-2 bg-transit-600 rounded-full" style="width:${Math.round(n / items.length * 100)}%"></div></div></div>`).join('')}</div></div>`;
    } else if (opsTab === 'reports') {
        const sts = [...new Set(items.map(i => i.status))];
        body += `<div class="flex flex-col sm:flex-row gap-3 mb-4"><input id="ops-q" value="${esc(opsFilter.q)}" oninput="opsFilterChange()" placeholder="Search name, reference, station, reporter…" class="flex-grow px-3 py-2 bg-white border border-slate-300 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-transit-500"><select id="ops-status" onchange="opsFilterChange()" class="px-3 py-2 bg-white border border-slate-300 rounded-xl text-sm"><option value="">All statuses</option>${sts.map(s => `<option ${s === opsFilter.status ? 'selected' : ''}>${esc(s)}</option>`).join('')}</select><button data-act="export-csv" class="px-4 py-2 bg-white border border-slate-300 hover:bg-slate-50 rounded-xl text-sm font-semibold text-slate-700"><i class="fa-solid fa-file-csv text-transit-600"></i> Export CSV</button></div><div id="ops-table">${itemsTable(filteredItems())}</div>`;
    }
    else if (opsTab === 'claims') body += `<div class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100">${ov.claims.map(c => { const it = items.find(i => i.id === c.item_ref_code), open = c.verification_status === 'Under Review'; return `<div class="p-4 text-xs"><div class="flex justify-between gap-2"><b class="text-slate-900">#${esc(c.item_ref_code)} ${esc(c.item_name || '')} • ${esc(c.claimant_name)}</b><span class="text-slate-500 shrink-0">${esc(c.created_at)}</span></div><div class="text-slate-500 mt-0.5">${esc(c.claimant_phone)} • ${statusPill(c.verification_status)}</div><p class="mt-2 text-slate-700 bg-slate-50 rounded-lg p-2"><b>Owner's hidden detail:</b> ${esc(c.identifying_detail)}</p><div class="flex gap-2 mt-2">${open ? `<button data-act="claim-verify" data-id="${c.id}" class="px-3 py-1.5 bg-transit-600 hover:bg-transit-700 text-white rounded-lg font-semibold">Verify claim</button><button data-act="claim-reject" data-id="${c.id}" class="px-3 py-1.5 bg-white border border-slate-300 text-slate-700 hover:bg-slate-50 rounded-lg font-semibold">Reject</button>` : ''}${c.verification_status === 'Verified' && it && it.status !== 'Returned' ? `<button data-act="return" data-id="${esc(c.item_ref_code)}" class="px-3 py-1.5 bg-sky-600 hover:bg-sky-700 text-white rounded-lg font-semibold">Mark item returned</button>` : ''}</div></div>`; }).join('') || '<p class="p-6 text-sm text-slate-500">No claims yet.</p>'}</div>`;
    else if (opsTab === 'users') body += `<div class="bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100">${ov.users.map(u => `<div class="p-4 text-xs flex justify-between"><div><b class="text-slate-900">${esc(u.full_name)}</b><div class="text-slate-500">${esc(u.email)} ${u.phone ? '• ' + esc(u.phone) : ''}</div></div><div class="text-right"><span class="font-semibold text-slate-700">${esc(u.role)}</span><div class="text-slate-400">${esc(u.created_at)}</div></div></div>`).join('')}</div>`;
    else body += `<div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-2">${feed(ov.logs)}</div>`;
    $('ops-body').innerHTML = body;
}
function filteredItems() {
    const q = opsFilter.q.toLowerCase();
    return ops.items.filter(i => (!opsFilter.status || i.status === opsFilter.status) && (!q || [i.id, i.name, i.station, i.reporter_name, i.reporter_email, i.category].some(v => String(v || '').toLowerCase().includes(q))));
}
function opsFilterChange() { opsFilter = { q: $('ops-q').value.trim(), status: $('ops-status').value }; $('ops-table').innerHTML = itemsTable(filteredItems()); }
function exportCsv() {
    const rows = [['Report', 'Type', 'Item', 'Category', 'Color', 'Station', 'Mode', 'Date', 'Status', 'Reporter', 'Phone', 'Email', 'Received']];
    filteredItems().forEach(i => rows.push([i.id, i.report_type, i.name, i.category, i.color, i.station, i.mode, i.date, i.status, i.reporter_name, i.reporter_phone, i.reporter_email, i.created_at]));
    const cell = v => { let t = String(v ?? ''); if (/^(=|@|\t|\r|[+-](?![\d\s(]))/.test(t)) t = "'" + t; return '"' + t.replace(/"/g, '""') + '"'; };
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(cell).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    a.download = `transitfind-reports-${today()}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
async function resolveClaim(act, id) {
    try { await api(`/admin/claims/${id}/${act}`, { method: 'POST' }); showToast(act === 'verify' ? 'Claim verified. You can now hand over the item.' : 'Claim rejected.'); loadOps(); }
    catch (e) { showToast(e.message, 'error'); }
}
async function moderate(act, id) {
    try { await api(`/admin/items/${encodeURIComponent(id)}/${act}`, { method: 'POST' }); showToast(`#${id} ${act === 'approve' ? 'approved and live' : act === 'reject' ? 'rejected' : 'marked as returned'}`); loadOps(); }
    catch (e) { showToast(e.message, 'error'); }
}
function wsStatus(ok, text) { $('ws-dot').className = 'w-2 h-2 rounded-full ' + (ok ? 'bg-emerald-500' : 'bg-amber-500'); $('ws-text').textContent = text; }
function startWs() {
    if (PAGE !== 'operations' || ws || !isAdmin()) return;
    ws = new WebSocket(`${WS}?token=${encodeURIComponent(token)}`);
    ws.onopen = () => wsStatus(true, 'Live monitor on');
    ws.onmessage = () => { clearTimeout(wsTimer); wsTimer = setTimeout(loadOps, 400); };
    ws.onclose = ev => { ws = null; wsStatus(false, 'Reconnecting…'); if (ev.code !== 4401 && isAdmin()) setTimeout(startWs, 3000); };
}
function stopWs() { if (ws) { const w = ws; ws = null; w.close(); } }

// ---------- Chat assistant (all pages) ----------
const chatSession = 'web-' + Math.random().toString(36).slice(2, 10);
function injectChat() {
    const fab = document.createElement('button');
    fab.id = 'chat-fab'; fab.type = 'button'; fab.setAttribute('aria-label', 'Open TransitFind assistant'); fab.onclick = toggleChat;
    fab.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-5.4A8 8 0 1 1 21 12z"/></svg>';
    const panel = document.createElement('div');
    panel.id = 'chat-panel'; panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'TransitFind assistant');
    panel.innerHTML = '<div class="chat-head"><span>TransitFind assistant</span><button type="button" aria-label="Close" onclick="toggleChat()">&times;</button></div><div id="chat-log"></div><form id="chat-form" onsubmit="sendChat(event)"><input id="chat-input" required maxlength="300" autocomplete="off" placeholder="Describe your item or enter TF-1042"><button id="chat-send" type="submit">Send</button></form>';
    document.body.append(panel, fab);
}
function chatAdd(text, mine, items) {
    const row = document.createElement('div'); row.className = 'chat-row' + (mine ? ' me' : '');
    const b = document.createElement('div'); b.className = 'chat-bub'; b.textContent = text; row.appendChild(b);
    (items || []).forEach(i => { const a = document.createElement('button'); a.type = 'button'; a.className = 'chat-link'; a.dataset.act = 'open'; a.dataset.id = i.id; a.textContent = `#${i.id} ${i.name} – ${i.station}`; row.appendChild(a); });
    $('chat-log').appendChild(row); $('chat-log').scrollTop = 1e6;
}
function toggleChat() {
    const p = $('chat-panel'), open = !p.classList.contains('open'); p.classList.toggle('open', open);
    if (open) { if (!$('chat-log').children.length) chatAdd('Hi! Tell me what you lost (for example "black backpack at CSMT") or enter a report number like TF-1042.'); $('chat-input').focus(); }
}
async function sendChat(e) {
    e.preventDefault(); const inp = $('chat-input'), msg = inp.value.trim(); if (!msg) return;
    inp.value = ''; chatAdd(msg, true); $('chat-send').disabled = true;
    try { const r = await api('/chat/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg, session_id: chatSession }) }); chatAdd(r.reply, false, r.matched_items); }
    catch (ex) { chatAdd(ex.message, false); }
    $('chat-send').disabled = false;
}

// ---------- Wiring ----------
document.addEventListener('click', e => {
    const el = e.target.closest('[data-act]'); if (!el) return;
    const a = el.dataset.act, id = el.dataset.id;
    if (a === 'open') openItem(id);
    else if (a === 'approve' || a === 'reject' || a === 'return') moderate(a, id);
    else if (a === 'ops-tab') { opsTab = el.dataset.tab; renderOps(); }
    else if (a === 'claim-verify') resolveClaim('verify', id);
    else if (a === 'claim-reject') resolveClaim('reject', id);
    else if (a === 'export-csv') exportCsv();
    else if (a === 'refresh') loadOps();
    else if (a === 'retry') location.reload();
    else if (a === 'reset') resetFilters();
    else if (a === 'rm-photo') clearReportPhoto();
    else if (a === 'report-again') reportAgain();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeClaimModal(); const p = $('chat-panel'); if (p) p.classList.remove('open'); } });
window.addEventListener('DOMContentLoaded', () => {
    renderAuthSlot(); injectChat();
    ({ home: initHome, search: initSearch, report: initReport, item: initItem, operations: initOps, login: initLogin, mine: initMine })[PAGE]?.();
});
