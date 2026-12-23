# Dokumentasi & Tutorial Proyek 3 : Mandiri (UAS PSS)
**CampusLMS — RESTful API, Autentikasi JWT, Peta Kampus Interaktif, & Kalender Akademik**

---

## Identitas Mahasiswa
- **Nama**: `[Isi Nama Anda]`
- **NIM**: `[Isi NIM Anda]`
- **Mata Kuliah**: Pemrograman Sisi Server (Proyek 3 : Mandiri)
- **URL Hosting Live**: `https://campuslms-uas.onrender.com`
- **URL Dokumentasi OpenAPI**: `https://campuslms-uas.onrender.com/api/docs/`

---

## 1. Desain Database, Model & Schema
Aplikasi menggunakan 11 tabel relasional yang didefinisikan pada `code/core/models.py`:

1. **`CampusBuilding`**: Menyimpan gedung dan fasilitas kampus (`code` unik, `name`, `category`, koordinat GPS `latitude`/`longitude`, posisi denah `map_x`/`map_y`, `floors`, `facilities`, `open_hours`).
2. **`CampusRoom`**: Menyimpan ruang kuliah & laboratorium (`building` FK, `code` unik, `floor`, `capacity`, `room_type`). Divalidasi agar `floor <= building.floors`.
3. **`Course`**: Menyimpan mata kuliah (`code`, `name`, `description`, `credits` SKS, `semester`, `price`, `teacher` FK ke `User`).
4. **`CourseMember`**: Relasi pendaftaran peserta & asisten kelas (`course_id`, `user_id`, `roles` `std`/`ast`) dengan `UniqueConstraint(course_id, user_id)`.
5. **`CourseContent`**: Materi belajar hierarkis (`parent_id` self-FK, `video_url`, `file_attachment`) dengan validasi kesamaan mata kuliah.
6. **`Comment`**: Diskusi pada materi belajar oleh peserta terdaftar.
7. **`Completion`**: Pencatatan penyelesaian materi dengan `UniqueConstraint(member_id, content_id)`.
8. **`CourseSchedule`**: Jadwal kuliah mingguan yang menghubungkan `Course` dengan `CampusRoom`, lengkap dengan **validasi anti-bentrok jadwal ruangan** (`start_time__lt=end_time` dan `end_time__gt=start_time` pada hari & ruang yang sama).
9. **`AcademicEvent`**: Kalender akademik untuk jadwal UTS/UAS, deadline tugas, seminar, dan libur kampus, terhubung ke `Course` dan `CampusBuilding`.
10. **`StudyTask`**: Target belajar pribadi mahasiswa yang terikat ke masing-masing `User` (`priority`, `status`, `due_date`).
11. **`RevokedToken`**: Penyimpanan `jti` token JWT yang telah di-logout agar tidak dapat dipakai kembali.

---

## 2. Daftar Endpoint RESTful API (`/api/v1/`)

### Sistem & Ringkasan
- `GET /api/v1/health/` — Pemeriksaan status server & database
- `GET /api/v1/summary/` — Ringkasan metrik kampus, jadwal hari ini & agenda terdekat
- `GET /api/v1/openapi.json` — Spesifikasi OpenAPI 3.0.3

### Autentikasi JWT (`AUTH`)
- `POST /api/v1/auth/register/` — Registrasi akun baru + terbitkan token JWT
- `POST /api/v1/auth/login/` — Login & dapatkan `access_token` + `refresh_token`
- `POST /api/v1/auth/refresh/` — Tukar `refresh_token` menjadi `access_token` baru
- `POST /api/v1/auth/logout/` — Cabut (`revoke`) token aktif
- `GET /api/v1/auth/me/` — Profil & statistik akun yang sedang login

### Mata Kuliah, Peta Kampus, Kalender, & Target Belajar
- `GET, POST /api/v1/courses/` | `GET, PATCH, DELETE /api/v1/courses/<id>/` | `POST, DELETE /api/v1/courses/<id>/enroll/`
- `GET, POST /api/v1/buildings/` | `GET, PATCH, DELETE /api/v1/buildings/<id>/`
- `GET, POST /api/v1/rooms/` | `GET, PATCH, DELETE /api/v1/rooms/<id>/`
- `GET, POST /api/v1/schedules/` | `GET, PATCH, DELETE /api/v1/schedules/<id>/`
- `GET, POST /api/v1/events/` | `GET, PATCH, DELETE /api/v1/events/<id>/`
- `GET, POST /api/v1/materials/` | `GET, POST /api/v1/materials/<id>/comments/`
- `GET, POST /api/v1/tasks/` | `GET, PATCH, DELETE /api/v1/tasks/<id>/`

---

## 3. Throttling, Pagination, Filtering, dan Sorting
- **Throttling**: Menggunakan cache Django dengan kuota `anon` (60/menit), `user` (180/menit), dan `auth` (15/menit). Mengirimkan header `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, serta HTTP `429 Too Many Requests` saat kuota habis.
- **Pagination**: Parameter `?page=1&page_size=10` menghasilkan respons terstruktur `{count, page, page_size, total_pages, next, previous, results}`.
- **Filtering**: Mendukung `?search=`, `?semester=`, `?min_price=`, `?max_price=`, `?category=`, `?day=`, `?event_type=`, `?month=YYYY-MM`, `?important=true`, `?status=`, dan `?priority=`.
- **Sorting**: Parameter `?ordering=-price` atau `?ordering=start_date` dengan validasi whitelist field.

---

## 4. Unit Testing & Pengujian Postman
- Jalankan seluruh unit test otomatis:
  ```bash
  cd code
  python manage.py test --settings=simplelms.test_settings -v 2
  ```
- Untuk pengujian Postman, impor file `docs/CampusLMS_UAS.postman_collection.json` ke aplikasi Postman, lalu jalankan request **Login Dosen (Auto-Save JWT Token)**.
