# Hotel Puri Yaksa — Buku Kas & Operasional

Aplikasi web orisinal untuk mendukung pencatatan kas dan proses operasional hotel. Implementasinya menggunakan Flask, SQLite, HTML, CSS, dan JavaScript tanpa menyalin kode dari repository lain.

## Menjalankan di Windows

1. Buka folder proyek di VS Code.
2. Buka terminal PowerShell dan jalankan:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python app.py
   ```

3. Buka `http://127.0.0.1:5000` di browser. Jangan buka `index.html` langsung; aplikasi memerlukan server Flask.

Jika PowerShell memblokir aktivasi virtual environment, jalankan `python -m pip install -r requirements.txt` tanpa aktivasi, lalu `python app.py`.

## Akun demo

| Peran | Nama pengguna | Kata sandi |
|---|---|---|
| Manager | `admin` | `admin123` |
| Front Office | `kasir` | `kasir123` |

Ganti kredensial demo sebelum dipakai di luar komputer lokal.

## Modul

- Ringkasan saldo, arus kas bulanan, kamar terisi, pengeluaran menunggu persetujuan, dan deposit jatuh tempo.
- Buku kas, kategori, filter tanggal, dan laporan cetak.
- Pengeluaran operasional: nominal sampai Rp500.000 disetujui otomatis; nilai lebih besar memerlukan persetujuan Manager.
- Reservasi walk-in/OTA, invoice, perhitungan tarif per malam, dan pemeriksaan bentrok kamar.
- Deposit refundable; deposit ditahan tidak dihitung sebagai pendapatan dan deposit hangus dicatat ke kas.
- Shift, handover, absensi dengan tanda tangan digital, pengelolaan staff, dan jadwal mingguan.
- Rekap estimasi gaji berbasis absensi dan tarif harian.
- Tarif kamar, audit aktivitas, dan unduhan cadangan JSON.

Data aplikasi disimpan di `instance/puri_yaksa.db`. File database lokal tidak dimasukkan ke Git.

## Pengujian

```powershell
python -m unittest discover -s tests -v
```

## Catatan penggunaan

Ini adalah MVP lokal untuk demonstrasi, bukan sistem produksi. Login demo belum memiliki rate limiting, integrasi OTA dan pembayaran belum tersedia, cetak laporan memakai fitur print browser, dan tarif serta data staff perlu diverifikasi oleh Manager. Untuk deployment, set `PURIAKSA_SECRET_KEY` ke nilai rahasia acak dan aktifkan HTTPS serta cookie secure.

Dokumen simulasi Sprint dan asesmen tersedia di folder [docs](docs).
