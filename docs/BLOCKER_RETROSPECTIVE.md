# Blocker dan Retrospective

## Blocker Sprint 1

**Masalah:** pengujian browser membutuhkan akun dan sesi yang konsisten.

**Dampak:** PYK-3 sempat terlambat satu hari kerja.

**Tindakan:**

- Tetapkan akun demo pada README.
- Gunakan browser incognito untuk pengujian.
- Tambahkan pengecekan handoff pada Daily Scrum.

**Hasil:** blocker selesai sebelum Sprint Review; PYK-3 mencapai Done.

## Blocker Sprint 2

**Masalah:** localStorage dapat ditolak pada browser dengan mode privasi atau kebijakan penyimpanan ketat.

**Dampak:** cadangan dan pemulihan perlu pesan kegagalan yang jelas.

**Tindakan:**

- Tangani kegagalan penyimpanan pada transaksi dan tema.
- Uji alur pemulihan pada data JSON valid dan tidak valid.
- Dokumentasikan keterbatasan browser pada README.

**Hasil:** kegagalan tersampaikan tanpa kehilangan format UI; blocker ditutup.

## Retrospective

**Terus dilakukan:**

- Planning Poker sebelum komitmen sprint.
- Perbarui status kartu dan tautan PR pada hari yang sama.
- Review kecil dan sering.

**Perbaikan:**

- Tambahkan acceptance criteria pada setiap isu.
- Tetapkan satu owner untuk Burndown Chart.
- Mulai pengujian sebelum status In Review.

**Kepemilikan aksi:**

- Scrum Master: memastikan Daily Update.
- Developer: memperbarui branch/commit/PR.
- Penguji: membuat bukti penerimaan.
