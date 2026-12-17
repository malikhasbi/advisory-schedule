# Advisory — Penjadwalan Bimbingan Tugas Akhir

Aplikasi demonstrasi untuk pengajuan jadwal konsultasi bab Tugas Akhir, persetujuan dosen, dan catatan revisi. Implementasi mengikuti topik nomor 7 pada Panduan UAS Cloud Computing & Containerization.

## 1. Teknologi

- Python 3.12, Flask, Gunicorn
- SQLite dengan Docker Named Volume `advisory-schedule-data`
- HTML, CSS, Vanilla JavaScript
- Nginx 1.27.3 sebagai Reverse Proxy dan Round Robin Load Balancer
- Docker Compose dan Custom Bridge Network `app-net`
- Grafana k6 untuk stress/load test
- Jenkins Declarative Pipeline empat stage

## 2. Dataset dan penyimpanan

Panduan UAS hanya menentukan nama volume `advisory-schedule-data`; tidak ada file dataset mahasiswa/dosen/jadwal yang disediakan. Karena itu aplikasi membuat database operasional SQLite di dalam volume tersebut. Akun demonstrasi berasal dari konfigurasi `.env`, bukan data akademik asli. Tidak ada data pengajuan simulasi yang di-seed secara otomatis.

Database menggunakan satu berkas SQLite bersama di volume lokal Docker. SQLite WAL dan busy timeout dipakai untuk membantu konkurensi pada satu host Docker. Ini cocok untuk demonstrasi UAS berskala kecil, bukan pengganti database server untuk sistem produksi multi-host atau beban tulis tinggi.

## 3. Struktur direktori

```text
backend/       Flask REST API, autentikasi, database, Dockerfile
frontend/      HTML, CSS, Vanilla JS
nginx/         Reverse proxy dan Dockerfile frontend
 tests/        Pengujian API dan skrip Grafana k6
docker-compose.yml
Jenkinsfile
.env.example
```

## 4. Konfigurasi dan menjalankan aplikasi

Prasyarat: Docker Engine/Desktop dan Docker Compose v2.

1. Salin `.env.example` menjadi `.env`.
2. Ganti `SECRET_KEY`, `STUDENT_PASSWORD`, dan `LECTURER_PASSWORD` dengan nilai rahasia milik tim. Jangan commit `.env`.
3. Jalankan:

```bash
docker compose up -d --build
```

4. Buka `http://localhost:8080` (atau port `APP_PORT` di `.env`).
5. Lihat status layanan:

```bash
docker compose ps
docker compose logs -f backend nginx
```

### Akun demonstrasi default dari `.env.example`

- Mahasiswa: `student@example.test` / `StudentDemo123!`
- Dosen: `lecturer@example.test` / `LecturerDemo123!`

Akun ini hanya untuk demonstrasi lokal. Ganti sebelum dipakai di jaringan yang dapat diakses orang lain. Nama, NIM, dan email mahasiswa diambil dari environment saat login; identitas tersebut tidak dapat ditimpa melalui payload pengajuan.

## 5. Endpoint API

Semua endpoint menggunakan JSON dan diakses melalui host Nginx.

| Method | Endpoint | Hak akses | Fungsi |
|---|---|---|---|
| POST | `/login` | Publik | Membuat session |
| POST | `/logout` | Login | Menghapus session |
| GET | `/me` | Login | Identitas pengguna |
| GET | `/health` | Publik/internal | Health check dan Container ID |
| GET | `/appointments` | Mahasiswa/dosen | Mahasiswa melihat miliknya; dosen melihat semua |
| POST | `/appointments` | Mahasiswa | Membuat pengajuan |
| PUT | `/appointments/{id}/feedback` | Dosen | `approved` atau `revision_requested` dan catatan |
| DELETE | `/appointments/{id}` | Mahasiswa pemilik | Hapus hanya saat `pending` |

### Contoh POST `/appointments`

```json
{
  "supervisor_name": "Dr. Nama Dosen, S.T., M.T.",
  "chapter": "Bab 1",
  "requested_date": "2027-01-15",
  "requested_time": "10:30",
  "draft_url": "https://drive.google.com/file/d/example",
  "notes": "Konsultasi rumusan masalah"
}
```

Identitas mahasiswa tidak diterima dari body request; backend mengambil nama, NIM, dan email dari session akun mahasiswa.

### Contoh PUT `/appointments/1/feedback`

```json
{
  "decision": "revision_requested",
  "feedback": "Perjelas rumusan masalah dan tambahkan referensi."
}
```

Untuk persetujuan gunakan `decision: "approved"`. Catatan boleh kosong pada persetujuan, tetapi wajib untuk permintaan revisi.

### Status HTTP utama

- `200`: berhasil mengambil/memperbarui/menghapus data.
- `201`: pengajuan berhasil dibuat.
- `400`: JSON atau input tidak valid.
- `401`: belum login/kredensial salah.
- `403`: peran atau kepemilikan tidak berhak.
- `404`: pengajuan/endpoint tidak ditemukan.
- `409`: pengajuan sudah direspons sehingga tidak dapat dihapus.
- `503`: database tidak tersedia.

## 6. Aturan status dan hak akses

- `pending`: menunggu respons dosen.
- `approved`: jadwal disetujui.
- `revision_requested`: dosen meminta revisi.
- Mahasiswa hanya melihat pengajuan miliknya.
- Dosen dapat melihat seluruh pengajuan dan memberikan respons.
- Mahasiswa hanya dapat menghapus pengajuan miliknya yang masih `pending`.
- Setiap respons dosen dicatat pada tabel `feedback_history`.

## 7. Arsitektur Docker

- Nginx menerbitkan port host `APP_PORT` (default 8080).
- Nginx dan replika backend terhubung melalui `app-net`.
- Backend tidak menerbitkan port host.
- Nginx memakai DNS Docker (`127.0.0.11`) dan upstream Round Robin dengan resolusi ulang DNS untuk mengenali replika service `backend`.
- Seluruh replika backend memasang Named Volume `advisory-schedule-data` pada `/var/lib/advisory/data`.
- Header `X-Handled-By` dan properti `container_id` pada `/health` menunjukkan identitas backend.

Scale dua replika:

```bash
docker compose up -d --build --scale backend=2
```

Scale tiga replika:

```bash
docker compose up -d --scale backend=3
```

Periksa distribusi:

```bash
for i in $(seq 1 12); do curl -sSI http://localhost:8080/health | grep -i X-Handled-By; done
```

## 8. Persistensi data

Uji penghapusan kontainer backend tanpa menghapus volume:

```bash
docker compose ps
# Catat ID salah satu kontainer backend
docker rm -f <container_id>
docker compose up -d --scale backend=2
```

Login kembali dan periksa data pengajuan. Jangan menjalankan `docker compose down -v` jika ingin mempertahankan data, karena opsi `-v` menghapus named volume proyek.

## 9. Pengujian API

Pengujian otomatis menggunakan Python unittest:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cd ../tests
python -m unittest -v
```

Pengujian mencakup autentikasi, POST/GET, validasi URL, feedback dosen, riwayat respons, pembatasan penghapusan, 404, dan pembatasan role.

## 10. Stress test Grafana k6

Setelah aplikasi berjalan dan akun mahasiswa diatur di `.env`:

```bash
docker run --rm --network advisory-schedule_app-net \
  -e BASE_URL=http://nginx \
  -e STUDENT_EMAIL="student@example.test" \
  -e STUDENT_PASSWORD="StudentDemo123!" \
  -v "${PWD}/tests:/scripts:ro" \
  grafana/k6 run /scripts/stress_test.js
```

Skrip melakukan ramp-up 10, 30, lalu 50 VU, kemudian ramp-down. Metrik yang diperiksa adalah throughput (k6 `http_reqs`), p(95) latency, dan error rate (`http_req_failed`). Threshold mengikuti panduan UAS: p(95) < 300 ms dan error rate < 1%. Hasil aktual harus diambil dari eksekusi pada mesin pengujian; angka benchmark tidak disediakan di muka.

Untuk perbandingan yang sahih, jalankan skrip dengan durasi dan kondisi host yang sama pada satu replika, dua replika, dan tiga replika. Catat RPS, p(95), error rate, jumlah VU, serta penggunaan CPU/RAM.

## 11. Jenkins CI/CD

Jenkinsfile memiliki empat stage sesuai panduan: Checkout SCM, Syntax & Integrity Test, Build & Scale Deploy, dan Health Check Verification.

Konfigurasi Jenkins yang diperlukan di luar repository:

1. Jenkins agent harus memiliki Docker CLI dan akses ke Docker Engine yang akan menjalankan stack.
2. Konfigurasikan GitHub repository dan webhook ke Jenkins menggunakan plugin/integrasi GitHub yang tersedia.
3. Atur job untuk branch utama dan pemicu webhook push. PAT disimpan di Jenkins Credentials, bukan di Jenkinsfile.
4. Sediakan `.env` pada mesin/agent deployment secara aman; jangan commit file tersebut.
5. Pastikan `APP_PORT` dan variabel akun tersedia pada environment job/deployment.

Jenkinsfile memvalidasi Python, Compose, dan unit test sebelum build/deploy. Webhook harus dikonfigurasi pada Jenkins job; blok `triggers` sengaja tidak memuat token rahasia.

## 12. Catatan batasan

- Akun dan identitas demo bukan data resmi kampus.
- Belum ada dataset asli yang disertakan pada materi yang diterima.
- SQLite dengan volume lokal ditujukan untuk demonstrasi single-host dan beban tulis terbatas. Untuk produksi atau multi-host, gunakan database server terpisah dengan mekanisme backup dan kontrol akses.
- Link draf hanya divalidasi sebagai URL HTTP/HTTPS; aplikasi tidak memverifikasi izin akses pada layanan penyimpanan eksternal.
- Login demo memakai session cookie Flask. Terapkan HTTPS dan `COOKIE_SECURE=true` saat deployment melalui HTTPS.
- Konflik jadwal antar mahasiswa belum dicegah karena panduan topik ini tidak menetapkan mekanisme kalender atau aturan eksklusivitas slot dosen.

Webhook CI/CD test - 17 December 2026
