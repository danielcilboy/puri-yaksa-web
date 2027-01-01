# Hotel Puri Yaksa — Buku Kas & Operasional

## Laporan Proyek

### Ringkasan

**Puri Yaksa Hotel Cashbook** adalah aplikasi web MVP untuk mendukung pencatatan keuangan dan proses operasional harian hotel. Sistem menyediakan antarmuka untuk Manager dan Front Office, menyimpan data operasional di SQLite lokal, serta menyediakan API JSON dari Flask.

Aplikasi ini dibuat untuk demonstrasi dan simulasi pengembangan perangkat lunak. Implementasinya merupakan kode orisinal untuk Hotel Puri Yaksa, menggunakan Flask, SQLite, HTML, CSS, dan JavaScript.

### Latar belakang

Pencatatan transaksi, reservasi, dan serah-terima shift secara terpisah menyulitkan tim untuk mengetahui saldo kas dan status operasional terkini. Aplikasi ini menggabungkan pencatatan tersebut dalam satu MVP: transaksi kas dapat ditelusuri, pengeluaran bernilai besar memerlukan persetujuan, sedangkan reservasi dan pengeluaran yang disetujui terhubung ke buku kas.

### Tujuan

- Mencatat kas masuk dan keluar dengan kategori, tanggal, keterangan, serta nominal.
- Menyediakan ringkasan saldo dan laporan transaksi per periode.
- Mendukung alur kerja Front Office dan Manager berdasarkan peran pengguna.
- Mencatat proses pengeluaran, reservasi, deposit, shift, dan absensi.
- Menyediakan audit aktivitas serta ekspor cadangan data operasional.
- Menjadi MVP lokal yang dapat didemonstrasikan dan diuji.

## Pengguna dan hak akses

| Peran di aplikasi | Tanggung jawab utama |
|---|---|
| **Manager** (`Admin`) | Memantau ringkasan, menyetujui/menolak pengeluaran, mengelola akun staff dan jadwal, mengatur tarif, melihat audit log dan payroll, mencadangkan data. |
| **Front Office** (`Kasir`) | Mencatat transaksi dan pengeluaran, membuat reservasi serta deposit, memulai/mengakhiri shift, dan melakukan absensi. |

Endpoint API yang dilindungi mengembalikan `401` jika pengguna belum login dan `403` jika perannya tidak diizinkan.

## Ruang lingkup dan modul

| Modul | Kemampuan MVP |
|---|---|
| Ringkasan | Saldo keseluruhan, selisih kas bulan berjalan, jumlah pengeluaran menunggu persetujuan, kamar yang sedang terisi, shift aktif, dan deposit yang segera jatuh tempo. |
| Buku kas | Mencatat kas masuk/keluar, melihat transaksi terfilter tanggal, dan menghapus transaksi manual oleh Manager. |
| Kategori | Melihat kategori transaksi; Manager dapat menambah kategori unik. |
| Pengeluaran | Mengajukan biaya operasional, melihat status dan alasan keputusan, serta menyetujui/menolak pengajuan sebagai Manager. |
| Reservasi | Mencatat walk-in atau OTA, membuat nomor invoice, menghitung total tarif berdasarkan malam, mengubah status, dan menolak bentrok kamar pada tanggal yang sama. |
| Deposit | Mengaitkan deposit dengan reservasi, mengembalikan deposit atau menghanguskannya. Deposit yang masih ditahan tidak masuk ke laporan kas. |
| Shift & handover | Membuka/menutup shift Front Office serta menyimpan catatan serah-terima. |
| Absensi | Check-in dengan tanda tangan digital pada canvas dan check-out harian. |
| Staff & jadwal | Manager dapat menambah/nonaktifkan akun Front Office dan mengatur jadwal harian untuk rentang mingguan. |
| Penggajian | Mengubah tarif harian dan melihat estimasi gaji berdasarkan jumlah hari absensi per bulan. |
| Laporan | Rekap kas masuk/keluar per periode, rincian kategori, dan cetak melalui dialog print browser. |
| Tarif kamar | Manager dapat mengatur tarif malam per tipe kamar; dipakai saat membuat reservasi. |
| Log aktivitas | Manager dapat melihat waktu, pengguna, dan aksi yang dicatat aplikasi. |
| Cadangan | Manager dapat mengunduh representasi JSON data operasional. Hash kata sandi tidak disertakan. |

## Aturan bisnis utama

1. Nominal transaksi dan pengeluaran harus berupa bilangan bulat positif.
2. Pengeluaran **sampai dengan Rp500.000** berstatus disetujui otomatis dan dicatat sebagai kas keluar.
3. Pengeluaran **di atas Rp500.000** berstatus menunggu dan baru dicatat sebagai kas keluar setelah disetujui Manager.
4. Pengajuan yang telah diproses tidak dapat disetujui kembali.
5. Nilai reservasi adalah tarif kamar per malam dikalikan jumlah malam.
6. Reservasi pada nomor kamar yang sama tidak dapat bertumpang-tindih, kecuali reservasi sebelumnya dibatalkan.
7. Pembuatan reservasi dicatat sebagai pemasukan kas di tanggal check-in. Pembatalan menghasilkan koreksi kas keluar; deposit yang masih ditahan untuk reservasi tersebut dikembalikan.
8. Deposit refundable yang berstatus ditahan bukan pendapatan hotel. Deposit berstatus hangus dicatat sebagai kas masuk.
9. Satu akun hanya dapat memiliki satu shift aktif dan satu absensi per tanggal.
10. Estimasi payroll dihitung sebagai jumlah absensi pada bulan terpilih dikali tarif harian. Ini bukan modul penggajian atau pembayaran gaji penuh.

## Arsitektur aplikasi

```text
Browser
  ├── index.html — dokumen dan pemuatan aset
  ├── style.css  — tampilan responsif dan print
  └── app.js     — UI, navigasi, form, dan pemanggilan API
          │ HTTP/JSON, session cookie
          ▼
Flask (app.py)
  ├── Routes /api/* — validasi request, autentikasi sesi, pemeriksaan peran
  ├── Aturan bisnis — transaksi, approval, reservasi, deposit, shift, laporan
  └── SQLite — penyimpanan lokal dan relasi antardata
```

Server merender file statis aplikasi dan melayani API pada origin yang sama. API memakai JSON; autentikasi browser menggunakan session cookie `HttpOnly` dan `SameSite=Lax`. Koneksi database dibuka sesuai konteks request, memakai parameter query untuk nilai dari pengguna, dan mengaktifkan foreign key SQLite.

## Teknologi

| Teknologi | Penggunaan |
|---|---|
| Python 3 | Runtime backend |
| Flask 3.x | HTTP server, route API, dan session |
| SQLite | Database lokal tanpa layanan database terpisah |
| HTML, CSS, JavaScript | Antarmuka browser |
| `unittest` dan Flask test client | Pengujian API dan alur bisnis |
| Werkzeug | Hash dan pemeriksaan kata sandi |

### Struktur proyek

```text
.
├── app.py                       # Aplikasi Flask, endpoint, dan inisialisasi database
├── app.js                       # UI browser dan integrasi API
├── index.html                   # Dokumen utama
├── style.css                    # Tampilan responsif dan cetak
├── requirements.txt             # Dependensi Python
├── tests/
│   └── test_app.py              # Pengujian API dan aturan bisnis
├── instance/
│   └── puri_yaksa.db            # Database runtime; diabaikan Git
└── docs/
    ├── BACKLOG_ASSESMEN.md
    ├── BLOCKER_RETROSPECTIVE.md
    ├── BURNDOWN_TRACKER.csv
    ├── ISSUE_IMPORT.csv
    ├── SPRINT_DEMO_CHECKLIST.md
    └── SPRINT_EXECUTION.md
```

## Model data

| Tabel | Isi |
|---|---|
| `users` | Nama pengguna, hash kata sandi, peran, nama tampilan, shift utama, dan status aktif. |
| `categories` | Kategori transaksi. |
| `transactions` | Kas masuk/keluar, tanggal, kategori, nominal, sumber otomatis, staff pembuat, dan shift. |
| `expenses` | Pengajuan pengeluaran, status keputusan, alasan, dan reviewer. |
| `reservations` | Invoice, tamu, sumber, kamar, tipe kamar, tanggal inap, tarif, total, dan status. |
| `deposits` | Deposit yang terkait dengan reservasi dan status penyelesaiannya. |
| `shifts` | Shift Front Office, waktu mulai/selesai, dan catatan handover. |
| `attendance` | Check-in/out harian dan data tanda tangan digital. |
| `shift_schedules` | Jadwal per staff per tanggal. |
| `room_rates` | Tarif per tipe kamar. |
| `payroll_settings` | Tarif harian untuk estimasi payroll. |
| `activity_log` | Catatan aksi pengguna. |

Saat aplikasi dimulai, tabel atau kolom yang diperlukan dibuat/dilengkapi tanpa menghapus database yang sudah ada. Database runtime ada di `instance/puri_yaksa.db` dan file database diabaikan oleh Git.

## Daftar API

API berada di bawah prefix `/api`. Endpoint selain login dan pemeriksaan sesi memerlukan login.

| Method | Endpoint | Akses | Fungsi |
|---|---|---|---|
| `POST` | `/api/login` | Publik | Membuat sesi login. |
| `POST` | `/api/logout` | Login | Mengakhiri sesi. |
| `GET` | `/api/me` | Publik | Mengembalikan pengguna sesi aktif atau `null`. |
| `GET` | `/api/dashboard` | Login | Ringkasan operasional dan keuangan. |
| `GET`, `POST` | `/api/transactions` | Login / FO & Manager | Daftar transaksi dan pencatatan kas. |
| `DELETE` | `/api/transactions/<id>` | Manager | Menghapus transaksi manual. |
| `GET`, `POST` | `/api/categories` | Login / Manager | Daftar kategori dan tambah kategori. |
| `GET`, `POST` | `/api/expenses` | Login / FO & Manager | Daftar pengeluaran dan pengajuan baru. |
| `PATCH` | `/api/expenses/<id>` | Manager | Menyetujui atau menolak pengajuan. |
| `GET`, `POST` | `/api/reservations` | Login / FO & Manager | Daftar reservasi dan membuat reservasi. |
| `PATCH` | `/api/reservations/<id>` | FO & Manager | Mengubah status reservasi. |
| `GET`, `POST` | `/api/deposits` | Login / FO & Manager | Daftar dan membuat deposit. |
| `PATCH` | `/api/deposits/<id>` | Manager | Refund atau menghanguskan deposit. |
| `GET` | `/api/shifts` | Login | Riwayat shift dan handover. |
| `POST` | `/api/shifts/start`, `/api/shifts/end` | FO & Manager | Memulai dan mengakhiri shift. |
| `GET` | `/api/attendance` | Login | Daftar absensi. |
| `POST` | `/api/attendance/checkin`, `/api/attendance/checkout` | FO & Manager | Check-in bertanda tangan dan check-out. |
| `GET`, `POST` | `/api/staff` | Manager | Daftar dan tambah staff. |
| `PATCH` | `/api/staff/<username>` | Manager | Mengaktifkan atau menonaktifkan staff. |
| `GET`, `PUT` | `/api/schedules` | Manager | Daftar dan simpan jadwal. |
| `GET` | `/api/payroll` | Manager | Rekap estimasi bulanan. |
| `PUT` | `/api/payroll/rate` | Manager | Mengatur tarif harian. |
| `GET` | `/api/reports` | Login | Ringkasan transaksi untuk rentang tanggal. |
| `GET`, `PUT` | `/api/room-rates` | Login / Manager | Daftar dan atur tarif kamar. |
| `GET` | `/api/activity` | Manager | Daftar audit aktivitas. |
| `GET` | `/api/backup` | Manager | Mengekspor data operasional ke JSON. |

Parameter tanggal menggunakan format `YYYY-MM-DD`; parameter bulan menggunakan `YYYY-MM`.

## Menjalankan di Windows

Prasyarat: Python 3.10 atau lebih baru dan PowerShell.

1. Buka folder proyek melalui VS Code.
2. Buka terminal PowerShell pada folder proyek.
3. Buat dan aktifkan virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Pasang dependensi dan jalankan aplikasi:

   ```powershell
   python -m pip install -r requirements.txt
   python app.py
   ```

5. Buka `http://127.0.0.1:5000` pada browser.

Jangan membuka `index.html` sebagai file lokal: halaman membutuhkan API Flask. Jika PowerShell memblokir aktivasi virtual environment, jalankan `python -m pip install -r requirements.txt` dan `python app.py` tanpa aktivasi.

### Akun demonstrasi

| Peran | Pengguna | Kata sandi |
|---|---|---|
| Manager | `admin` | `admin123` |
| Front Office | `kasir` | `kasir123` |

Akun ini hanya untuk demo lokal. Ubah kata sandi dan jangan memakai kredensial demo untuk deployment.

## Pengujian

Jalankan semua tes dari root proyek:

```powershell
python -m unittest discover -s tests -v
```

`tests/test_app.py` membuat database sementara yang terpisah dari database aplikasi. Pengujian mencakup:

- Proteksi login dan batas akses Manager.
- Approval pengeluaran dan pencegahan pencatatan kas ganda setelah pengajuan diproses.
- Perhitungan invoice reservasi, bentrok tanggal/kamar, dan akuntansi deposit.
- Koreksi kas pada pembatalan reservasi.
- Siklus shift, absensi, dan filter laporan.
- Tidak menyertakan hash kata sandi pada cadangan.

## Simulasi Scrum

Dokumen pendamping untuk latihan Sprint 1 dan Sprint 2 tersedia di folder [`docs`](docs):

- [Backlog dan estimasi Story Points](docs/BACKLOG_ASSESMEN.md)
- [Rencana eksekusi sprint](docs/SPRINT_EXECUTION.md)
- [Template daftar isu](docs/ISSUE_IMPORT.csv)
- [Tracker Burndown](docs/BURNDOWN_TRACKER.csv)
- [Checklist Sprint Demo](docs/SPRINT_DEMO_CHECKLIST.md)
- [Catatan blocker dan retrospective](docs/BLOCKER_RETROSPECTIVE.md)

Dokumen tersebut adalah bahan simulasi; status, burndown, velocity, tautan commit, dan PR perlu diperbarui berdasarkan aktivitas tim yang benar-benar dilakukan pada GitHub Projects atau Jira.

## Batasan dan risiko

- Ini adalah **MVP lokal**, bukan sistem siap produksi. Server bawaan Flask ditujukan untuk development/demo.
- Akun demo memakai kata sandi yang diketahui publik; belum ada UI untuk mengubah kata sandi.
- Login belum memiliki rate limiting, kebijakan pemulihan akun, atau hardening deployment lengkap.
- Cookie `Secure` aktif hanya bila `PURIAKSA_COOKIE_SECURE=1`; produksi memerlukan HTTPS.
- Reservasi OTA hanya mencatat sumber kanal. Belum ada sinkronisasi langsung dengan Tiket.com atau Booking.com.
- Belum ada payment gateway, unggah bukti pengeluaran, PDF terformat khusus, notifikasi eksternal, atau proses pembayaran payroll.
- Estimasi gaji hanya menghitung jumlah hari absensi dikalikan tarif; tidak menghitung lembur, potongan, pajak, atau komponen payroll lain.
- Tanda tangan disimpan pada database lokal. Perlakukan cadangan dan database sebagai data operasional sensitif.
- Backup menyediakan unduhan data JSON, belum menyediakan fitur pemulihan/impor dari UI.
- SQLite sesuai untuk demonstrasi lokal, bukan rancangan multi-server atau beban produksi tinggi.
- Pastikan tanggal, tarif, akun, dan keputusan operasional diverifikasi sebelum dipakai untuk pencatatan nyata.

## Konfigurasi deployment

Untuk penggunaan di luar komputer lokal, sekurang-kurangnya:

1. Tetapkan secret session acak melalui environment variable `PURIAKSA_SECRET_KEY`; aplikasi membuat secret acak baru saat variabel ini tidak diatur, sehingga sesi tidak bertahan setelah restart.
2. Jalankan di belakang server WSGI yang sesuai, bukan server development Flask.
3. Gunakan HTTPS dan set `PURIAKSA_COOKIE_SECURE=1`.
4. Ganti akun demo dan tambahkan kebijakan autentikasi, backup, monitoring, serta pengujian keamanan.
5. Tentukan lokasi database dan prosedur backup yang persisten serta terlindungi.

