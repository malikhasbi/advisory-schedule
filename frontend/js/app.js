const $ = (id) => document.getElementById(id);
let currentUser = null;
let appointments = [];
let toastTimer;

const STATUS = {
  pending: ['Menunggu respons', 'pending'],
  approved: ['Disetujui', 'approved'],
  revision_requested: ['Perlu revisi', 'revision_requested'],
};

function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
}
function showToast(message) {
  const el = $('toast'); el.textContent = message; el.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), 3000);
}
async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: 'same-origin',
    headers: {'Content-Type': 'application/json', ...(options.headers || {})},
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(body.error || `Permintaan gagal (${response.status})`);
    error.status = response.status; throw error;
  }
  return {body, container: response.headers.get('X-Handled-By')};
}
function setUser(user) {
  currentUser = user;
  const lecturer = user.role === 'lecturer';
  $('loginScreen').classList.add('hidden'); $('appShell').classList.remove('hidden');
  $('sideName').textContent = user.name; $('topName').textContent = user.name;
  $('sideRole').textContent = lecturer ? 'Dosen pembimbing' : `Mahasiswa · ${user.nim || ''}`;
  $('sideAvatar').textContent = user.name.slice(0,1).toUpperCase();
  $('roleEyebrow').textContent = lecturer ? 'AREA DOSEN PEMBIMBING' : 'AREA MAHASISWA';
  $('welcomeTitle').textContent = lecturer ? 'Selamat datang, ' + user.name : 'Selamat datang, ' + user.name;
  $('welcomeText').textContent = lecturer ? 'Tinjau pengajuan dan berikan respons bimbingan mahasiswa.' : 'Ajukan konsultasi dan pantau perkembangan bimbingan tugas akhir Anda.';
  $('newAppointmentBtn').classList.toggle('hidden', lecturer);
  $('listTitle').textContent = lecturer ? 'Pengajuan bimbingan mahasiswa' : 'Daftar pengajuan bimbingan';
  $('listSubtitle').textContent = lecturer ? 'Tinjau detail, draf, dan berikan respons terhadap pengajuan.' : 'Pantau status dan respons dosen pembimbing.';
}
async function loadAppointments() {
  const {body} = await api('/appointments');
  appointments = body.appointments || [];
  renderAppointments();
}
function renderAppointments() {
  const total = appointments.length;
  $('statTotal').textContent = total;
  $('statPending').textContent = appointments.filter(x => x.status === 'pending').length;
  $('statApproved').textContent = appointments.filter(x => x.status === 'approved').length;
  $('statRevision').textContent = appointments.filter(x => x.status === 'revision_requested').length;
  const query = $('searchInput').value.trim().toLowerCase();
  const status = $('statusFilter').value;
  const filtered = appointments.filter(a => {
    const searchable = [a.student_name, a.student_nim, a.supervisor_name, a.chapter].join(' ').toLowerCase();
    return (!query || searchable.includes(query)) && (status === 'all' || a.status === status);
  });
  if (!filtered.length) {
    $('appointmentsList').innerHTML = `<div class="empty-state">${appointments.length ? 'Tidak ada pengajuan yang sesuai filter.' : 'Belum ada pengajuan bimbingan.'}</div>`;
    return;
  }
  $('appointmentsList').innerHTML = filtered.map(a => {
    const [label, cls] = STATUS[a.status] || ['Tidak diketahui','pending'];
    const dateText = new Date(`${a.requested_date}T${a.requested_time}:00`).toLocaleString('id-ID',{dateStyle:'medium',timeStyle:'short'});
    const person = currentUser.role === 'lecturer' ? `${escapeHtml(a.student_name)} · ${escapeHtml(a.student_nim)}` : `Pembimbing: ${escapeHtml(a.supervisor_name)}`;
    return `<article class="appointment-card">
      <div><h4>${escapeHtml(a.chapter)} · ${person}</h4>
      <div class="appointment-meta"><span>▦ ${escapeHtml(dateText)}</span><span>◷ ${escapeHtml(a.supervisor_name)}</span><span>#${a.id}</span></div></div>
      <div class="card-actions"><span class="badge ${cls}">${label}</span><button class="btn subtle" data-detail="${a.id}">Detail</button></div>
    </article>`;
  }).join('');
  document.querySelectorAll('[data-detail]').forEach(btn => btn.addEventListener('click', () => openDetail(Number(btn.dataset.detail))));
}
function openDetail(id) {
  const a = appointments.find(x => x.id === id); if (!a) return;
  const [label, cls] = STATUS[a.status] || ['Tidak diketahui','pending'];
  const lecturer = currentUser.role === 'lecturer';
  const history = (a.feedback_history || []).map(h => `<div class="history-item"><strong>${escapeHtml(h.lecturer_name)} · ${h.decision === 'approved' ? 'Disetujui' : 'Meminta revisi'}</strong><br><small>${escapeHtml(new Date(h.created_at).toLocaleString('id-ID'))}</small><p>${escapeHtml(h.feedback || 'Tidak ada catatan.')}</p></div>`).join('') || '<p class="muted">Belum ada riwayat respons.</p>';
  $('detailContent').innerHTML = `
    <div class="modal-head"><div><p class="eyebrow">DETAIL PENGAJUAN #${a.id}</p><h3>${escapeHtml(a.chapter)} · Bimbingan TA</h3><span class="badge ${cls}">${label}</span></div><button type="button" class="icon-btn" id="detailClose">×</button></div>
    <div class="detail-grid">
      <div class="detail-item"><small>Mahasiswa</small><strong>${escapeHtml(a.student_name)} (${escapeHtml(a.student_nim)})</strong></div>
      <div class="detail-item"><small>Dosen pembimbing</small><strong>${escapeHtml(a.supervisor_name)}</strong></div>
      <div class="detail-item"><small>Tanggal konsultasi</small><strong>${escapeHtml(a.requested_date)} · ${escapeHtml(a.requested_time)} WIB</strong></div>
      <div class="detail-item"><small>Status</small><strong>${label}</strong></div>
      <div class="detail-item" style="grid-column:1/-1"><small>Draf Tugas Akhir</small><strong><a href="${escapeHtml(a.draft_url)}" target="_blank" rel="noopener noreferrer">Buka tautan draf ↗</a></strong></div>
      <div class="detail-item" style="grid-column:1/-1"><small>Keterangan mahasiswa</small><strong>${escapeHtml(a.notes || 'Tidak ada keterangan tambahan.')}</strong></div>
    </div>
    <section class="feedback-box"><h4>Respons dosen terbaru</h4><p>${escapeHtml(a.feedback || 'Belum ada respons dari dosen pembimbing.')}</p></section>
    <section style="margin-top:18px"><h4 style="font-size:12px;margin:0 0 8px">Riwayat respons</h4>${history}</section>
    ${lecturer ? `<form id="feedbackForm" class="feedback-form"><strong style="font-size:12px">Berikan respons dosen</strong><label>Keputusan<select id="decision"><option value="approved">Setujui jadwal</option><option value="revision_requested">Minta revisi</option></select></label><label>Catatan / umpan balik<textarea id="feedbackText" rows="3" maxlength="2000" placeholder="Tuliskan catatan untuk mahasiswa..."></textarea></label><div><button class="btn primary" type="submit">Simpan respons</button></div></form>` : (a.status === 'pending' ? `<div class="modal-actions"><button class="btn danger" id="deleteAppointment">Hapus pengajuan</button></div>` : '')}`;
  $('detailDialog').showModal();
  $('detailClose').addEventListener('click', () => $('detailDialog').close());
  if (lecturer) {
    $('feedbackForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      try {
        const decision = $('decision').value;
        await api(`/appointments/${id}/feedback`, {method:'PUT', body:JSON.stringify({decision, feedback:$('feedbackText').value})});
        $('detailDialog').close(); await loadAppointments(); showToast('Respons dosen berhasil disimpan.');
      } catch (error) { showToast(error.message); }
    });
  } else if (a.status === 'pending') {
    $('deleteAppointment').addEventListener('click', async () => {
      if (!confirm('Hapus pengajuan bimbingan ini?')) return;
      try { await api(`/appointments/${id}`, {method:'DELETE'}); $('detailDialog').close(); await loadAppointments(); showToast('Pengajuan berhasil dihapus.'); }
      catch (error) { showToast(error.message); }
    });
  }
}

$('loginForm').addEventListener('submit', async (event) => {
  event.preventDefault(); $('loginError').textContent = '';
  try {
    const {body} = await api('/login', {method:'POST', body:JSON.stringify({email:$('loginEmail').value, password:$('loginPassword').value})});
    setUser(body.user); await loadAppointments();
  } catch (error) { $('loginError').textContent = error.message; }
});
$('logoutBtn').addEventListener('click', async () => {
  try { await api('/logout', {method:'POST', body:JSON.stringify({})}); } catch (_) {}
  currentUser = null; appointments = []; $('appShell').classList.add('hidden'); $('loginScreen').classList.remove('hidden'); $('loginPassword').value = '';
});
$('newAppointmentBtn').addEventListener('click', () => {
  const today = new Date(); const local = new Date(today.getTime() - today.getTimezoneOffset()*60000).toISOString().slice(0,10);
  $('requestedDate').min = local; $('requestedDate').value = local; $('appointmentDialog').showModal();
});
document.querySelectorAll('.close-dialog').forEach(btn => btn.addEventListener('click', () => $('appointmentDialog').close()));
$('appointmentForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const payload = {supervisor_name:$('supervisorName').value, chapter:$('chapter').value, requested_date:$('requestedDate').value, requested_time:$('requestedTime').value, draft_url:$('draftUrl').value, notes:$('notes').value};
  try {
    await api('/appointments', {method:'POST', body:JSON.stringify(payload)});
    $('appointmentDialog').close(); $('appointmentForm').reset(); await loadAppointments(); showToast('Pengajuan bimbingan berhasil dikirim.');
  } catch (error) { showToast(error.message); }
});
$('refreshBtn').addEventListener('click', async () => { try { await loadAppointments(); showToast('Data diperbarui.'); } catch(e) { showToast(e.message); } });
$('searchInput').addEventListener('input', renderAppointments);
$('statusFilter').addEventListener('change', renderAppointments);
$('navDashboard').addEventListener('click', () => window.scrollTo({top:0,behavior:'smooth'}));

(async function bootstrap() {
  try { const {body} = await api('/me'); setUser(body.user); await loadAppointments(); }
  catch (_) { $('loginScreen').classList.remove('hidden'); $('appShell').classList.add('hidden'); }
})();
