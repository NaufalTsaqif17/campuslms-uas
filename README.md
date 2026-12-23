# CampusLMS UAS — Proyek 3 : Mandiri (Pemrograman Sisi Server)

Aplikasi **Learning Management System & Portal Akademik Kampus Terpadu** berbasis **Python Django & PostgreSQL** yang dirancang khusus untuk memenuhi seluruh ruang lingkup **Proyek 3 : Mandiri (UAS)** serta dilengkapi fitur **Peta Kampus Interaktif**, **Kalender Mata Kuliah & Jadwal Ruang**, **Target Belajar Mahasiswa**, dan **Live REST API Playground**.

---

## Pemetaan Ruang Lingkup Proyek 3 : Mandiri

| No | Ruang Lingkup | Implementasi di Proyek Ini | Lokasi Kode |
|---|---|---|---|
| 1 | **Desain database, model & schema** | 11 model relasional (`CampusBuilding`, `CampusRoom`, `Course`, `CourseMember`, `CourseContent`, `Comment`, `Completion`, `CourseSchedule`, `AcademicEvent`, `StudyTask`, `RevokedToken`) dengan `UniqueConstraint`, `Index`, dan validasi anti-bentrok jadwal ruangan | `code/core/models.py` |
| 2 | **API** | RESTful API v1 lengkap (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`) dengan format JSON konsisten & kode status HTTP standar (`200`, `201`, `400`, `401`, `403`, `404`, `405`, `429`) | `code/core/api_views.py`, `code/core/api_urls.py` |
| 3 | **AUTH** | Autentikasi **JWT Bearer Token (RFC 7519 HS256)** mencakup Register, Login, Refresh Token, Profil `/me`, Revokasi Logout (`RevokedToken`), dan otorisasi kepemilikan data (Mahasiswa / Dosen / Admin) | `code/core/api_auth.py` |
| 4 | **Throttling, pagination, filtering, sorting** | Rate limiting berbasis cache (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`, HTTP `429`), pagination standar (`page`, `page_size`, `total_pages`, `next`, `previous`), multi-field filtering & search, serta validasi `ordering` | `code/core/api_utils.py` |
| 5 | **Unit testing** | Pengujian otomatis menyeluruh untuk validasi model/bentrok jadwal, alur JWT & revokasi token, CRUD & otorisasi API, pagination/filtering/sorting, throttling `429`, OpenAPI docs, dan optimasi query ORM | `code/core/tests.py` |
| 6 | **Docs** | Spesifikasi **OpenAPI 3.0.3** (`/api/v1/openapi.json`) + halaman interaktif **Swagger UI** (`/api/docs/`) + Laporan HTML siap cetak PDF untuk KULINO | `code/core/api_docs.py`, `docs/DOKUMENTASI_UAS_KULINO.html` |
| 7 | **Uji Postman / Aplikasi Kecil** | Koleksi **Postman v2.1** siap impor dengan penyimpanan otomatis `{{access_token}}` + fitur **Live API Playground** langsung di aplikasi web (`/api-playground/`) | `docs/CampusLMS_UAS.postman_collection.json` |
| 8 | **Hosting** | Konfigurasi siap deploy gratis ke **Render + Neon PostgreSQL** (`render.yaml`, `build.sh`, `requirements.txt`) maupun **Docker** (`Dockerfile`, `docker-compose.yml`) | `render.yaml`, `Dockerfile` |

---

## Cara Menjalankan secara Lokal (Tanpa Docker)

```powershell
cd D:\PSS\UTS\UAS\code
python manage.py migrate
python manage.py seed_campus
python manage.py runserver
```

Buka di browser:
- **Aplikasi Utama**: http://127.0.0.1:8000/
- **Peta Kampus Interaktif**: http://127.0.0.1:8000/campus-map/
- **Kalender Matkul & Jadwal**: http://127.0.0.1:8000/calendar/
- **Target Belajar (JWT Auth)**: http://127.0.0.1:8000/study-planner/
- **Live API Playground**: http://127.0.0.1:8000/api-playground/
- **Swagger OpenAPI Docs**: http://127.0.0.1:8000/api/docs/
- **Django Admin**: http://127.0.0.1:8000/admin/

### Akun Demo Bawaan (`seed_campus`) & Pembagian Hak Akses (RBAC)

Saat membuka website pertama kali, pengguna diarahkan ke **halaman Login (`/login/`)** dengan opsi masuk menggunakan akun terdaftar atau **Masuk sebagai Guest**:

| Peran | Username | Password | Hak Akses Utama |
|---|---|---|---|
| **Guest** | *(Tombol Masuk sebagai Guest)* | — | Hanya halaman **Akademik & Kampus** (informasi umum, Peta Kampus, Kalender, Katalog Matkul, Materi) |
| **Mahasiswa** | `siswa1` | `DemoPss2026!` | Akademik & Kampus + Enroll kelas + **Target Belajar** pribadi + **Profil Saya** (kelas yang diikuti). Diblokir (`403`) dari Komunitas, Statistik, ORM, & Developer |
| **Dosen** | `pengajar1` / `pengajar2` | `DemoPss2026!` | Akademik & Kampus + **Profil Saya** (kelas yang diampu) + **Mahasiswa Saya** & **Peserta Kelas Saya** (hanya mahasiswa pada kelas yang diampu) + **Insight Kelas Saya**. Diblokir (`403`) dari Statistik Sistem, Optimasi ORM, & Developer |
| **Administrator** | `admin` | `AdminUas2026!` | **Akses Penuh** ke seluruh fitur termasuk Semua Pengguna, **Statistik Sistem**, **Optimasi ORM**, **API Playground**, **Swagger OpenAPI Docs**, & **Django Admin** |

---

## Cara Menjalankan Unit Testing

```powershell
cd D:\PSS\UTS\UAS\code
python run_tests.py
```

---

## Cara Deploy Gratis 100% (Render + Neon PostgreSQL)

Karena **Netlify** hanya untuk situs statis, gunakan kombinasi **Neon** (database PostgreSQL gratis permanen) + **Render** (hosting web Python/Django gratis):

1. **Buat Database Gratis di Neon ([neon.tech](https://neon.tech))**:
   - Daftar dengan akun GitHub (tanpa kartu kredit).
   - Klik **New Project**, beri nama `campuslms-uas`.
   - Salin **Connection String** PostgreSQL (contoh: `postgresql://neondb_owner:xxxx@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`).
2. **Upload Folder `UAS` ke Repository GitHub Baru**:
   ```powershell
   cd D:\PSS\UTS\UAS
   git init
   git add .
   git commit -m "Initial commit Proyek 3 Mandiri CampusLMS UAS"
   git branch -M main
   git remote add origin https://github.com/USERNAME_ANDA/campuslms-uas.git
   git push -u origin main
   ```
3. **Deploy Web Service di Render ([render.com](https://render.com))**:
   - Login dengan GitHub → klik **New +** → **Web Service** → pilih repo `campuslms-uas`.
   - Isi konfigurasi berikut:
     - **Runtime**: `Python 3`
     - **Build Command**:
       ```bash
       pip install -r requirements.txt && cd code && python manage.py collectstatic --noinput && python manage.py migrate --noinput && python manage.py seed_campus
       ```
     - **Start Command**:
       ```bash
       cd code && gunicorn simplelms.wsgi:application --bind 0.0.0.0:$PORT --workers 2
       ```
     - **Instance Type**: `Free`
   - Pada bagian **Environment Variables**, tambahkan:
     - `PYTHON_VERSION` = `3.12.7`
     - `DEBUG` = `False`
     - `SECRET_KEY` = *(isi kalimat acak panjang, mis. `uas-pss-campuslms-rahasia-2026-aman`)*
     - `DATABASE_URL` = *(tempel Connection String dari Neon tadi)*
   - Klik **Deploy Web Service**. Tunggu 2–3 menit hingga status **Live**!

---

## Cara Membuat File PDF untuk Upload ke KULINO & Google Drive

1. Buka file `docs/DOKUMENTASI_UAS_KULINO.html` menggunakan Google Chrome atau Microsoft Edge.
2. Klik teks **Nama, NIM, Kelas, dan Link Hosting** di halaman sampul untuk mengedit langsung sesuai identitas Anda.
3. Klik tombol **"Cetak / Simpan sebagai PDF"** di kanan atas (atau tekan `Ctrl + P` → pilih Destination **Save as PDF** → centang **Background graphics**).
4. File PDF dokumentasi & tutorial siap diunggah ke **KULINO** dan **Google Drive**!
