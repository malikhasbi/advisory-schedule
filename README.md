# Advisory — Penjadwalan Bimbingan Tugas Akhir

Aplikasi berbasis web untuk pengajuan jadwal konsultasi Tugas Akhir, pengelolaan persetujuan dosen, dan pencatatan umpan balik revisi. Proyek ini dikembangkan untuk memenuhi Tugas Besar UAS Cloud Computing & Containerization dengan topik nomor 7.

Aplikasi menggunakan arsitektur containerized dengan Docker Compose, Flask REST API, Nginx sebagai reverse proxy dan load balancer, SQLite sebagai penyimpanan data persisten, serta Jenkins untuk Continuous Integration dan Continuous Deployment (CI/CD).

---

## 1. Teknologi yang Digunakan

| Komponen | Teknologi |
|---|---|
| Backend | Python 3.12, Flask, Gunicorn |
| Frontend | HTML, CSS, Vanilla JavaScript |
| Reverse Proxy dan Load Balancer | Nginx 1.27.3 |
| Database | SQLite |
| Containerization | Docker dan Docker Compose |
| Network | Custom Bridge Network |
| Persistent Storage | Docker Named Volume |
| Load Testing | Grafana k6 |
| CI/CD | Jenkins Declarative Pipeline |
| Version Control | Git dan GitHub |

---

## 2. Deskripsi Aplikasi

Advisory merupakan aplikasi penjadwalan konsultasi Tugas Akhir antara mahasiswa dan dosen pembimbing.

Aplikasi menyediakan dua jenis pengguna:

### 2.1 Mahasiswa

Mahasiswa dapat:
- Login dan logout.
- Melihat profil akun.
- Membuat pengajuan jadwal bimbingan.
- Melihat daftar pengajuan milik sendiri.
- Melihat status pengajuan.
- Melihat riwayat umpan balik dari dosen.
- Menghapus pengajuan yang masih berstatus pending.

### 2.2 Dosen

Dosen dapat:
- Login dan logout.
- Melihat seluruh pengajuan mahasiswa.
- Melihat detail pengajuan.
- Menyetujui pengajuan bimbingan.
- Meminta mahasiswa melakukan revisi.
- Memberikan atau memperbarui umpan balik.
- Melihat riwayat umpan balik.

### 2.3 Status Pengajuan

| Status | Keterangan |
|---|---|
| `pending` | Pengajuan menunggu tanggapan dosen. |
| `approved` | Pengajuan telah disetujui dosen. |
| `revision_requested` | Pengajuan memerlukan revisi mahasiswa. |

Setiap perubahan keputusan dan umpan balik dosen dicatat dalam tabel `feedback_history`.

---

## 3. Struktur Direktori

```text
advisory-schedule/
│
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── nginx/
│   ├── nginx.conf
│   └── Dockerfile
│
├── tests/
│   ├── test_api.py
│   └── stress_test.js
│
├── docker-compose.yml
├── Jenkinsfile
├── .env.example
├── .gitignore
└── README.md
```

---

## 4. Dataset dan Penyimpanan

Panduan UAS tidak menyediakan dataset mahasiswa, dosen, maupun jadwal bimbingan. Oleh karena itu, aplikasi menggunakan database operasional SQLite yang dibuat secara otomatis ketika aplikasi dijalankan.

Data yang digunakan merupakan data demonstrasi dan bukan data akademik sebenarnya.

Database disimpan pada Docker Named Volume:

```text
advisory-schedule-data
```

Database memiliki tabel utama untuk:
- Pengguna.
- Pengajuan jadwal bimbingan.
- Riwayat umpan balik dosen.

SQLite menggunakan Write-Ahead Logging (WAL) dan busy timeout untuk membantu menangani akses bersamaan dari beberapa backend replica pada satu host Docker.

**Catatan:** Pendekatan SQLite dengan shared local volume digunakan untuk demonstrasi UAS pada satu host. Pendekatan ini bukan pengganti database server untuk deployment multi-host atau beban transaksi tulis yang tinggi.

---

## 5. Konfigurasi dan Menjalankan Aplikasi

### 5.1 Prasyarat

Pastikan perangkat telah memiliki:

- Docker Desktop atau Docker Engine.
- Docker Compose V2.
- Git.

### 5.2 Clone Repository

```bash
git clone https://github.com/malikhasbi/advisory-schedule.git
cd advisory-schedule
```

### 5.3 Konfigurasi Environment

Salin file konfigurasi contoh:

PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Sesuaikan konfigurasi di dalam `.env`:

```env
APP_PORT=8080
APP_TIMEZONE=Asia/Jakarta

SECRET_KEY=replace-with-a-long-random-secret

STUDENT_EMAIL=student@example.test
STUDENT_PASSWORD=replace-student-password
STUDENT_NAME=Mahasiswa Demo
STUDENT_NIM=1234567890

LECTURER_EMAIL=lecturer@example.test
LECTURER_PASSWORD=replace-lecturer-password
LECTURER_NAME=Dosen Demo
```

Gunakan secret key dan password yang kuat. File `.env` tidak boleh di-commit ke repository.

File `.env.example` hanya berisi konfigurasi contoh. Ganti seluruh nilai placeholder sebelum deployment.

### 5.4 Menjalankan Aplikasi

Jalankan:

```bash
docker compose up -d --build
```

Untuk menjalankan dua backend replica:

```bash
docker compose up -d --build --scale backend=2
```

Periksa status container:

```bash
docker compose ps
```

Akses aplikasi melalui browser:

```text
http://localhost:8080
```

Jika port diubah melalui `APP_PORT`, gunakan port yang sesuai.

### 5.5 Menghentikan Aplikasi

```bash
docker compose down
```

Perintah tersebut menghentikan dan menghapus container serta network yang dibuat Compose, tetapi tidak menghapus named volume.

Untuk menghapus volume beserta data secara permanen:

```bash
docker compose down -v
```

**Peringatan:** Jangan menggunakan `-v` jika data demonstrasi masih diperlukan.

---

## 6. REST API

Backend menyediakan REST API berbasis Flask.

Seluruh endpoint API diakses melalui Nginx.

### 6.1 Daftar Endpoint

| Method | Endpoint | Fungsi | Hak Akses |
|---|---|---|---|
| GET | `/health` | Memeriksa kesehatan backend dan database | Publik |
| POST | `/login` | Login pengguna | Publik |
| POST | `/logout` | Logout pengguna | Pengguna login |
| GET | `/me` | Melihat profil pengguna | Pengguna login |
| GET | `/appointments` | Melihat daftar pengajuan | Mahasiswa/Dosen |
| POST | `/appointments` | Membuat pengajuan bimbingan | Mahasiswa |
| PUT | `/appointments/{id}/feedback` | Memperbarui keputusan dan umpan balik | Dosen |
| PATCH | `/appointments/{id}/feedback` | Memperbarui sebagian keputusan atau umpan balik | Dosen |
| DELETE | `/appointments/{id}` | Menghapus pengajuan pending milik sendiri | Mahasiswa |

### 6.2 Pengajuan Jadwal

Endpoint:

```http
POST /appointments
```

Contoh request:

```json
{
  "supervisor_name": "Dosen Pembimbing",
  "chapter": "Bab 1",
  "requested_date": "2027-01-15",
  "requested_time": "09:00",
  "draft_url": "https://example.com/draft",
  "notes": "Pengajuan konsultasi Bab 1"
}
```

Pengajuan baru memiliki status awal:

```text
pending
```

### 6.3 Memberikan Keputusan Dosen

Endpoint:

```http
PUT /appointments/{id}/feedback
```

Contoh request:

```json
{
  "decision": "revision_requested",
  "feedback": "Mohon perbaiki bagian metodologi."
}
```

Keputusan yang diperbolehkan:

- `approved`
- `revision_requested`

Jika keputusan adalah `revision_requested`, umpan balik wajib diberikan.

### 6.4 Partial Update dengan PATCH

Endpoint:

```http
PATCH /appointments/{id}/feedback
```

PATCH memungkinkan dosen memperbarui sebagian atribut tanpa mengirim seluruh data.

Contoh memperbarui umpan balik saja:

```json
{
  "feedback": "Tambahkan referensi jurnal terbaru."
}
```

Contoh memperbarui keputusan saja:

```json
{
  "decision": "approved"
}
```

Atribut yang tidak dikirim akan mempertahankan nilai sebelumnya.

PATCH memiliki validasi:
- Body request tidak boleh kosong.
- Field yang tidak dikenal ditolak.
- Keputusan harus valid.
- Revisi wajib disertai umpan balik.
- Mahasiswa tidak memiliki izin mengakses endpoint ini.
- Pengajuan yang tidak ditemukan menghasilkan respons yang sesuai.
- Perubahan dicatat dalam `feedback_history`.

### 6.5 Health Check

Endpoint:

```http
GET /health
```

Contoh respons:

```json
{
  "container_id": "99590fddf03b",
  "database": "ok",
  "status": "ok"
}
```

`container_id` menunjukkan identitas container backend yang menangani request.

Header berikut juga digunakan untuk mengidentifikasi backend:

```http
X-Handled-By
```

---

## 7. Arsitektur Docker dan Load Balancing

Aplikasi menggunakan arsitektur multi-container dengan pemisahan fungsi frontend/reverse proxy, backend API, dan persistent storage.

### 7.1 Diagram Arsitektur

```text
                  USER / WEB BROWSER
                          |
                          |
                    HTTP Request
                          |
                          v
              +----------------------+
              |        NGINX         |
              | Reverse Proxy        |
              | Round Robin LB       |
              | Static Frontend      |
              +----------------------+
                          |
                  Custom Bridge
                     Network
                          |
              +-----------+-----------+
              |                       |
              v                       v
     +----------------+      +----------------+
     |   Backend 1    |      |   Backend 2    |
     | Flask +        |      | Flask +        |
     | Gunicorn       |      | Gunicorn       |
     +----------------+      +----------------+
              |                       |
              +-----------+-----------+
                          |
                          v
               +----------------------+
               |     SQLite DB        |
               |                      |
               |  Docker Named Volume |
               | advisory-schedule-   |
               | data                 |
               +----------------------+
```

### 7.2 Nginx Reverse Proxy

Nginx memiliki dua fungsi utama:

1. Menyajikan file frontend berupa HTML, CSS, dan JavaScript.
2. Meneruskan request API ke backend melalui reverse proxy.

Nginx menggunakan upstream Round Robin untuk mendistribusikan request ke backend replica.

### 7.3 Custom Bridge Network

Docker Compose membuat custom bridge network:

```text
advisory-schedule_app-net
```

Network ini memungkinkan container berkomunikasi menggunakan Docker embedded DNS.

Backend tidak mempublikasikan port secara langsung ke host. Akses eksternal dilakukan melalui Nginx.

### 7.4 Scaling Backend

Jumlah backend dapat ditingkatkan menggunakan:

```bash
docker compose up -d --scale backend=3
```

Nginx mendistribusikan request ke backend yang tersedia melalui mekanisme Round Robin.

### 7.5 Verifikasi Load Balancing

Load balancing diuji dengan mengirimkan 20 request ke endpoint health melalui Nginx.

Contoh perintah PowerShell:

```powershell
1..20 | ForEach-Object {
    (Invoke-WebRequest `
        -Uri "http://localhost:8080/health" `
        -UseBasicParsing
    ).Headers["X-Handled-By"]
} | Group-Object | Select-Object Name, Count
```

Contoh hasil pengujian dua backend:

| Backend Container ID | Jumlah Request |
|---|---:|
| Backend 1 | 10 |
| Backend 2 | 10 |
| Total | 20 |

Hasil tersebut menunjukkan distribusi request 10:10 pada dua backend replica dalam pengujian 20 request.

---

## 8. Persistent Storage dan Pengujian Data

Aplikasi menggunakan Docker Named Volume:

```text
advisory-schedule-data
```

Volume dipasang pada direktori database backend:

```text
/var/lib/advisory/data
```

Dengan mekanisme ini, data tidak bergantung pada lifecycle container backend.

### 8.1 Memeriksa Volume

```bash
docker volume ls
```

### 8.2 Memeriksa Mount Volume

```bash
docker inspect advisory-schedule-backend-1
```

Pastikan terdapat mount dengan tujuan:

```text
/var/lib/advisory/data
```

### 8.3 Pengujian Persistence

Pengujian dilakukan melalui tahapan:

1. Menjalankan aplikasi dengan dua backend replica.
2. Memastikan database berisi data pengajuan.
3. Menghapus kedua container backend.
4. Membuat ulang backend melalui Docker Compose.
5. Memeriksa kembali jumlah data pada database.

Menghapus container:

```bash
docker rm -f advisory-schedule-backend-1 advisory-schedule-backend-2
```

Membuat ulang backend:

```bash
docker compose up -d --scale backend=2
```

Memeriksa jumlah data:

```bash
docker compose exec backend python -c "import sqlite3, os; db=os.environ.get('DB_PATH', '/var/lib/advisory/data/advisory.db'); c=sqlite3.connect(db); print('Jumlah appointment:', c.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]); c.close()"
```

### 8.4 Hasil Pengujian

| Tahapan | Hasil |
|---|---|
| Data sebelum container dihapus | 2 appointment |
| Kedua container backend dihapus | Berhasil |
| Backend dibuat ulang | Berhasil |
| Status backend setelah dibuat ulang | Healthy |
| Data setelah container dibuat ulang | 2 appointment |

**Kesimpulan:** Data tetap tersedia setelah kedua container backend dihapus dan dibuat ulang. Hal ini membuktikan bahwa penyimpanan data menggunakan Docker Named Volume, bukan hanya filesystem container.

---

## 9. Pengujian API

Pengujian API dilakukan menggunakan Python `unittest` dan Flask test client.

Pengujian mencakup:
- Autentikasi.
- Otorisasi berdasarkan role.
- Pembuatan pengajuan.
- Pengambilan daftar pengajuan.
- Validasi URL draft.
- Penghapusan pengajuan.
- Validasi keputusan dosen.
- Riwayat umpan balik.
- PATCH partial update.
- Penanganan request tidak valid.
- Penanganan data yang tidak ditemukan.

### 9.1 Menjalankan Unit Test

Dari root direktori proyek:

```powershell
docker run --rm `
  -v "${PWD}:/app" `
  -w /app `
  python:3.13-slim `
  sh -c "pip install -q -r backend/requirements.txt && python -m unittest discover -s tests -p 'test_*.py' -v"
```

### 9.2 Hasil Pengujian

```text
Ran 19 tests in 2.341s

OK
```

Seluruh 19 unit test berhasil dijalankan tanpa kegagalan.

---

## 10. Load Testing Menggunakan Grafana k6

Pengujian performa dilakukan menggunakan Grafana k6 untuk membandingkan konfigurasi satu backend dan dua backend replica.

File pengujian:

```text
tests/stress_test.js
```

### 10.1 Skenario Pengujian

Skenario menggunakan tahapan ramp-up virtual users:

| Durasi | Target Virtual Users |
|---|---:|
| 30 detik | 10 VUs |
| 60 detik | 30 VUs |
| 30 detik | 50 VUs |
| 30 detik | 0 VUs |

Total durasi pengujian:

```text
150 detik
```

Request utama yang diuji:

```http
GET /appointments
```

Pengujian menggunakan sesi autentikasi mahasiswa agar endpoint dapat diuji dalam kondisi penggunaan aplikasi sebenarnya.

### 10.2 Threshold

Konfigurasi threshold:

```javascript
thresholds: {
  http_req_duration: ['p(95)<300'],
  http_req_failed: ['rate<0.01'],
}
```

Kriteria keberhasilan:
- Persentil ke-95 response time kurang dari 300 ms.
- Tingkat request gagal kurang dari 1%.

### 10.3 Menjalankan k6

Contoh menjalankan pengujian menggunakan Docker:

```powershell
docker run --rm `
  -i `
  --add-host=host.docker.internal:host-gateway `
  -e BASE_URL=http://host.docker.internal:8080 `
  -e STUDENT_EMAIL=student@example.test `
  -e STUDENT_PASSWORD `
  -v "${PWD}/tests:/tests" `
  grafana/k6 run /tests/stress_test.js
```

Pastikan environment variable `STUDENT_PASSWORD` sudah diatur sesuai konfigurasi `.env`.

Sesuaikan port `8080` jika menggunakan `APP_PORT` yang berbeda.

### 10.4 Hasil Pengujian

Pengujian dilakukan dengan konfigurasi satu dan dua backend replica.

| Parameter | 1 Backend | 2 Backend |
|---|---:|---:|
| HTTP Requests | 3263 | 3262 |
| Request per Second | 21.68 req/s | 21.66 req/s |
| Average Response Time | 8.68 ms | 8.83 ms |
| Median Response Time | 8.72 ms | 8.93 ms |
| p90 Response Time | 12.32 ms | 12.19 ms |
| p95 Response Time | 14.06 ms | 13.87 ms |
| Maximum Response Time | 117.95 ms | 80.52 ms |
| Failed Requests | 0% | 0% |
| Threshold | Passed | Passed |

### 10.5 Analisis Hasil

Berdasarkan hasil pengujian:

1. Kedua konfigurasi berhasil menangani seluruh request tanpa request gagal.
2. Throughput relatif sama, yaitu sekitar 21,6 request per detik.
3. Konfigurasi dua backend menghasilkan p95 sebesar 13,87 ms, sedikit lebih rendah dibandingkan satu backend sebesar 14,06 ms.
4. Average response time pada dua backend sedikit lebih tinggi.
5. Maximum response time pada dua backend lebih rendah pada pengujian ini.

Penambahan backend replica belum menunjukkan peningkatan throughput yang signifikan pada skenario pengujian ini.

Hal tersebut menunjukkan bahwa pada beban dan lingkungan pengujian yang digunakan, satu backend sudah mampu menangani request dengan baik. Penambahan replica tetap membuktikan kemampuan horizontal scaling, tetapi tidak dapat disimpulkan meningkatkan throughput berdasarkan hasil pengujian ini.

Hasil pengujian dapat dipengaruhi oleh keterbatasan lingkungan lokal, konfigurasi generator beban, dan karakteristik request yang digunakan.

---

## 11. Continuous Integration dan Continuous Deployment (CI/CD)

Proyek menggunakan Jenkins Declarative Pipeline untuk mengotomatisasi pengujian, pembangunan image Docker, deployment, dan pemeriksaan kesehatan aplikasi.

File pipeline:

```text
Jenkinsfile
```

### 11.1 Pipeline Stages

Pipeline terdiri dari empat tahapan utama.

#### Stage 1 — Checkout SCM

Jenkins mengambil source code terbaru dari repository GitHub.

Repository:

```text
https://github.com/malikhasbi/advisory-schedule.git
```

Branch:

```text
main
```

#### Stage 2 — Syntax & Integrity Test

Tahap ini melakukan:
- Instalasi dependency backend.
- Pemeriksaan sintaks Python.
- Eksekusi unit test.
- Validasi konfigurasi Docker Compose.

Unit test dijalankan menggunakan container Python sementara.

#### Stage 3 — Build & Scale Deploy

Tahap ini:
- Membangun Docker image backend.
- Membangun Docker image Nginx.
- Menjalankan Docker Compose.
- Mengaktifkan dua backend replica.
- Menunggu backend mencapai status Healthy.

Perintah deployment:

```bash
docker compose up -d --build --scale backend=2
```

#### Stage 4 — Health Check Verification

Jenkins memeriksa endpoint:

```http
GET /health
```

Pemeriksaan dilakukan melalui Nginx menggunakan:

```bash
curl -fsS http://host.docker.internal:8090/health
```

Pipeline memvalidasi:
- HTTP request berhasil.
- Status aplikasi bernilai `ok`.
- Status database bernilai `ok`.

### 11.2 Jenkins Credentials

Informasi sensitif disimpan menggunakan Jenkins Credentials.

Credential yang digunakan:
- `github-advisory-schedule`
- `advisory-secret-key`
- `advisory-student-password`
- `advisory-lecturer-password`

Secret tidak disimpan langsung di Jenkinsfile atau repository.

### 11.3 Pemicu Pipeline

Pipeline terhubung dengan GitHub Webhook.

Ketika perubahan di-push ke branch `main`, GitHub mengirimkan notifikasi ke Jenkins sehingga pipeline dapat dijalankan secara otomatis.

### 11.4 Hasil Pipeline Terakhir

Commit yang berhasil diuji:

```text
50f89b15919e4e5929b60fa16d1c40a707e804a3
```

Commit message:

```text
Add PATCH feedback endpoint and tests
```

Hasil eksekusi Jenkins:

| Tahap | Hasil |
|---|---|
| Checkout SCM | SUCCESS |
| Syntax & Integrity Test | SUCCESS |
| Unit Test | 19/19 Passed |
| Build & Scale Deploy | SUCCESS |
| Backend Replica 1 | Healthy |
| Backend Replica 2 | Healthy |
| Nginx | Started |
| Health Check Verification | SUCCESS |
| Database Health | OK |
| Final Pipeline Status | SUCCESS |

Pipeline berakhir dengan:

```text
Finished: SUCCESS
```

Hasil tersebut membuktikan bahwa source code terbaru berhasil diambil, diuji, dibangun, dan di-deploy melalui Jenkins.

---

## 12. Keamanan dan Validasi

Beberapa mekanisme keamanan dan validasi yang diterapkan:

- Autentikasi pengguna menggunakan session.
- Password disimpan dalam bentuk hash.
- Pembatasan akses berdasarkan role mahasiswa dan dosen.
- Mahasiswa hanya dapat mengakses pengajuan miliknya.
- Mahasiswa hanya dapat menghapus pengajuan miliknya yang masih pending.
- Dosen memiliki akses untuk memberikan keputusan dan umpan balik.
- Validasi input pada endpoint API.
- Validasi URL draft untuk menolak skema URL berbahaya.
- Secret key dan password dikelola melalui environment variable.
- File `.env` dikecualikan dari Git menggunakan `.gitignore`.
- Jenkins menggunakan Credentials untuk informasi sensitif.

Untuk deployment yang dapat diakses melalui jaringan publik, aplikasi perlu menggunakan HTTPS dan konfigurasi keamanan tambahan yang sesuai.

---

## 13. Keterbatasan Sistem

Beberapa keterbatasan implementasi:

1. Data mahasiswa dan dosen yang digunakan merupakan akun demonstrasi.
2. Database menggunakan SQLite pada satu host Docker.
3. Belum menggunakan database server terpisah.
4. Belum menerapkan mekanisme pencegahan konflik jadwal secara menyeluruh.
5. Validasi URL draft belum melakukan pemeriksaan isi dokumen.
6. Pengujian performa dilakukan pada lingkungan lokal, bukan infrastruktur cloud terdistribusi.
7. Penambahan backend replica belum terbukti meningkatkan throughput secara signifikan pada skenario k6 yang digunakan.

---

## 14. Kesimpulan

Aplikasi Advisory berhasil diimplementasikan menggunakan pendekatan containerization dan arsitektur multi-container dengan Docker Compose.

Implementasi mencakup frontend berbasis HTML, CSS, dan Vanilla JavaScript, backend REST API menggunakan Flask, Nginx sebagai reverse proxy dan Round Robin load balancer, serta SQLite dengan Docker Named Volume untuk mempertahankan data.

Pengujian menunjukkan bahwa:
- REST API berhasil menjalankan fungsi utama dan validasi akses.
- Seluruh 19 unit test berhasil.
- Nginx berhasil mendistribusikan request ke dua backend replica.
- Data tetap tersedia setelah container backend dihapus dan dibuat ulang.
- Pengujian k6 berhasil memenuhi threshold yang ditentukan.
- Jenkins berhasil menjalankan pipeline CI/CD hingga deployment dan health check.

Dengan demikian, implementasi telah memenuhi komponen utama tugas terkait containerization, networking, REST API, load balancing, persistence, load testing, dan CI/CD.

---

## 15. Repository

Source code proyek tersedia di GitHub:

https://github.com/malikhasbi/advisory-schedule

Branch utama:

```text
main
```

---

## 16. Identitas Kelompok

**Topik:** Nomor 7 — Advisory / Penjadwalan Bimbingan Tugas Akhir

| No. | Nama Anggota | NIM | Tanggung Jawab |
|---|---|---|---|
| 1 | [Nama Anggota 1] | [NIM] | - |
| 2 | [Nama Anggota 2] | [NIM] | - |
| 3 | [Nama Anggota 3] | [NIM] | - |
