import json
import tempfile
from datetime import time, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import (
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
from .queries import course_rows, member_rows


class BaseApiTestCase(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def json_request(self, method: str, path: str, data=None, token: str | None = None, **extra):
        headers = dict(extra)
        if token:
            headers['HTTP_AUTHORIZATION'] = f'Bearer {token}'
        payload = json.dumps(data) if data is not None else ''
        fn = getattr(self.client, method.lower())
        if method.upper() in ('GET', 'DELETE') and data is None:
            return fn(path, **headers)
        return fn(path, data=payload, content_type='application/json', **headers)


class DatabaseSchemaAndValidationTests(BaseApiTestCase):
    """Ruang Lingkup 1: Pengujian desain database, constraint, relasi, dan validasi model."""

    def test_seed_campus_is_idempotent_and_populates_all_entities(self):
        call_command('seed_campus', verbosity=0)
        counts_first = (
            CampusBuilding.objects.count(),
            CampusRoom.objects.count(),
            Course.objects.count(),
            CourseSchedule.objects.count(),
            AcademicEvent.objects.count(),
        )
        call_command('seed_campus', verbosity=0)
        counts_second = (
            CampusBuilding.objects.count(),
            CampusRoom.objects.count(),
            Course.objects.count(),
            CourseSchedule.objects.count(),
            AcademicEvent.objects.count(),
        )
        self.assertEqual(counts_first, counts_second)
        self.assertGreaterEqual(CampusBuilding.objects.count(), 7)
        self.assertGreaterEqual(CampusRoom.objects.count(), 9)
        self.assertGreaterEqual(Course.objects.count(), 6)

    def test_building_and_room_constraints(self):
        invalid_building = CampusBuilding(code='INV', name='Invalid GPS', latitude=-95.0, longitude=110.0)
        with self.assertRaises(ValidationError):
            invalid_building.full_clean()

        b = CampusBuilding.objects.create(code='GD-TEST', name='Gedung Uji', floors=3)
        too_high_room = CampusRoom(building=b, code='T.5.1', name='Ruang Lantai 5', floor=5, capacity=30)
        with self.assertRaises(ValidationError):
            too_high_room.full_clean()

        valid_room = CampusRoom(building=b, code='T.3.1', name='Ruang Lantai 3', floor=3, capacity=30)
        valid_room.full_clean()
        valid_room.save()
        self.assertEqual(b.rooms.count(), 1)

    def test_schedule_time_and_room_clash_validation(self):
        teacher = User.objects.create_user('dosen_jadwal', password='Password123!')
        c1 = Course.objects.create(code='MK01', name='Matkul Satu', teacher=teacher)
        c2 = Course.objects.create(code='MK02', name='Matkul Dua', teacher=teacher)
        b = CampusBuilding.objects.create(code='GD-H', name='Gedung H', floors=5)
        room = CampusRoom.objects.create(building=b, code='H.4.5', name='Ruang H.4.5', floor=4)

        bad_time = CourseSchedule(
            course=c1, room=room, day_of_week=1, start_time=time(10, 0), end_time=time(9, 0)
        )
        with self.assertRaises(ValidationError):
            bad_time.full_clean()

        s1 = CourseSchedule(
            course=c1, room=room, day_of_week=1, start_time=time(8, 0), end_time=time(10, 0)
        )
        s1.full_clean()
        s1.save()

        clash = CourseSchedule(
            course=c2, room=room, day_of_week=1, start_time=time(9, 30), end_time=time(11, 0)
        )
        with self.assertRaises(ValidationError):
            clash.full_clean()

        no_clash = CourseSchedule(
            course=c2, room=room, day_of_week=1, start_time=time(10, 0), end_time=time(11, 40)
        )
        no_clash.full_clean()
        no_clash.save()
        self.assertEqual(CourseSchedule.objects.count(), 2)

    def test_event_date_and_cross_course_content_validation(self):
        call_command('import_csv', verbosity=0)
        now = timezone.now()
        bad_event = AcademicEvent(
            title='Tanggal Terbalik',
            start_date=now,
            end_date=now - timedelta(hours=2),
        )
        with self.assertRaises(ValidationError):
            bad_event.full_clean()

        course_py = Course.objects.get(name='Python Dasar')
        course_db = Course.objects.get(name='Basis Data')
        member = CourseMember.objects.filter(course_id=course_py).first()
        content_py = CourseContent.objects.create(name='Bab 1 Python', course_id=course_py)
        content_db = CourseContent.objects.create(name='Bab 1 DB', course_id=course_db)

        with self.assertRaises(ValidationError):
            Comment(content_id=content_db, member_id=member, comment='Salah kelas').full_clean()
        with self.assertRaises(ValidationError):
            Completion(content_id=content_db, member_id=member).full_clean()
        with self.assertRaises(ValidationError):
            CourseContent(name='Sub', course_id=course_py, parent_id=content_db).full_clean()

        comp = Completion(content_id=content_py, member_id=member)
        comp.full_clean()
        comp.save()
        with self.assertRaises(ValidationError):
            Completion(content_id=content_py, member_id=member).full_clean()

    def test_csv_import_atomic_rollback_and_orm_optimization(self):
        with tempfile.TemporaryDirectory(dir=settings.BASE_DIR) as directory:
            target = Path(directory)
            for name in ['user-data.csv', 'course-data.csv', 'member-data.csv']:
                text = (settings.BASE_DIR / 'csv_data' / name).read_text(encoding='utf-8-sig')
                if name == 'member-data.csv':
                    text = text.replace(',std', ',invalid_role', 1)
                (target / name).write_text(text, encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('import_csv', directory=directory, verbosity=0)
        self.assertEqual(Course.objects.count(), 0)

        call_command('import_csv', verbosity=0)
        with self.assertNumQueries(4):
            unopt_courses = course_rows(False)
        with self.assertNumQueries(1):
            opt_courses = course_rows(True)
        self.assertEqual(unopt_courses, opt_courses)

        with self.assertNumQueries(9):
            unopt_members = member_rows(False)
        with self.assertNumQueries(2):
            opt_members = member_rows(True)
        self.assertEqual(unopt_members, opt_members)


class JwtAuthenticationTests(BaseApiTestCase):
    """Ruang Lingkup 3: Pengujian Register, Login, Bearer JWT, Profil, Refresh, dan Revokasi Logout."""

    def test_register_login_me_refresh_and_logout_revocation(self):
        reg = self.json_request('POST', '/api/v1/auth/register/', {
            'username': 'mahasiswa_uas',
            'password': 'SecurePass2026!',
            'email': 'uas@mhs.campus.ac.id',
            'first_name': 'Raka',
            'last_name': 'Pratama',
        })
        self.assertEqual(reg.status_code, 201)
        reg_data = reg.json()
        self.assertIn('access_token', reg_data)
        self.assertEqual(reg_data['user']['role'], 'student')

        dup = self.json_request('POST', '/api/v1/auth/register/', {
            'username': 'mahasiswa_uas',
            'password': 'SecurePass2026!',
        })
        self.assertEqual(dup.status_code, 400)

        bad_login = self.json_request('POST', '/api/v1/auth/login/', {
            'username': 'mahasiswa_uas',
            'password': 'SalahPassword',
        })
        self.assertEqual(bad_login.status_code, 401)

        login = self.json_request('POST', '/api/v1/auth/login/', {
            'username': 'mahasiswa_uas',
            'password': 'SecurePass2026!',
        })
        self.assertEqual(login.status_code, 200)
        tokens = login.json()
        access = tokens['access_token']
        refresh = tokens['refresh_token']

        self.assertEqual(self.client.get('/api/v1/auth/me/').status_code, 401)
        tampered = access[:-4] + 'XXXX'
        self.assertEqual(self.json_request('GET', '/api/v1/auth/me/', token=tampered).status_code, 401)

        me = self.json_request('GET', '/api/v1/auth/me/', token=access)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['full_name'], 'Raka Pratama')
        self.assertIn('enrolled_courses', me.json())

        # Perbarui profil sendiri lewat PATCH /api/v1/auth/me/
        patched = self.json_request(
            'PATCH', '/api/v1/auth/me/', {'first_name': 'Raka Baru', 'email': 'raka.baru@mhs.ac.id'}, token=access
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()['email'], 'raka.baru@mhs.ac.id')

        wrong_type = self.json_request('POST', '/api/v1/auth/refresh/', {'refresh_token': access})
        self.assertEqual(wrong_type.status_code, 401)

        refreshed = self.json_request('POST', '/api/v1/auth/refresh/', {'refresh_token': refresh})
        self.assertEqual(refreshed.status_code, 200)
        self.assertIn('access_token', refreshed.json())

        logout = self.json_request(
            'POST', '/api/v1/auth/logout/', {'refresh_token': refresh}, token=access
        )
        self.assertEqual(logout.status_code, 200)
        after_logout = self.json_request('GET', '/api/v1/auth/me/', token=access)
        self.assertEqual(after_logout.status_code, 401)
        self.assertEqual(after_logout.json()['error'], 'token_revoked')


class RestApiCrudAndFeaturesTests(BaseApiTestCase):
    """Ruang Lingkup 2 + Fitur Peta Kampus, Kalender Matkul, dan Target Belajar."""

    def setUp(self):
        super().setUp()
        call_command('seed_campus', verbosity=0)
        self.teacher_token = self.json_request(
            'POST', '/api/v1/auth/login/', {'username': 'pengajar1', 'password': 'DemoPss2026!'}
        ).json()['access_token']
        self.student_token = self.json_request(
            'POST', '/api/v1/auth/login/', {'username': 'siswa1', 'password': 'DemoPss2026!'}
        ).json()['access_token']
        self.admin_token = self.json_request(
            'POST', '/api/v1/auth/login/', {'username': 'admin', 'password': 'AdminUas2026!'}
        ).json()['access_token']

    def test_course_crud_ownership_and_enrollment(self):
        # Mahasiswa tidak diizinkan membuat mata kuliah -> 403
        mhs_create = self.json_request(
            'POST',
            '/api/v1/courses/',
            {'code': 'A11.88888', 'name': 'Matkul Ilegal Mhs'},
            token=self.student_token,
        )
        self.assertEqual(mhs_create.status_code, 403)

        # Dosen pengajar1 dapat membuat mata kuliah
        created = self.json_request(
            'POST',
            '/api/v1/courses/',
            {
                'code': 'A11.99901',
                'name': 'Pemrograman Microservices',
                'description': 'REST & gRPC dengan Python',
                'credits': 3,
                'semester': 6,
                'price': 42000,
            },
            token=self.teacher_token,
        )
        self.assertEqual(created.status_code, 201)
        cid = created.json()['id']

        forbidden = self.json_request(
            'PATCH', f'/api/v1/courses/{cid}/', {'price': 1000}, token=self.student_token
        )
        self.assertEqual(forbidden.status_code, 403)

        updated = self.json_request(
            'PATCH', f'/api/v1/courses/{cid}/', {'price': 48000}, token=self.teacher_token
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()['price'], 48000)

        enroll = self.json_request('POST', f'/api/v1/courses/{cid}/enroll/', token=self.student_token)
        self.assertEqual(enroll.status_code, 201)

        # Mahasiswa tidak melihat daftar member detail pada course_detail; dosen pemilik melihatnya
        student_detail = self.json_request('GET', f'/api/v1/courses/{cid}/', token=self.student_token).json()
        self.assertFalse(student_detail['can_view_members'])
        self.assertNotIn('members', student_detail)
        self.assertTrue(student_detail['is_enrolled'])

        teacher_detail = self.json_request('GET', f'/api/v1/courses/{cid}/', token=self.teacher_token).json()
        self.assertTrue(teacher_detail['can_view_members'])
        self.assertEqual(len(teacher_detail['members']), 1)

        unenroll = self.json_request('DELETE', f'/api/v1/courses/{cid}/enroll/', token=self.student_token)
        self.assertEqual(unenroll.status_code, 200)

        deleted = self.json_request('DELETE', f'/api/v1/courses/{cid}/', token=self.teacher_token)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get(f'/api/v1/courses/{cid}/').status_code, 404)

    def test_campus_map_buildings_and_rooms_api(self):
        b_list = self.client.get('/api/v1/buildings/').json()
        self.assertGreaterEqual(b_list['count'], 7)
        self.assertIn('google_maps_url', b_list['results'][0])

        denied = self.json_request(
            'POST',
            '/api/v1/buildings/',
            {'code': 'GD-Z', 'name': 'Gedung Baru'},
            token=self.student_token,
        )
        self.assertEqual(denied.status_code, 403)

        added_b = self.json_request(
            'POST',
            '/api/v1/buildings/',
            {
                'code': 'GD-I',
                'name': 'Gedung Inovasi & Inkubator',
                'category': 'lab',
                'floors': 4,
                'latitude': -6.9825,
                'longitude': 110.4093,
            },
            token=self.admin_token,
        )
        self.assertEqual(added_b.status_code, 201)
        bid = added_b.json()['id']

        added_r = self.json_request(
            'POST',
            '/api/v1/rooms/',
            {'building_id': bid, 'code': 'I.2.1', 'name': 'Lab Startup', 'floor': 2, 'capacity': 30, 'room_type': 'lab'},
            token=self.admin_token,
        )
        self.assertEqual(added_r.status_code, 201)

    def test_schedule_api_clash_detection_and_calendar_events(self):
        pss_course = Course.objects.get(name='Pemrograman Sisi Server')
        room_h45 = CampusRoom.objects.get(code='H.4.5')

        clash_resp = self.json_request(
            'POST',
            '/api/v1/schedules/',
            {
                'course_id': pss_course.pk,
                'room_id': room_h45.pk,
                'day_of_week': 1,
                'start_time': '09:00',
                'end_time': '10:30',
                'session_type': 'lecture',
            },
            token=self.teacher_token,
        )
        self.assertEqual(clash_resp.status_code, 400)
        self.assertIn('bentrok', clash_resp.json()['detail'].lower())

        ok_resp = self.json_request(
            'POST',
            '/api/v1/schedules/',
            {
                'course_id': pss_course.pk,
                'room_id': room_h45.pk,
                'day_of_week': 6,
                'start_time': '09:00',
                'end_time': '10:40',
                'session_type': 'responsi',
            },
            token=self.teacher_token,
        )
        self.assertEqual(ok_resp.status_code, 201)

        # Mahasiswa tidak diizinkan membuat agenda kampus -> 403
        mhs_ev = self.json_request(
            'POST',
            '/api/v1/events/',
            {
                'title': 'Agenda Ilegal Mhs',
                'event_type': 'exam',
                'start_date': '2026-12-24T09:00:00+07:00',
                'end_date': '2026-12-24T11:00:00+07:00',
            },
            token=self.student_token,
        )
        self.assertEqual(mhs_ev.status_code, 403)

        ev_resp = self.json_request(
            'POST',
            '/api/v1/events/',
            {
                'title': 'Simulasi Presentasi UAS',
                'event_type': 'exam',
                'course_id': pss_course.pk,
                'start_date': '2026-12-24T09:00:00+07:00',
                'end_date': '2026-12-24T11:00:00+07:00',
                'is_important': True,
            },
            token=self.teacher_token,
        )
        self.assertEqual(ev_resp.status_code, 201)

    def test_personal_study_tasks_user_isolation(self):
        self.assertEqual(self.client.get('/api/v1/tasks/').status_code, 401)

        t_resp = self.json_request(
            'POST',
            '/api/v1/tasks/',
            {'title': 'Target Rahasia Siswa1', 'priority': 'high', 'status': 'todo'},
            token=self.student_token,
        )
        self.assertEqual(t_resp.status_code, 201)
        tid = t_resp.json()['id']

        other_access = self.json_request(
            'PATCH', f'/api/v1/tasks/{tid}/', {'status': 'done'}, token=self.teacher_token
        )
        self.assertEqual(other_access.status_code, 403)

        own_update = self.json_request(
            'PATCH', f'/api/v1/tasks/{tid}/', {'status': 'done'}, token=self.student_token
        )
        self.assertEqual(own_update.status_code, 200)
        self.assertEqual(own_update.json()['status'], 'done')


class ThrottlingPaginationFilteringSortingTests(BaseApiTestCase):
    """Ruang Lingkup 4: Pengujian Throttling (429), Pagination, Filtering, dan Sorting."""

    def setUp(self):
        super().setUp()
        call_command('seed_campus', verbosity=0)

    def test_pagination_filtering_and_sorting(self):
        p1 = self.client.get('/api/v1/courses/?page=1&page_size=2&ordering=-price').json()
        self.assertEqual(p1['count'], 6)
        self.assertEqual(p1['page'], 1)
        self.assertEqual(p1['page_size'], 2)
        self.assertEqual(p1['total_pages'], 3)
        self.assertEqual(len(p1['results']), 2)
        self.assertIsNotNone(p1['next'])
        self.assertIsNone(p1['previous'])
        self.assertGreaterEqual(p1['results'][0]['price'], p1['results'][1]['price'])

        p2 = self.client.get(p1['next']).json()
        self.assertEqual(p2['page'], 2)
        self.assertIsNotNone(p2['previous'])

        bad_sort = self.client.get('/api/v1/courses/?ordering=invalid_column')
        self.assertEqual(bad_sort.status_code, 400)
        self.assertEqual(bad_sort.json()['error'], 'invalid_ordering')

        sem4 = self.client.get('/api/v1/courses/?semester=4&min_price=32000').json()
        self.assertEqual(sem4['count'], 1)
        self.assertEqual(sem4['results'][0]['name'], 'Pemrograman Sisi Server')

        labs = self.client.get('/api/v1/buildings/?category=lab').json()
        self.assertEqual(labs['count'], 1)
        self.assertEqual(labs['results'][0]['code'], 'GD-D')

        monday = self.client.get('/api/v1/schedules/?day=1').json()
        self.assertTrue(all(item['day_of_week'] == 1 for item in monday['results']))

        exams = self.client.get('/api/v1/events/?event_type=exam&important=true').json()
        self.assertGreaterEqual(exams['count'], 2)
        self.assertTrue(all(ev['event_type'] == 'exam' and ev['is_important'] for ev in exams['results']))

    @override_settings(API_THROTTLE_RATES={'anon': (3, 60), 'user': (5, 60), 'auth': (2, 60)})
    def test_rate_limit_throttling_headers_and_429_response(self):
        cache.clear()
        for expected_remaining in (2, 1, 0):
            resp = self.client.get('/api/v1/courses/')
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['X-RateLimit-Limit'], '3')
            self.assertEqual(resp['X-RateLimit-Remaining'], str(expected_remaining))

        blocked = self.client.get('/api/v1/courses/')
        self.assertEqual(blocked.status_code, 429)
        self.assertIn('Retry-After', blocked)
        self.assertEqual(blocked.json()['error'], 'rate_limit_exceeded')

        self.json_request('POST', '/api/v1/auth/login/', {'username': 'siswa1', 'password': 'x'})
        self.json_request('POST', '/api/v1/auth/login/', {'username': 'siswa1', 'password': 'x'})
        auth_blocked = self.json_request('POST', '/api/v1/auth/login/', {'username': 'siswa1', 'password': 'x'})
        self.assertEqual(auth_blocked.status_code, 429)


class RoleBasedAccessControlTests(BaseApiTestCase):
    """Pengujian penuh RBAC (Login Gate, Guest, Mahasiswa, Dosen, Admin) di Frontend & Backend."""

    def setUp(self):
        super().setUp()
        call_command('seed_campus', verbosity=0)

    def test_unauthenticated_visitor_is_redirected_to_login_and_invalid_login_fails(self):
        resp = self.client.get('/', HTTP_ACCEPT='text/html')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/login/', resp['Location'])

        # Login salah ditolak dengan HTTP 401 dan pesan kesalahan
        bad = self.client.post('/login/', {'username': 'siswa1', 'password': 'password_salah'})
        self.assertEqual(bad.status_code, 401)
        self.assertContains(bad, 'Username atau password salah', status_code=401)

    def test_guest_mode_limited_to_academic_and_campus_only(self):
        enter_guest = self.client.post('/login/guest/')
        self.assertEqual(enter_guest.status_code, 302)
        self.assertEqual(enter_guest['Location'], '/')

        # Halaman Akademik & Kampus -> 200 OK
        for allowed in ['/', '/campus-map/', '/calendar/', '/all-courses/', '/materials/']:
            r = self.client.get(allowed, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 200, msg=f'Guest seharusnya dapat mengakses {allowed}')
            self.assertNotContains(r, '/profiling/')
            self.assertNotContains(r, '/course-stat/')
            self.assertNotContains(r, '/api-playground/')

        # Guest bisa melihat daftar materi, tetapi link lampiran & video disensor oleh backend
        guest_mats = self.client.get('/api/materials/').json()
        self.assertTrue(guest_mats['locked'])
        self.assertGreaterEqual(len(guest_mats['materials']), 5)
        self.assertTrue(all(m['video'] is None and m['file'] is None and m['locked'] for m in guest_mats['materials']))

        guest_v1_mats = self.client.get('/api/v1/materials/').json()
        self.assertTrue(all(m['video_url'] is None and m['file_url'] is None and m['locked'] for m in guest_v1_mats['results']))

        # Komunitas, Profil, Target Belajar, Statistik, ORM, Developer -> 403 Forbidden
        for forbidden in [
            '/profile/', '/study-planner/', '/users/', '/course-members/',
            '/teacher-insights/', '/course-stat/', '/user-stats/', '/profiling/',
            '/api-playground/', '/api/docs/', '/api/people/', '/api/course-stat/',
            '/api/query-comparison/',
        ]:
            r = self.client.get(forbidden, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 403, msg=f'Guest harus ditolak (403) pada {forbidden}')

    def test_student_rbac_and_profile_own_courses(self):
        login_resp = self.client.post('/login/', {'username': 'siswa1', 'password': 'DemoPss2026!'})
        self.assertEqual(login_resp.status_code, 302)

        # Akademik, Kampus, Target Belajar, & Profil Saya -> 200 OK
        for allowed in ['/', '/campus-map/', '/calendar/', '/all-courses/', '/materials/', '/study-planner/', '/profile/']:
            r = self.client.get(allowed, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 200, msg=f'Mahasiswa seharusnya dapat mengakses {allowed}')
            self.assertNotContains(r, '/profiling/')
            self.assertNotContains(r, '/course-stat/')
            self.assertNotContains(r, '/api-playground/')

        # Komunitas, Daftar Mahasiswa Lain, Statistik, ORM, Developer -> 403 Forbidden
        for forbidden in [
            '/users/', '/course-members/', '/teacher-insights/',
            '/course-stat/', '/user-stats/', '/profiling/',
            '/api-playground/', '/api/docs/',
            '/api/people/', '/api/course-members/', '/api/course-stat/',
            '/api/user-stats/', '/api/query-comparison/', '/api/v1/my-students/',
            '/api/v1/openapi.json',
        ]:
            r = self.client.get(forbidden, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 403, msg=f'Mahasiswa harus ditolak (403) pada {forbidden}')

        # Endpoint data Akademik & Kampus untuk Mata Kuliah, Materi, Peta, Kalender -> 200 OK bagi Mahasiswa
        for api_allowed in ['/api/catalog/', '/api/materials/', '/api/v1/summary/', '/api/v1/courses/', '/api/v1/materials/']:
            r = self.client.get(api_allowed)
            self.assertEqual(r.status_code, 200, msg=f'Mahasiswa harus dapat memuat {api_allowed}')
        self.assertGreaterEqual(len(self.client.get('/api/catalog/').json()['courses']), 6)
        mhs_mats = self.client.get('/api/materials/').json()
        self.assertFalse(mhs_mats['locked'])
        self.assertGreaterEqual(len(mhs_mats['materials']), 5)
        self.assertTrue(any(m['video'] for m in mhs_mats['materials']))

        # Profil pribadi mengembalikan role student & kelas yang diikuti siswa1
        me = self.client.get('/api/v1/auth/me/').json()
        self.assertEqual(me['role'], 'student')
        self.assertGreaterEqual(len(me['enrolled_courses']), 3)

    def test_teacher_sees_only_own_course_students_and_blocked_from_admin_tools(self):
        # pengajar2 mengampu Basis Data (siswa1, siswa4) & Arsitektur Cloud (siswa1), TIDAK mengampu siswa2/siswa3
        login_resp = self.client.post('/login/', {'username': 'pengajar2', 'password': 'DemoPss2026!'})
        self.assertEqual(login_resp.status_code, 302)

        for allowed in ['/', '/campus-map/', '/calendar/', '/all-courses/', '/materials/', '/profile/', '/users/', '/course-members/', '/teacher-insights/']:
            r = self.client.get(allowed, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 200, msg=f'Dosen seharusnya dapat mengakses {allowed}')
            self.assertNotContains(r, '/profiling/')
            self.assertNotContains(r, '/course-stat/')
            self.assertNotContains(r, '/api-playground/')

        # Menu Pengguna (/api/people/) & /api/v1/my-students/ HANYA mengembalikan mahasiswa di kelas pengajar2!
        people_data = self.client.get('/api/people/').json()
        self.assertEqual(people_data['scope'], 'teacher_students')
        usernames = {u['username'] for u in people_data['users']}
        self.assertEqual(usernames, {'siswa1', 'siswa4'})
        self.assertNotIn('siswa2', usernames)
        self.assertNotIn('siswa3', usernames)

        my_students = self.client.get('/api/v1/my-students/').json()
        api_usernames = {row['username'] for row in my_students['results']}
        self.assertEqual(api_usernames, {'siswa1', 'siswa4'})

        # Peserta kelas (/api/course-members/) hanya memuat kelas milik pengajar2
        members_data = self.client.get('/api/course-members/?optimized=1').json()
        course_names = {c['name'] for c in members_data}
        self.assertEqual(course_names, {'Basis Data', 'Arsitektur Cloud & Keamanan API'})

        # Tidak boleh melihat daftar matkul dosen lain
        pengajar1 = User.objects.get(username='pengajar1')
        self.assertEqual(self.client.get(f'/api/user-courses/{pengajar1.pk}/').status_code, 403)

        # Statistik Sistem, Optimasi ORM, API Playground & Swagger Docs -> 403 Forbidden bagi Dosen!
        for admin_only in [
            '/course-stat/', '/user-stats/', '/profiling/', '/api-playground/', '/api/docs/',
            '/api/course-stat/', '/api/user-stats/', '/api/query-comparison/', '/api/v1/openapi.json',
        ]:
            r = self.client.get(admin_only, HTTP_ACCEPT='text/html')
            self.assertEqual(r.status_code, 403, msg=f'Dosen harus ditolak (403) pada {admin_only}')

        # Profil Dosen menampilkan kelas yang diampu
        me = self.client.get('/api/v1/auth/me/').json()
        self.assertEqual(me['role'], 'teacher')
        self.assertEqual({c['name'] for c in me['teaching_courses']}, {'Basis Data', 'Arsitektur Cloud & Keamanan API'})

    def test_teacher_enrolling_in_course_becomes_teacher_and_replaces_previous_teacher(self):
        # pengajar1 mengambil alih mata kuliah 'Basis Data' yang sebelumnya diampu pengajar2
        basis_data = Course.objects.get(name='Basis Data')
        pengajar1 = User.objects.get(username='pengajar1')
        # Simulasikan jika sebelumnya sempat ada record CourseMember lama -> harus ikut dibersihkan
        CourseMember.objects.create(course_id=basis_data, user_id=pengajar1, roles='std')

        self.client.post('/login/', {'username': 'pengajar1', 'password': 'DemoPss2026!'})
        resp = self.client.post(f'/api/v1/courses/{basis_data.pk}/enroll/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['assigned_as_teacher'])
        self.assertFalse(data['enrolled'])
        self.assertIn('Siti Rahmawati', data['previous_teacher'])

        basis_data.refresh_from_db()
        self.assertEqual(basis_data.teacher_id, pengajar1.pk)
        self.assertFalse(CourseMember.objects.filter(course_id=basis_data, user_id=pengajar1).exists())

    def test_admin_has_full_access_including_stats_orm_docs_and_csrf(self):
        login_resp = self.client.post('/login/', {'username': 'admin', 'password': 'AdminUas2026!'})
        self.assertEqual(login_resp.status_code, 302)

        for route in [
            '/', '/campus-map/', '/calendar/', '/all-courses/', '/materials/',
            '/study-planner/', '/profile/', '/users/', '/course-members/',
            '/teacher-insights/', '/course-stat/', '/profiling/', '/api-playground/', '/api/docs/',
        ]:
            resp = self.client.get(route, HTTP_ACCEPT='text/html')
            self.assertEqual(resp.status_code, 200, msg=f'Admin seharusnya dapat mengakses {route}')

        # Admin melihat semua pengguna dan skema OpenAPI 3.0.3
        people_data = self.client.get('/api/people/').json()
        self.assertEqual(people_data['scope'], 'all_users')
        self.assertGreaterEqual(len(people_data['users']), 7)

        schema = self.client.get('/api/v1/openapi.json').json()
        self.assertEqual(schema['openapi'], '3.0.3')
        self.assertIn('BearerAuth', schema['components']['securitySchemes'])

        # Admin dapat menjalankan Optimasi ORM & Statistik
        self.assertEqual(self.client.get('/api/query-comparison/').status_code, 200)
        self.assertEqual(self.client.get('/api/course-stat/').status_code, 200)

        # Logout mengembalikan sesi ke /login/
        logout_resp = self.client.post('/logout/')
        self.assertEqual(logout_resp.status_code, 302)
        self.assertIn('/login/', logout_resp['Location'])
        self.assertEqual(self.client.get('/', HTTP_ACCEPT='text/html').status_code, 302)

        # Proteksi CSRF tetap aktif pada form login
        csrf_client = Client(enforce_csrf_checks=True)
        failure = csrf_client.post('/login/', {'username': 'x', 'password': 'x'})
        self.assertEqual(failure.status_code, 403)
