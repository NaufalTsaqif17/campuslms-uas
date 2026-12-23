from datetime import date, datetime, time, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from core.models import (
    AcademicEvent,
    CampusBuilding,
    CampusRoom,
    Comment,
    Completion,
    Course,
    CourseContent,
    CourseMember,
    CourseSchedule,
    StudyTask,
)


class Command(BaseCommand):
    help = 'Mengisi data lengkap Kampus (Gedung, Ruang, Matkul, Jadwal, Kalender, Target Belajar).'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Buat Group Peran & Akun Admin, Dosen, dan Mahasiswa Demo
        from core.permissions import ensure_default_groups
        dosen_group, mhs_group = ensure_default_groups()

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@campuslms.ac.id',
                'first_name': 'Admin',
                'last_name': 'Akademik',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password('AdminUas2026!')
            admin_user.save(update_fields=['password'])

        users_spec = [
            ('pengajar1', 'Budi', 'Santoso, M.Kom', 'budi.santoso@campus.ac.id', 'teacher'),
            ('pengajar2', 'Siti', 'Rahmawati, M.Cs', 'siti.rahma@campus.ac.id', 'teacher'),
            ('pengajar3', 'Andi', 'Pratama, M.T.', 'andi.pratama@campus.ac.id', 'teacher'),
            ('siswa1', 'Rizky', 'Aditya', 'rizky.aditya@mhs.campus.ac.id', 'student'),
            ('siswa2', 'Nadia', 'Putri', 'nadia.putri@mhs.campus.ac.id', 'student'),
            ('siswa3', 'Fajar', 'Nugroho', 'fajar.nugroho@mhs.campus.ac.id', 'student'),
            ('siswa4', 'Aulia', 'Maharani', 'aulia.maharani@mhs.campus.ac.id', 'student'),
        ]
        users = {}
        for uname, fname, lname, email, role_kind in users_spec:
            u, u_created = User.objects.get_or_create(
                username=uname,
                defaults={'email': email, 'first_name': fname, 'last_name': lname},
            )
            if not u.first_name:
                u.first_name = fname
                u.last_name = lname
                u.save(update_fields=['first_name', 'last_name'])
            if u_created:
                u.set_password('DemoPss2026!')
                u.save(update_fields=['password'])
            u.groups.add(dosen_group if role_kind == 'teacher' else mhs_group)
            users[uname] = u

        # 2. Buat Data Gedung Kampus Universitas Dian Nuswantoro (UDINUS) Semarang
        buildings_spec = [
            {
                'code': 'GD-H',
                'name': 'Gedung H UDINUS (Fakultas Ilmu Komputer)',
                'category': 'academic',
                'description': 'Pusat perkuliahan teori Fakultas Ilmu Komputer (FIK) UDINUS, ruang dosen, dan ruang kelas bertingkat.',
                'address': 'UDINUS Jl. Imam Bonjol No. 207, Pendrikan Kidul, Semarang',
                'latitude': -6.98254,
                'longitude': 110.40905,
                'map_x': 52,
                'map_y': 38,
                'floors': 7,
                'facilities': 'Lift, Smart Classroom, WiFi Kampus, Proyektor HD, AC Sentral',
                'open_hours': '07:00 - 21:00 WIB',
            },
            {
                'code': 'GD-D',
                'name': 'Gedung D UDINUS (Pusat Laboratorium Komputer)',
                'category': 'lab',
                'description': 'Laboratorium Pemrograman Sisi Server, AI, Jaringan Komputer, dan Mobile Development UDINUS.',
                'address': 'UDINUS Jl. Nakula I No. 5-11, Semarang Tengah',
                'latitude': -6.98228,
                'longitude': 110.40868,
                'map_x': 27,
                'map_y': 33,
                'floors': 4,
                'facilities': 'Workstation PC Core i7, Server Praktikum, Fiber Internet, AC',
                'open_hours': '07:30 - 20:30 WIB',
            },
            {
                'code': 'GD-G',
                'name': 'Gedung G UDINUS (Kelas Terpadu & Pascasarjana)',
                'category': 'academic',
                'description': 'Ruang kuliah umum, kelas hybrid, dan ruang sidang tugas akhir UDINUS Semarang.',
                'address': 'UDINUS Jl. Imam Bonjol No. 207, Semarang Tengah',
                'latitude': -6.98280,
                'longitude': 110.40928,
                'map_x': 76,
                'map_y': 39,
                'floors': 5,
                'facilities': 'Smart TV, Kamera Hybrid, WiFi Kampus, Ruang Tunggu',
                'open_hours': '07:00 - 21:00 WIB',
            },
            {
                'code': 'GD-A',
                'name': 'Gedung A UDINUS (Rektorat & Biro Akademik)',
                'category': 'admin',
                'description': 'Pusat layanan akademik mahasiswa (BIMA, TU, Keuangan, dan Kemahasiswaan UDINUS).',
                'address': 'Gerbang Utama UDINUS Jl. Imam Bonjol No. 207, Semarang',
                'latitude': -6.98205,
                'longitude': 110.40908,
                'map_x': 51,
                'map_y': 16,
                'floors': 3,
                'facilities': 'Loket Terpadu BIMA, Mesin Antrean Mandiri, Lobby Utama, ATM Center',
                'open_hours': '08:00 - 16:30 WIB',
            },
            {
                'code': 'GD-E',
                'name': 'Gedung E UDINUS (Auditorium & Aula Seminar)',
                'category': 'facility',
                'description': 'Aula utama UDINUS untuk seminar nasional, kuliah tamu, workshop teknologi, dan acara kampus.',
                'address': 'UDINUS Jl. Nakula I No. 5-11, Semarang Tengah',
                'latitude': -6.98262,
                'longitude': 110.40965,
                'map_x': 79,
                'map_y': 68,
                'floors': 3,
                'facilities': 'Sound System Concert, Videotron LED, Kapasitas 500 Kursi',
                'open_hours': '08:00 - 20:00 WIB',
            },
            {
                'code': 'PERPUS',
                'name': 'Perpustakaan Pusat & Digital Hub UDINUS',
                'category': 'library',
                'description': 'Koleksi buku referensi ilmu komputer, akses jurnal IEEE/ACM, dan co-working space mahasiswa UDINUS.',
                'address': 'Kompleks Kampus Pusat UDINUS, Semarang Tengah',
                'latitude': -6.98288,
                'longitude': 110.40866,
                'map_x': 25,
                'map_y': 66,
                'floors': 3,
                'facilities': 'E-Library Kiosk, Co-Working Pod, Ruang Kedap Suara, WiFi',
                'open_hours': '08:00 - 19:00 WIB',
            },
            {
                'code': 'SC',
                'name': 'Student Center, Kantin & Masjid Baitul Ilmi UDINUS',
                'category': 'facility',
                'description': 'Pusat kegiatan UKM/Ormawa UDINUS, area kuliner mahasiswa, dan Masjid Kampus Baitul Ilmi.',
                'address': 'Zona Selatan Kampus UDINUS, Semarang Tengah',
                'latitude': -6.98312,
                'longitude': 110.40906,
                'map_x': 52,
                'map_y': 78,
                'floors': 2,
                'facilities': 'Food Court, Masjid Baitul Ilmi, Sekretariat Ormawa/UKM, Taman Belajar',
                'open_hours': '06:30 - 21:00 WIB',
            },
        ]
        buildings = {}
        for b_data in buildings_spec:
            code = b_data['code']
            b_obj, _ = CampusBuilding.objects.update_or_create(code=code, defaults=b_data)
            buildings[code] = b_obj

        # 3. Buat Data Ruangan di Gedung
        rooms_spec = [
            ('GD-H', 'H.4.5', 'Ruang Kuliah Teori H.4.5', 4, 45, 'classroom'),
            ('GD-H', 'H.5.2', 'Ruang Kuliah Smart H.5.2', 5, 50, 'classroom'),
            ('GD-H', 'H.6.1', 'Ruang Kelas Hybrid H.6.1', 6, 40, 'classroom'),
            ('GD-D', 'D.2.4', 'Lab Pemrograman Sisi Server', 2, 36, 'lab'),
            ('GD-D', 'D.3.1', 'Lab Rekayasa Data & AI', 3, 36, 'lab'),
            ('GD-D', 'D.2.1', 'Lab Mobile & Cloud Computing', 2, 36, 'lab'),
            ('GD-G', 'G.3.2', 'Ruang Kuliah Umum G.3.2', 3, 60, 'classroom'),
            ('GD-A', 'A.1.1', 'Loket Layanan Akademik & BIMA', 1, 25, 'discussion'),
            ('GD-E', 'E.3.1', 'Auditorium Utama Gedung E', 3, 350, 'auditorium'),
            ('PERPUS', 'LIB.2A', 'Ruang Diskusi & Co-Working 2A', 2, 20, 'discussion'),
            ('SC', 'SC.1', 'Ruang Kegiatan Mahasiswa & Student Center', 1, 80, 'discussion'),
        ]
        rooms = {}
        for b_code, r_code, r_name, floor, cap, r_type in rooms_spec:
            r_obj, _ = CampusRoom.objects.update_or_create(
                code=r_code,
                defaults={
                    'building': buildings[b_code],
                    'name': r_name,
                    'floor': floor,
                    'capacity': cap,
                    'room_type': r_type,
                    'is_active': True,
                },
            )
            rooms[r_code] = r_obj

        # 4. Buat Mata Kuliah
        courses_spec = [
            (
                'A11.54403',
                'Pemrograman Sisi Server',
                'Pengembangan RESTful API, autentikasi JWT, throttling, ORM, unit testing, dan cloud deployment dengan Python Django.',
                3,
                4,
                35000,
                'pengajar1',
            ),
            (
                'A11.54301',
                'Python Dasar',
                'Belajar python dasar, struktur data, modularisasi fungsi, dan pemrograman berorientasi objek.',
                3,
                2,
                20000,
                'pengajar1',
            ),
            (
                'A11.54408',
                'Django ORM',
                'Belajar python dan ORM Django, optimasi select_related/prefetch_related, migrasi skema, dan transaksi.',
                3,
                4,
                30000,
                'pengajar1',
            ),
            (
                'A11.54305',
                'Basis Data',
                'Belajar basis data relasional PostgreSQL, perancangan ERD, normalisasi, indexing, dan query SQL.',
                4,
                3,
                25000,
                'pengajar2',
            ),
            (
                'A11.54502',
                'Pemrograman Perangkat Bergerak',
                'Integrasi aplikasi mobile modern dengan backend REST API, manajemen token JWT, dan sinkronisasi data.',
                3,
                5,
                40000,
                'pengajar3',
            ),
            (
                'A11.54510',
                'Arsitektur Cloud & Keamanan API',
                'Praktik deployment kontainer Docker, rate limiting, proteksi CSRF/CORS, dan CI/CD ke layanan cloud.',
                3,
                5,
                45000,
                'pengajar2',
            ),
        ]
        courses = {}
        for code, name, desc, sks, sem, price, t_uname in courses_spec:
            c_obj, _ = Course.objects.update_or_create(
                name=name,
                defaults={
                    'code': code,
                    'description': desc,
                    'credits': sks,
                    'semester': sem,
                    'price': price,
                    'teacher': users[t_uname],
                },
            )
            courses[name] = c_obj

        # 5. Pendaftaran Peserta Kelas
        enrollments = [
            ('Pemrograman Sisi Server', 'siswa1', 'std'),
            ('Pemrograman Sisi Server', 'siswa2', 'std'),
            ('Pemrograman Sisi Server', 'siswa3', 'ast'),
            ('Pemrograman Sisi Server', 'siswa4', 'std'),
            ('Python Dasar', 'siswa1', 'std'),
            ('Python Dasar', 'siswa2', 'std'),
            ('Python Dasar', 'siswa3', 'ast'),
            ('Django ORM', 'siswa1', 'std'),
            ('Django ORM', 'siswa2', 'std'),
            ('Basis Data', 'siswa1', 'std'),
            ('Basis Data', 'siswa4', 'std'),
            ('Pemrograman Perangkat Bergerak', 'siswa2', 'std'),
            ('Pemrograman Perangkat Bergerak', 'siswa3', 'std'),
            ('Arsitektur Cloud & Keamanan API', 'siswa1', 'std'),
        ]
        for c_name, uname, role in enrollments:
            CourseMember.objects.update_or_create(
                course_id=courses[c_name],
                user_id=users[uname],
                defaults={'roles': role},
            )

        # 6. Materi Belajar
        materials_spec = [
            (
                'Pemrograman Sisi Server',
                'Modul 1: Desain REST API & Skema Database',
                'Standar HTTP Method, status code, serialisasi JSON, dan relasi model Django.',
                'https://docs.djangoproject.com/',
            ),
            (
                'Pemrograman Sisi Server',
                'Modul 2: Autentikasi JWT, Throttling & Pagination',
                'Implementasi Bearer Token HS256, pembatasan rate limit per menit, filtering, dan sorting.',
                'https://jwt.io/introduction',
            ),
            (
                'Pemrograman Sisi Server',
                'Modul 3: Unit Testing & Cloud Deployment (Render + Neon)',
                'Menulis automated test suite serta men-deploy aplikasi Django + PostgreSQL ke cloud.',
                'https://neon.tech/docs/guides/django',
            ),
            (
                'Django ORM',
                'Optimasi Query N+1 dengan select_related & prefetch_related',
                'Studi kasus perbandingan jumlah query SELECT pada relasi ForeignKey dan Many-to-Many.',
                'https://docs.djangoproject.com/en/5.2/ref/models/querysets/',
            ),
            (
                'Basis Data',
                'Perancangan ERD & Indexing PostgreSQL',
                'Strategi membuat constraint unik dan composite index untuk mempercepat filter dan pengurutan.',
                'https://www.postgresql.org/docs/',
            ),
        ]
        for c_name, title, desc, url in materials_spec:
            content, _ = CourseContent.objects.update_or_create(
                course_id=courses[c_name],
                name=title,
                defaults={'description': desc, 'video_url': url},
            )
            member = CourseMember.objects.filter(
                course_id=courses[c_name], user_id=users['siswa1']
            ).first()
            if member:
                Completion.objects.get_or_create(member_id=member, content_id=content)
                if 'Modul 1' in title and not Comment.objects.filter(content_id=content).exists():
                    Comment.objects.create(
                        content_id=content,
                        member_id=member,
                        comment='Materi sangat jelas untuk persiapan Proyek 3 Mandiri UAS!',
                    )

        # 7. Jadwal Kuliah Mingguan (Senin - Jumat)
        schedules_spec = [
            ('Pemrograman Sisi Server', 'H.4.5', 1, time(8, 40), time(10, 20), 'lecture', 'Sesi Teori Arsitektur Backend'),
            ('Pemrograman Sisi Server', 'D.2.4', 3, time(10, 30), time(12, 10), 'lab', 'Praktikum REST API & Postman'),
            ('Python Dasar', 'D.2.4', 1, time(13, 0), time(14, 40), 'lab', 'Praktikum Dasar Python'),
            ('Django ORM', 'H.5.2', 2, time(9, 30), time(11, 10), 'lecture', 'Optimasi Query & Transaksi'),
            ('Basis Data', 'D.3.1', 2, time(13, 0), time(15, 30), 'lab', 'Praktikum PostgreSQL 17'),
            ('Pemrograman Perangkat Bergerak', 'D.2.1', 4, time(8, 40), time(11, 10), 'lab', 'Integrasi Klien Mobile & API'),
            ('Arsitektur Cloud & Keamanan API', 'H.6.1', 5, time(9, 0), time(10, 40), 'lecture', 'Keamanan JWT & Cloud PaaS'),
            ('Pemrograman Sisi Server', 'LIB.2A', 5, time(13, 30), time(15, 0), 'responsi', 'Klinik Kode & Asistensi Proyek UAS'),
        ]
        for c_name, r_code, day, st, et, s_type, note in schedules_spec:
            CourseSchedule.objects.update_or_create(
                course=courses[c_name],
                day_of_week=day,
                start_time=st,
                defaults={
                    'room': rooms[r_code],
                    'end_time': et,
                    'session_type': s_type,
                    'notes': note,
                },
            )

        # 8. Agenda Kalender Akademik (Dinamis mengikuti bulan berjalan agar selalu relevan)
        now = timezone.now()
        base_day = now.replace(hour=9, minute=0, second=0, microsecond=0)
        events_spec = [
            (
                'Presentasi Proyek 3 Mandiri (PSS)',
                'Demo live REST API, Auth JWT, Throttling, Unit Testing, dan Hosting Cloud di kelas sebelum UAS.',
                'exam',
                'Pemrograman Sisi Server',
                'GD-H',
                base_day + timedelta(days=2),
                base_day + timedelta(days=2, hours=3),
                True,
            ),
            (
                'Batas Upload PDF Dokumentasi ke KULINO & Drive',
                'Pengumpulan laporan desain database, dokumentasi API, bukti uji Postman, dan link hosting.',
                'assignment',
                'Pemrograman Sisi Server',
                'GD-A',
                base_day + timedelta(days=4, hours=8),
                base_day + timedelta(days=4, hours=14),
                True,
            ),
            (
                'Workshop Cloud Deployment: Django + Neon PostgreSQL',
                'Sesi bersama asisten lab membahas best practice Gunicorn, WhiteNoise, dan manajemen environment variable.',
                'seminar',
                'Arsitektur Cloud & Keamanan API',
                'GD-E',
                base_day + timedelta(days=6, hours=4),
                base_day + timedelta(days=6, hours=7),
                False,
            ),
            (
                'Ujian Akhir Semester (UAS) Basis Data',
                'Evaluasi perancangan skema relasional, normalisasi, dan optimasi indeks PostgreSQL.',
                'exam',
                'Basis Data',
                'GD-D',
                base_day + timedelta(days=9),
                base_day + timedelta(days=9, hours=2),
                True,
            ),
            (
                'Integrasi Tugas PPB / Aplikasi Klien dengan REST API',
                'Pengujian konsumsi endpoint terautentikasi menggunakan Postman dan aplikasi klien.',
                'assignment',
                'Pemrograman Perangkat Bergerak',
                'GD-D',
                base_day + timedelta(days=11, hours=1),
                base_day + timedelta(days=11, hours=5),
                False,
            ),
            (
                'Minggu Tenang & Persiapan UAS Semester',
                'Masa persiapan mandiri mahasiswa; perpustakaan dan ruang diskusi buka penuh.',
                'announcement',
                None,
                'PERPUS',
                base_day - timedelta(days=2),
                base_day - timedelta(days=1, hours=-6),
                False,
            ),
            (
                'Libur Akhir Semester Akademik',
                'Libur perkuliahan setelah pekan Ujian Akhir Semester selesai.',
                'holiday',
                None,
                'SC',
                base_day + timedelta(days=16),
                base_day + timedelta(days=20),
                False,
            ),
        ]
        for title, desc, ev_type, c_name, b_code, sd, ed, imp in events_spec:
            AcademicEvent.objects.update_or_create(
                title=title,
                defaults={
                    'description': desc,
                    'event_type': ev_type,
                    'course': courses[c_name] if c_name else None,
                    'building': buildings[b_code] if b_code else None,
                    'start_date': sd,
                    'end_date': ed,
                    'is_important': imp,
                    'created_by': admin_user,
                },
            )

        # 9. Target Belajar Mahasiswa (StudyTask) untuk akun demo
        today = date.today()
        tasks_spec = [
            (
                'siswa1',
                'Pemrograman Sisi Server',
                'Finalisasi koleksi Postman & cek endpoint Throttling 429',
                'Pastikan header X-RateLimit-Remaining dan JWT Bearer berjalan mulus.',
                today + timedelta(days=1),
                'high',
                'in_progress',
            ),
            (
                'siswa1',
                'Pemrograman Sisi Server',
                'Ekspor laporan tutorial ke PDF untuk upload KULINO & Google Drive',
                'Buka DOKUMENTASI_UAS_KULINO.html lalu cetak ke PDF.',
                today + timedelta(days=3),
                'high',
                'todo',
            ),
            (
                'siswa1',
                'Basis Data',
                'Review ERD 11 tabel CampusLMS sebelum presentasi kelas',
                'Pahami relasi CourseSchedule -> CampusRoom -> CampusBuilding.',
                today,
                'medium',
                'done',
            ),
            (
                'pengajar1',
                'Pemrograman Sisi Server',
                'Siapkan rubrik penilaian presentasi Proyek 3 Mandiri',
                'Cek kriteria Desain DB, API, Auth, Throttling/Pagination/Filter/Sort, Unit Test, Docs, Hosting.',
                today + timedelta(days=2),
                'medium',
                'in_progress',
            ),
        ]
        for uname, c_name, title, notes, due, prio, st in tasks_spec:
            StudyTask.objects.update_or_create(
                user=users[uname],
                title=title,
                defaults={
                    'course': courses[c_name],
                    'notes': notes,
                    'due_date': due,
                    'priority': prio,
                    'status': st,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed kampus berhasil: {CampusBuilding.objects.count()} gedung, '
                f'{CampusRoom.objects.count()} ruang, {Course.objects.count()} matkul, '
                f'{CourseSchedule.objects.count()} jadwal, {AcademicEvent.objects.count()} agenda.'
            )
        )
