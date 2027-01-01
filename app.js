const root = document.getElementById('app');
const state = {
  user: null,
  page: 'dashboard',
  message: '',
  error: false,
  data: {},
  filters: {
    from: `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, '0')}-01`,
    to: new Date().toLocaleDateString('sv')
  }
};

const pages = [
  ['dashboard', 'Ringkasan', '⌂'],
  ['transactions', 'Buku Kas', '▤'],
  ['expenses', 'Pengeluaran', '↘'],
  ['reservations', 'Reservasi', '⌑'],
  ['deposits', 'Deposit', '◉'],
  ['shifts', 'Shift & Absensi', '◷'],
  ['staff', 'Staff & Jadwal', '♙'],
  ['payroll', 'Penggajian', 'Rp'],
  ['reports', 'Laporan', '▥'],
  ['rates', 'Tarif Kamar', '⌂'],
  ['activity', 'Log Aktivitas', '≡'],
  ['backup', 'Cadangan Data', '↓']
];

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function rupiah(value) {
  return `Rp${Number(value || 0).toLocaleString('id-ID')}`;
}

function api(path, options = {}) {
  const headers = { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers };
  return fetch(path, { credentials: 'same-origin', ...options, headers })
    .then(async response => {
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        const error = new Error(body.error || 'Permintaan gagal.');
        error.status = response.status;
        throw error;
      }
      return body;
    });
}

function setMessage(message, error = false) {
  state.message = message;
  state.error = error;
}

function input(name, label, type = 'text', extra = '') {
  return `<label>${label}<input name="${name}" type="${type}" ${extra}></label>`;
}

function select(name, label, options) {
  return `<label>${label}<select name="${name}">${options.map(option =>
    `<option value="${escapeHtml(option.value)}">${escapeHtml(option.label)}</option>`
  ).join('')}</select></label>`;
}

function table(headers, rows, empty = 'Belum ada data.') {
  return `<div class="table-scroll"><table><thead><tr>${headers.map(x => `<th>${x}</th>`).join('')}</tr></thead>
    <tbody>${rows || `<tr><td class="empty" colspan="${headers.length}">${empty}</td></tr>`}</tbody></table></div>`;
}

function statusBadge(status) {
  const type = status === 'Disetujui' || status === 'Check-out' || status === 'Dikembalikan'
    ? 'success' : status === 'Menunggu' || status === 'Dipesan' || status === 'Ditahan'
      ? 'pending' : 'muted';
  return `<span class="badge ${type}">${escapeHtml(status)}</span>`;
}

function navLinks(role) {
  return pages.filter(([key]) => role === 'Admin' || !['staff', 'payroll', 'rates', 'activity', 'backup'].includes(key))
    .map(([key, title, icon]) => `<button class="nav-link ${state.page === key ? 'active' : ''}" data-page="${key}">
      <span class="nav-icon">${icon}</span>${title}</button>`).join('');
}

async function loadPage() {
  if (!state.user) return;
  const today = new Date().toLocaleDateString('sv');
  const weekTo = new Date(Date.now() + 6 * 86400000).toLocaleDateString('sv');
  const requests = {
    dashboard: [['dashboard', '/api/dashboard']],
    transactions: [['transactions', `/api/transactions?from=${state.filters.from}&to=${state.filters.to}`], ['categories', '/api/categories']],
    expenses: [['expenses', '/api/expenses'], ['categories', '/api/categories']],
    reservations: [['reservations', '/api/reservations'], ['rates', '/api/room-rates']],
    deposits: [['deposits', '/api/deposits'], ['reservations', '/api/reservations']],
    shifts: [['dashboard', '/api/dashboard'], ['shifts', '/api/shifts'], ['attendance', '/api/attendance']],
    staff: [['staff', '/api/staff'], ['schedules', `/api/schedules?from=${today}&to=${weekTo}`]],
    payroll: [['payroll', `/api/payroll?month=${state.payrollMonth || today.slice(0, 7)}`]],
    reports: [['reports', `/api/reports?from=${state.filters.from}&to=${state.filters.to}`], ['transactions', `/api/transactions?from=${state.filters.from}&to=${state.filters.to}`]],
    rates: [['rates', '/api/room-rates']],
    activity: [['activity', '/api/activity']],
    backup: []
  };
  const selected = requests[state.page] || [];
  const results = await Promise.all(selected.map(([, path]) => api(path)));
  selected.forEach(([key], index) => { state.data[key] = results[index]; });
  render();
}

function renderLogin() {
  root.innerHTML = `<section class="login-shell">
    <div class="login-brand"><div class="brand-mark">PY</div><p>HOSPITALITY · FINANCE</p><h1>Keuangan rapi,<br>layanan lebih berarti.</h1>
      <span>Platform operasional Hotel Puri Yaksa</span></div>
    <form id="login-form" class="login-card">
      <div class="brand-mark small">PY</div><p class="eyebrow">SELAMAT DATANG</p><h2>Masuk ke akun</h2>
      ${input('username', 'Nama pengguna', 'text', 'autocomplete="username" required')}
      ${input('password', 'Kata sandi', 'password', 'autocomplete="current-password" required')}
      ${state.message ? `<p class="notice ${state.error ? 'error' : ''}">${escapeHtml(state.message)}</p>` : ''}
      <button class="primary wide">Masuk ke Puri Yaksa</button>
      <p class="login-hint">Demo Manager: <b>admin / admin123</b><br>Front Office: <b>kasir / kasir123</b></p>
    </form>
  </section>`;
}

function renderDashboard() {
  const d = state.data.dashboard || {};
  const shift = d.active_shift;
  return `<div class="page-heading"><div><p class="eyebrow">RINGKASAN HARI INI</p><h1>Selamat datang, ${escapeHtml(state.user.display_name)}</h1>
    <p>Pantau operasional dan keuangan Hotel Puri Yaksa.</p></div><span class="date-pill">${new Date().toLocaleDateString('id-ID', { dateStyle: 'full' })}</span></div>
    <section class="metric-grid">
      <article class="metric-card"><span>Saldo kas</span><strong>${rupiah(d.balance)}</strong><small>Akumulasi kas masuk dan keluar</small></article>
      <article class="metric-card"><span>Arus kas bulan ini</span><strong>${rupiah(d.month_net)}</strong><small>Selisih bulan berjalan</small></article>
      <article class="metric-card"><span>Menunggu persetujuan</span><strong>${d.pending_expenses || 0}</strong><small>Pengeluaran operasional</small></article>
      <article class="metric-card"><span>Kamar terisi</span><strong>${d.occupied_rooms || 0}</strong><small>Reservasi aktif hari ini</small></article>
    </section>
    <section class="panel shift-panel"><div><p class="eyebrow">SHIFT FRONT OFFICE</p><h2>${shift ? `Shift ${escapeHtml(shift.shift_type)} sedang aktif` : 'Belum ada shift aktif'}</h2>
      <p>${shift ? `Dimulai ${new Date(shift.started_at).toLocaleString('id-ID')}` : 'Mulai shift untuk menghubungkan pencatatan dengan operasional.'}</p></div>
      <button class="primary" data-page="shifts">${shift ? 'Buka shift' : 'Mulai operasional'}</button></section>
    <section class="quick-grid"><button class="quick-card" data-page="transactions"><span>＋</span><b>Catat transaksi kas</b><small>Kas masuk dan keluar</small></button>
      <button class="quick-card" data-page="reservations"><span>⌑</span><b>Buat reservasi</b><small>Walk-in dan kanal OTA</small></button>
      <button class="quick-card" data-page="expenses"><span>↘</span><b>Catat pengeluaran</b><small>Persetujuan sesuai nominal</small></button></section>
    ${d.deposits_due ? `<div class="notice warning">Ada ${d.deposits_due} deposit yang jatuh tempo dalam 7 hari. <button class="text-button" data-page="deposits">Tinjau deposit</button></div>` : ''}`;
}

function renderTransactions() {
  const rows = state.data.transactions || [];
  const categories = state.data.categories || [];
  const list = rows.map(row => `<tr><td>${escapeHtml(row.transaction_date)}</td><td><b>${escapeHtml(row.description)}</b><small>${escapeHtml(row.staff_name || row.created_by || '')}</small></td>
    <td>${escapeHtml(row.category)}</td><td>${statusBadge(row.kind)}</td><td class="amount">${rupiah(row.amount)}</td>
    <td>${state.user.role === 'Admin' && !row.source_type ? `<button class="icon-button danger-text" data-action="delete-transaction" data-id="${row.id}" aria-label="Hapus transaksi">Hapus</button>` : '—'}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">FRONT OFFICE · KEUANGAN</p><h1>Buku Kas</h1><p>Transaksi dari reservasi dan pengeluaran tercatat otomatis.</p></div></div>
    <section class="panel"><h2>Catat transaksi</h2><form id="transaction-form" class="form-grid">
      ${input('date', 'Tanggal', 'date', `value="${new Date().toLocaleDateString('sv')}" required`)}
      ${select('kind', 'Jenis', [{value:'Masuk',label:'Kas masuk'},{value:'Keluar',label:'Kas keluar'}])}
      ${select('category', 'Kategori', categories.map(c => ({value:c,label:c})))}
      ${input('description', 'Keterangan', 'text', 'required maxlength="160"')}
      ${input('amount', 'Nominal (Rp)', 'number', 'min="1" step="1" required')}
      <button class="primary align-end">Simpan transaksi</button></form></section>
    <section class="panel"><div class="panel-heading"><div><h2>Riwayat kas</h2><p>Filter transaksi menurut tanggal.</p></div>
      <form id="transaction-filter" class="inline-form">${input('from', 'Dari', 'date', `value="${state.filters.from}"`)}${input('to', 'Sampai', 'date', `value="${state.filters.to}"`)}<button class="secondary">Terapkan</button></form></div>
      ${table(['Tanggal','Keterangan','Kategori','Jenis','Nominal','Aksi'], list)}</section>`;
}

function renderExpenses() {
  const list = (state.data.expenses || []).map(row => `<tr><td>${escapeHtml(row.expense_date)}</td><td><b>${escapeHtml(row.description)}</b><small>${escapeHtml(row.staff_name || '')}</small></td>
    <td>${escapeHtml(row.category)}</td><td class="amount">${rupiah(row.amount)}</td><td>${statusBadge(row.status)}${row.decision_reason ? `<small>${escapeHtml(row.decision_reason)}</small>` : ''}</td>
    <td>${state.user.role === 'Admin' && row.status === 'Menunggu' ? `<button class="secondary compact" data-action="expense-approve" data-id="${row.id}">Setujui</button> <button class="text-button danger-text" data-action="expense-reject" data-id="${row.id}">Tolak</button>` : '—'}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">OPERASIONAL</p><h1>Pengeluaran</h1><p>Nominal sampai Rp500.000 disetujui otomatis; lebih dari itu perlu persetujuan Manager.</p></div></div>
    <section class="panel"><h2>Pengajuan pengeluaran</h2><form id="expense-form" class="form-grid">
      ${input('date', 'Tanggal', 'date', `value="${new Date().toLocaleDateString('sv')}" required`)}
      ${select('category', 'Kategori', (state.data.categories || []).map(c => ({value:c,label:c})))}
      ${input('description', 'Keterangan', 'text', 'required maxlength="160"')}
      ${input('amount', 'Nominal (Rp)', 'number', 'min="1" step="1" required')}
      <button class="primary align-end">Ajukan pengeluaran</button></form></section>
    <section class="panel"><h2>Daftar pengeluaran</h2>${table(['Tanggal','Keterangan','Kategori','Nominal','Status','Tindakan'], list)}</section>`;
}

function renderReservations() {
  const rates = state.data.rates || [];
  const list = (state.data.reservations || []).map(row => `<tr><td><b>${escapeHtml(row.invoice_no)}</b><small>${escapeHtml(row.source)}</small></td>
    <td>${escapeHtml(row.guest_name)}<small>${escapeHtml(row.room_type)} · Kamar ${escapeHtml(row.room)}</small></td><td>${escapeHtml(row.checkin_date)} – ${escapeHtml(row.checkout_date)}</td>
    <td class="amount">${rupiah(row.total_amount)}</td><td>${statusBadge(row.status)}</td><td>
    ${row.status === 'Dipesan' ? `<button class="secondary compact" data-action="reservation-status" data-id="${row.id}" data-status="Check-in">Check-in</button>
      <button class="text-button danger-text" data-action="reservation-status" data-id="${row.id}" data-status="Dibatalkan">Batalkan</button>` : ''}
    ${row.status === 'Check-in' ? `<button class="secondary compact" data-action="reservation-status" data-id="${row.id}" data-status="Check-out">Check-out</button>` : ''}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">TAMU & KAMAR</p><h1>Reservasi</h1><p>Reservasi menghasilkan invoice dan pemasukan kas otomatis.</p></div></div>
    <section class="panel"><h2>Reservasi baru</h2><form id="reservation-form" class="form-grid">
      ${input('guest_name', 'Nama tamu', 'text', 'required maxlength="120"')}
      ${select('source', 'Sumber', ['Walk-in','Tiket.com','Booking.com'].map(x => ({value:x,label:x})))}
      ${select('room_type', 'Tipe kamar', rates.map(x => ({value:x.room_type,label:`${x.room_type} · ${rupiah(x.nightly_rate)}/malam`})))}
      ${input('room', 'Nomor kamar', 'text', 'required maxlength="20"')}
      ${input('checkin_date', 'Check-in', 'date', `value="${new Date().toLocaleDateString('sv')}" required`)}
      ${input('checkout_date', 'Check-out', 'date', `value="${new Date(Date.now() + 86400000).toLocaleDateString('sv')}" required`)}
      <button class="primary align-end">Buat reservasi</button></form></section>
    <section class="panel"><h2>Daftar reservasi</h2>${table(['Invoice','Tamu / Kamar','Masa inap','Total','Status','Tindakan'], list)}</section>`;
}

function renderDeposits() {
  const reservations = (state.data.reservations || []).filter(x => !['Dibatalkan'].includes(x.status));
  const options = reservations.map(x => ({value:x.id,label:`${x.invoice_no} · ${x.guest_name}`}));
  const list = (state.data.deposits || []).map(row => `<tr><td>${escapeHtml(row.invoice_no || `#${row.reservation_id}`)}</td>
    <td>${escapeHtml(row.reservation_guest || '')}</td><td>${escapeHtml(row.due_date)}</td><td class="amount">${rupiah(row.amount)}</td><td>${statusBadge(row.status)}</td><td>
    ${state.user.role === 'Admin' && row.status === 'Ditahan' ? `<button class="secondary compact" data-action="deposit-refund" data-id="${row.id}">Refund</button> <button class="text-button danger-text" data-action="deposit-forfeit" data-id="${row.id}">Hanguskan</button>` : '—'}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">DEPOSIT REFUNDABLE</p><h1>Deposit tamu</h1><p>Deposit yang ditahan bukan pemasukan. Deposit hangus masuk ke buku kas.</p></div></div>
    <section class="panel"><h2>Catat deposit</h2>${options.length ? `<form id="deposit-form" class="form-grid">
      ${select('reservation_id', 'Reservasi', options)}${input('amount', 'Nominal (Rp)', 'number', 'min="1" step="1" required')}
      ${input('due_date', 'Jatuh tempo', 'date', `value="${new Date().toLocaleDateString('sv')}" required`)}
      <button class="primary align-end">Simpan deposit</button></form>` : '<p>Buat reservasi terlebih dahulu untuk mencatat deposit.</p>'}</section>
    <section class="panel"><h2>Deposit aktif & riwayat</h2>${table(['Invoice','Tamu','Jatuh tempo','Nominal','Status','Tindakan'], list)}</section>`;
}

function renderShifts() {
  const d = state.data.dashboard || {};
  const shift = d.active_shift;
  const signature = `<div class="signature-box"><span>Tanda tangan digital untuk absensi</span><canvas id="signature" width="520" height="150"></canvas>
    <button type="button" class="text-button" data-action="clear-signature">Hapus tanda tangan</button></div>`;
  const controls = `<section class="panel"><div class="panel-heading"><div><h2>${shift ? `Shift ${escapeHtml(shift.shift_type)} aktif` : 'Mulai shift'}</h2>
      <p>${shift ? `Mulai ${new Date(shift.started_at).toLocaleString('id-ID')}` : 'Pilih shift sebelum mencatat operasional.'}</p></div>
      ${shift ? '<button class="secondary" data-action="end-shift">Akhiri shift</button>' : `<div class="button-row">
        <button class="primary" data-action="start-shift" data-shift="Pagi">Pagi</button>
        <button class="secondary" data-action="start-shift" data-shift="Siang">Siang</button>
        <button class="secondary" data-action="start-shift" data-shift="Malam">Malam</button></div>`}</section>
    <section class="panel"><h2>Absensi hari ini</h2><p>Check-in memakai tanda tangan digital; check-out menutup absensi harian.</p>
      ${state.user.role === 'Kasir' ? `${signature}<div class="button-row"><button class="primary" data-action="checkin">Check-in</button>
        <button class="secondary" data-action="checkout">Check-out</button></div>` : '<p>Manager dapat memantau kehadiran pada tabel berikut.</p>'}</section>`;
  const shifts = (state.data.shifts || []).map(row => `<tr><td>${escapeHtml(row.display_name)}</td><td>${escapeHtml(row.shift_type)}</td>
    <td>${new Date(row.started_at).toLocaleString('id-ID')}</td><td>${row.ended_at ? new Date(row.ended_at).toLocaleString('id-ID') : statusBadge('Aktif')}</td>
    <td>${escapeHtml(row.handover_notes || '—')}</td></tr>`).join('');
  const attendance = (state.data.attendance || []).map(row => `<tr><td>${escapeHtml(row.attendance_date)}</td><td>${escapeHtml(row.display_name)}</td>
    <td>${new Date(row.checkin_at).toLocaleTimeString('id-ID')}</td><td>${row.checkout_at ? new Date(row.checkout_at).toLocaleTimeString('id-ID') : '—'}</td>
    <td>${row.signature ? 'Tersimpan' : '—'}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">OPERASIONAL FRONT OFFICE</p><h1>Shift & Absensi</h1><p>Kelola shift aktif, absensi digital, dan handover antar petugas.</p></div></div>
    ${state.user.role === 'Kasir' ? controls : '<section class="panel"><h2>Ringkasan shift</h2><p>Data shift dan absensi tim ditampilkan di bawah.</p></section>'}
    <section class="panel"><h2>Riwayat shift & handover</h2>${table(['Staff','Shift','Mulai','Selesai','Catatan handover'], shifts)}
      <h2 class="subheading">Absensi</h2>${table(['Tanggal','Staff','Check-in','Check-out','Tanda tangan'], attendance)}</section>`;
}

function renderStaff() {
  const staff = state.data.staff || [];
  const list = staff.map(row => `<tr><td><b>${escapeHtml(row.display_name)}</b><small>${escapeHtml(row.username)}</small></td><td>${escapeHtml(row.shift_type)}</td>
    <td>${row.active ? statusBadge('Aktif') : statusBadge('Nonaktif')}</td><td>${row.role === 'Kasir' ? `<button class="text-button" data-action="staff-toggle" data-user="${escapeHtml(row.username)}" data-active="${row.active ? 'false' : 'true'}">${row.active ? 'Nonaktifkan' : 'Aktifkan'}</button>` : 'Manager'}</td></tr>`).join('');
  const schedules = (state.data.schedules || []).map(row => `<tr><td>${escapeHtml(row.schedule_date)}</td><td>${escapeHtml(row.display_name)}</td><td>${escapeHtml(row.shift_type)}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">MANAJEMEN TIM</p><h1>Staff & Jadwal</h1><p>Kelola akun Front Office dan jadwal mingguan.</p></div></div>
    <section class="panel"><h2>Tambah staff Front Office</h2><form id="staff-form" class="form-grid">
      ${input('display_name', 'Nama staff', 'text', 'required maxlength="100"')}${input('username', 'Nama pengguna', 'text', 'required maxlength="40"')}
      ${input('password', 'Kata sandi (min. 8 karakter)', 'password', 'minlength="8" required')}
      ${select('shift_type', 'Shift utama', ['Pagi','Siang','Malam'].map(x => ({value:x,label:x})))}
      <button class="primary align-end">Tambah staff</button></form></section>
    <section class="panel"><h2>Daftar staff</h2>${table(['Nama','Shift utama','Status','Aksi'], list)}</section>
    <section class="panel"><h2>Atur jadwal shift</h2><form id="schedule-form" class="form-grid">
      ${select('username', 'Staff', staff.filter(x => x.role === 'Kasir' && x.active).map(x => ({value:x.username,label:x.display_name})))}
      ${input('date', 'Tanggal', 'date', `value="${new Date().toLocaleDateString('sv')}" required`)}
      ${select('shift_type', 'Jadwal', ['Pagi','Siang','Malam','Libur'].map(x => ({value:x,label:x})))}
      <button class="primary align-end">Simpan jadwal</button></form>
      ${table(['Tanggal','Staff','Shift'], schedules)}</section>`;
}

function renderPayroll() {
  const data = state.data.payroll || { staff: [] };
  const list = (data.staff || []).map(row => `<tr><td>${escapeHtml(row.display_name)}</td><td>${row.paid_days}</td><td class="amount">${rupiah(data.daily_rate)}</td><td class="amount"><b>${rupiah(row.salary)}</b></td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">PENGGAJIAN</p><h1>Rekap gaji</h1><p>Estimasi gaji dihitung dari hari absensi dan tarif harian.</p></div><button class="secondary" data-action="print">Cetak rekap</button></div>
    <section class="panel"><div class="panel-heading"><h2>Periode & tarif</h2>
      <form id="payroll-filter" class="inline-form">${input('month', 'Bulan', 'month', `value="${state.payrollMonth || new Date().toLocaleDateString('sv').slice(0, 7)}" required`)}<button class="secondary">Tampilkan</button></form></div>
      <form id="payroll-rate-form" class="inline-form">${input('daily_rate', 'Tarif per hari (Rp)', 'number', `value="${data.daily_rate || 100000}" min="1" required`)}<button class="primary">Simpan tarif</button></form>
      ${table(['Nama staff','Hari dibayar','Tarif harian','Estimasi gaji'], list)}</section>`;
}

function renderReports() {
  const report = state.data.reports || { categories: [] };
  const rows = (state.data.transactions || []).map(row => `<tr><td>${escapeHtml(row.transaction_date)}</td><td>${escapeHtml(row.description)}</td><td>${escapeHtml(row.category)}</td>
    <td>${escapeHtml(row.kind)}</td><td class="amount">${rupiah(row.amount)}</td></tr>`).join('');
  const categories = (report.categories || []).map(row => `<tr><td>${escapeHtml(row.kind)}</td><td>${escapeHtml(row.category)}</td><td>${row.count}</td><td class="amount">${rupiah(row.total)}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">LAPORAN KEUANGAN</p><h1>Laporan kas</h1><p>Deposit refundable yang masih ditahan tidak dihitung sebagai pendapatan.</p></div><button class="secondary" data-action="print">Cetak / Simpan PDF</button></div>
    <section class="panel"><form id="report-filter" class="inline-form">${input('from','Dari','date',`value="${state.filters.from}"`)}${input('to','Sampai','date',`value="${state.filters.to}"`)}<button class="primary">Terapkan periode</button></form>
      <div class="summary-row"><div><span>Total masuk</span><b class="positive">${rupiah(report.incoming)}</b></div><div><span>Total keluar</span><b class="negative">${rupiah(report.outgoing)}</b></div><div><span>Selisih</span><b>${rupiah(report.net)}</b></div></div>
      <h2>Ringkasan kategori</h2>${table(['Jenis','Kategori','Transaksi','Total'], categories)}
      <h2 class="subheading">Rincian transaksi</h2>${table(['Tanggal','Keterangan','Kategori','Jenis','Nominal'], rows)}</section>`;
}

function renderRates() {
  const rates = state.data.rates || [];
  const rows = rates.map(row => `<tr><td>${escapeHtml(row.room_type)}</td><td class="amount">${rupiah(row.nightly_rate)}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">INVENTARIS KAMAR</p><h1>Tarif kamar</h1><p>Tarif ini digunakan untuk menghitung nilai reservasi per malam.</p></div></div>
    <section class="panel"><h2>Tambah atau ubah tarif</h2><form id="rate-form" class="form-grid">
      ${input('room_type','Tipe kamar','text','required maxlength="60"')}${input('nightly_rate','Tarif per malam (Rp)','number','min="1" step="1" required')}
      <button class="primary align-end">Simpan tarif</button></form>${table(['Tipe kamar','Tarif / malam'], rows)}</section>`;
}

function renderActivity() {
  const rows = (state.data.activity || []).map(row => `<tr><td>${new Date(row.created_at).toLocaleString('id-ID')}</td><td>${escapeHtml(row.display_name || row.username)}</td><td>${escapeHtml(row.action)}</td></tr>`).join('');
  return `<div class="page-heading"><div><p class="eyebrow">AUDIT TRAIL</p><h1>Log aktivitas</h1><p>Riwayat tindakan penting pada aplikasi.</p></div></div>
    <section class="panel">${table(['Waktu','Pengguna','Aktivitas'], rows)}</section>`;
}

function renderBackup() {
  return `<div class="page-heading"><div><p class="eyebrow">KEAMANAN DATA</p><h1>Cadangan data</h1><p>Unduh salinan data operasional dalam format JSON.</p></div></div>
    <section class="panel backup-panel"><div class="brand-mark">PY</div><h2>Cadangkan buku kas Puri Yaksa</h2>
      <p>File cadangan berisi data pengguna, transaksi, reservasi, shift, absensi, pengeluaran, dan log. Simpan file dengan aman karena memuat data operasional.</p>
      <button class="primary" data-action="backup">Unduh cadangan JSON</button></section>`;
}

function render() {
  if (!state.user) return renderLogin();
  const renderers = {
    dashboard: renderDashboard, transactions: renderTransactions, expenses: renderExpenses,
    reservations: renderReservations, deposits: renderDeposits, shifts: renderShifts,
    staff: renderStaff, payroll: renderPayroll, reports: renderReports,
    rates: renderRates, activity: renderActivity, backup: renderBackup
  };
  const title = pages.find(([key]) => key === state.page)?.[1] || 'Ringkasan';
  root.innerHTML = `<div class="app-shell"><aside class="sidebar"><div class="sidebar-brand"><div class="brand-mark">PY</div><div><b>PURI YAKSA</b><small>HOTEL CASHBOOK</small></div></div>
      <p class="nav-caption">MENU UTAMA</p><nav>${navLinks(state.user.role)}</nav>
      <div class="sidebar-bottom"><div class="user-avatar">${escapeHtml(state.user.display_name.slice(0, 1).toUpperCase())}</div><div class="user-info"><b>${escapeHtml(state.user.display_name)}</b><small>${escapeHtml(state.user.role_label)}</small></div>
      <button class="logout" data-action="logout" aria-label="Keluar">↗</button></div></aside>
    <main class="main-area"><header class="topbar"><span>${escapeHtml(title)}</span><span class="secure-label"><i></i> Data tersimpan di server lokal</span></header>
      ${state.message ? `<div class="notice ${state.error ? 'error' : ''}">${escapeHtml(state.message)}</div>` : ''}
      <div class="page-content">${(renderers[state.page] || renderDashboard)()}</div></main></div>`;
  setupSignatureCanvas();
}

function setupSignatureCanvas() {
  const canvas = document.getElementById('signature');
  if (!canvas) return;
  const context = canvas.getContext('2d');
  context.strokeStyle = '#174d3b';
  context.lineWidth = 2.5;
  context.lineCap = 'round';
  context.lineJoin = 'round';
  canvas.dataset.drawn = 'false';
  canvas.addEventListener('pointerdown', event => {
    canvas.setPointerCapture(event.pointerId);
    const rect = canvas.getBoundingClientRect();
    const x = (event.clientX - rect.left) * canvas.width / rect.width;
    const y = (event.clientY - rect.top) * canvas.height / rect.height;
    context.beginPath();
    context.arc(x, y, 1.5, 0, Math.PI * 2);
    context.fill();
    context.beginPath();
    context.moveTo(x, y);
    canvas.dataset.drawn = 'true';
  });
  canvas.addEventListener('pointermove', event => {
    if (!canvas.hasPointerCapture(event.pointerId)) return;
    const rect = canvas.getBoundingClientRect();
    context.lineTo((event.clientX - rect.left) * canvas.width / rect.width, (event.clientY - rect.top) * canvas.height / rect.height);
    context.stroke();
  });
}

root.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.target;
  const values = Object.fromEntries(new FormData(form));
  try {
    if (form.id === 'login-form') {
      state.user = await api('/api/login', { method: 'POST', body: JSON.stringify(values) });
      state.page = 'dashboard';
      setMessage('');
      await loadPage();
      return;
    }
    if (form.id === 'transaction-filter' || form.id === 'report-filter') {
      state.filters = { from: values.from, to: values.to };
    } else if (form.id === 'payroll-filter') {
      state.payrollMonth = values.month;
    } else if (form.id === 'payroll-rate-form') {
      await api('/api/payroll/rate', { method: 'PUT', body: JSON.stringify({ daily_rate: Number(values.daily_rate) }) });
    } else if (form.id === 'transaction-form') {
      values.amount = Number(values.amount);
      await api('/api/transactions', { method: 'POST', body: JSON.stringify(values) });
    } else if (form.id === 'expense-form') {
      values.amount = Number(values.amount);
      await api('/api/expenses', { method: 'POST', body: JSON.stringify(values) });
    } else if (form.id === 'reservation-form') {
      await api('/api/reservations', { method: 'POST', body: JSON.stringify(values) });
    } else if (form.id === 'deposit-form') {
      values.amount = Number(values.amount);
      values.reservation_id = Number(values.reservation_id);
      await api('/api/deposits', { method: 'POST', body: JSON.stringify(values) });
    } else if (form.id === 'staff-form') {
      await api('/api/staff', { method: 'POST', body: JSON.stringify(values) });
    } else if (form.id === 'schedule-form') {
      await api('/api/schedules', { method: 'PUT', body: JSON.stringify(values) });
    } else if (form.id === 'rate-form') {
      values.nightly_rate = Number(values.nightly_rate);
      await api('/api/room-rates', { method: 'PUT', body: JSON.stringify(values) });
    }
    setMessage('Perubahan berhasil disimpan.');
    await loadPage();
  } catch (error) {
    setMessage(error.message, true);
    render();
  }
});

root.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.dataset.page) {
    state.page = button.dataset.page;
    setMessage('');
    await loadPage().catch(error => { setMessage(error.message, true); render(); });
    return;
  }
  const { action, id } = button.dataset;
  if (!action) return;
  try {
    if (action === 'logout') {
      await api('/api/logout', { method: 'POST' });
      state.user = null;
      state.page = 'dashboard';
      setMessage('');
      render();
      return;
    }
    if (action === 'start-shift') {
      await api('/api/shifts/start', { method: 'POST', body: JSON.stringify({ shift_type: button.dataset.shift }) });
    } else if (action === 'end-shift') {
      const handover_notes = window.prompt('Catatan handover untuk shift berikutnya:', '');
      if (handover_notes === null) return;
      await api('/api/shifts/end', { method: 'POST', body: JSON.stringify({ handover_notes }) });
    } else if (action === 'checkin') {
      const canvas = document.getElementById('signature');
      if (!canvas || canvas.dataset.drawn !== 'true') throw new Error('Bubuhkan tanda tangan sebelum check-in.');
      await api('/api/attendance/checkin', { method: 'POST', body: JSON.stringify({ signature: canvas.toDataURL('image/png') }) });
    } else if (action === 'checkout') {
      await api('/api/attendance/checkout', { method: 'POST', body: '{}' });
    } else if (action === 'clear-signature') {
      const canvas = document.getElementById('signature');
      canvas?.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);
      if (canvas) canvas.dataset.drawn = 'false';
      return;
    } else if (action === 'expense-approve' || action === 'expense-reject') {
      const decision = action === 'expense-approve' ? 'approve' : 'reject';
      const reason = decision === 'reject' ? window.prompt('Alasan penolakan wajib diisi:') : '';
      if (decision === 'reject' && reason === null) return;
      await api(`/api/expenses/${id}`, { method: 'PATCH', body: JSON.stringify({ decision, reason }) });
    } else if (action === 'reservation-status') {
      if (button.dataset.status === 'Dibatalkan' && !window.confirm('Batalkan reservasi? Kas akan dikoreksi dan deposit ditahan dikembalikan.')) return;
      await api(`/api/reservations/${id}`, { method: 'PATCH', body: JSON.stringify({ status: button.dataset.status }) });
    } else if (action === 'deposit-refund' || action === 'deposit-forfeit') {
      const actionName = action === 'deposit-refund' ? 'refund' : 'forfeit';
      if (!window.confirm(actionName === 'refund' ? 'Konfirmasi refund deposit ini?' : 'Deposit akan masuk sebagai kas masuk. Lanjutkan?')) return;
      await api(`/api/deposits/${id}`, { method: 'PATCH', body: JSON.stringify({ action: actionName }) });
    } else if (action === 'staff-toggle') {
      await api(`/api/staff/${encodeURIComponent(button.dataset.user)}`, {
        method: 'PATCH', body: JSON.stringify({ active: button.dataset.active === 'true' })
      });
    } else if (action === 'delete-transaction') {
      if (!window.confirm('Hapus transaksi manual ini?')) return;
      await api(`/api/transactions/${id}`, { method: 'DELETE' });
    } else if (action === 'print') {
      window.print();
      return;
    } else if (action === 'backup') {
      const data = await api('/api/backup');
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = `cadangan-puri-yaksa-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      URL.revokeObjectURL(url);
      setMessage('Cadangan berhasil diunduh.');
      render();
      return;
    }
    setMessage('Perubahan berhasil disimpan.');
    await loadPage();
  } catch (error) {
    setMessage(error.message, true);
    render();
  }
});

root.addEventListener('change', async event => {
  if (event.target.name === 'month' && state.page === 'payroll') {
    state.payrollMonth = event.target.value;
  }
});

async function boot() {
  render();
  try {
    state.user = await api('/api/me');
    await loadPage();
  } catch (error) {
    if (error.status !== 401) {
      setMessage(error.message, true);
      render();
    }
  }
}

boot();
