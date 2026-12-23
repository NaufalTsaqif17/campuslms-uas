from django.shortcuts import render
from .api_utils import api_endpoint
from .permissions import ADMIN_ONLY, portal_access_required


def _pagination_params(extra_params=None):
    base = [
        {'name': 'page', 'in': 'query', 'schema': {'type': 'integer', 'default': 1}, 'description': 'Nomor halaman'},
        {'name': 'page_size', 'in': 'query', 'schema': {'type': 'integer', 'default': 10}, 'description': 'Jumlah data per halaman (maks 100)'},
        {'name': 'search', 'in': 'query', 'schema': {'type': 'string'}, 'description': 'Kata kunci pencarian teks'},
        {'name': 'ordering', 'in': 'query', 'schema': {'type': 'string'}, 'description': 'Pengurutan field (awali tanda - untuk menurun, mis. -price)'},
    ]
    if extra_params:
        base.extend(extra_params)
    return base


@api_endpoint(methods=('GET',), auth_required=True, allowed_roles=ADMIN_ONLY)
def openapi_schema_view(request):
    server_url = request.build_absolute_uri('/').rstrip('/')
    return {
        'openapi': '3.0.3',
        'info': {
            'title': 'CampusLMS REST API — Proyek 3 Mandiri (UAS PSS)',
            'version': '1.0.0',
            'description': (
                'Dokumentasi resmi RESTful API CampusLMS untuk Proyek 3 Mandiri UAS Pemrograman Sisi Server. '
                'Mendukung Autentikasi JWT (HS256), Rate-Limit Throttling, Pagination, Filtering, Sorting, '
                'Peta Gedung & Ruang Kampus, Jadwal & Kalender Mata Kuliah, serta Target Belajar Mahasiswa.'
            ),
        },
        'servers': [{'url': server_url, 'description': 'Server Aktif'}],
        'components': {
            'securitySchemes': {
                'BearerAuth': {
                    'type': 'http',
                    'scheme': 'bearer',
                    'bearerFormat': 'JWT',
                    'description': 'Masukkan access_token hasil dari POST /api/v1/auth/login/',
                }
            },
            'schemas': {
                'LoginRequest': {
                    'type': 'object',
                    'required': ['username', 'password'],
                    'properties': {
                        'username': {'type': 'string', 'example': 'siswa1'},
                        'password': {'type': 'string', 'example': 'DemoPss2026!'},
                    },
                },
                'RegisterRequest': {
                    'type': 'object',
                    'required': ['username', 'password'],
                    'properties': {
                        'username': {'type': 'string', 'example': 'mhs_baru'},
                        'password': {'type': 'string', 'example': 'Kampus2026!'},
                        'email': {'type': 'string', 'example': 'mhs@campus.ac.id'},
                        'first_name': {'type': 'string', 'example': 'Bima'},
                        'last_name': {'type': 'string', 'example': 'Pratama'},
                    },
                },
                'CourseInput': {
                    'type': 'object',
                    'required': ['name'],
                    'properties': {
                        'code': {'type': 'string', 'example': 'A11.54601'},
                        'name': {'type': 'string', 'example': 'Sistem Terdistribusi'},
                        'description': {'type': 'string', 'example': 'Arsitektur microservices & message broker'},
                        'credits': {'type': 'integer', 'example': 3},
                        'semester': {'type': 'integer', 'example': 6},
                        'price': {'type': 'integer', 'example': 35000},
                    },
                },
                'ScheduleInput': {
                    'type': 'object',
                    'required': ['course_id', 'day_of_week', 'start_time', 'end_time'],
                    'properties': {
                        'course_id': {'type': 'integer', 'example': 1},
                        'room_id': {'type': 'integer', 'example': 1},
                        'day_of_week': {'type': 'integer', 'example': 2, 'description': '1=Senin .. 7=Minggu'},
                        'start_time': {'type': 'string', 'example': '08:40'},
                        'end_time': {'type': 'string', 'example': '10:20'},
                        'session_type': {'type': 'string', 'enum': ['lecture', 'lab', 'responsi']},
                        'notes': {'type': 'string', 'example': 'Pertemuan Mingguan'},
                    },
                },
                'EventInput': {
                    'type': 'object',
                    'required': ['title', 'start_date', 'end_date'],
                    'properties': {
                        'title': {'type': 'string', 'example': 'Ujian Akhir Semester PSS'},
                        'description': {'type': 'string', 'example': 'Presentasi & Demo Live Hosting'},
                        'event_type': {'type': 'string', 'enum': ['exam', 'assignment', 'seminar', 'holiday', 'announcement']},
                        'course_id': {'type': 'integer', 'nullable': True, 'example': 1},
                        'building_id': {'type': 'integer', 'nullable': True, 'example': 1},
                        'start_date': {'type': 'string', 'format': 'date-time', 'example': '2026-12-22T09:00:00+07:00'},
                        'end_date': {'type': 'string', 'format': 'date-time', 'example': '2026-12-22T11:30:00+07:00'},
                        'is_important': {'type': 'boolean', 'example': True},
                    },
                },
                'StudyTaskInput': {
                    'type': 'object',
                    'required': ['title'],
                    'properties': {
                        'title': {'type': 'string', 'example': 'Selesaikan koleksi uji Postman'},
                        'notes': {'type': 'string', 'example': 'Cek endpoint Auth, Filter, Sort, dan Throttling'},
                        'course_id': {'type': 'integer', 'nullable': True, 'example': 1},
                        'due_date': {'type': 'string', 'format': 'date', 'example': '2026-12-21'},
                        'priority': {'type': 'string', 'enum': ['low', 'medium', 'high']},
                        'status': {'type': 'string', 'enum': ['todo', 'in_progress', 'done']},
                    },
                },
            },
        },
        'paths': {
            '/api/v1/health/': {
                'get': {
                    'tags': ['System'],
                    'summary': 'Healthcheck layanan & fitur API',
                    'responses': {'200': {'description': 'Layanan berjalan normal'}},
                }
            },
            '/api/v1/summary/': {
                'get': {
                    'tags': ['System'],
                    'summary': 'Ringkasan statistik kampus, jadwal hari ini & agenda terdekat',
                    'responses': {'200': {'description': 'Ringkasan data kampus'}},
                }
            },
            '/api/v1/auth/register/': {
                'post': {
                    'tags': ['Auth'],
                    'summary': 'Registrasi akun pengguna baru + terbitkan token JWT',
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/RegisterRequest'}}}},
                    'responses': {'201': {'description': 'Akun berhasil dibuat'}, '400': {'description': 'Validasi gagal'}, '429': {'description': 'Rate limit terlampaui'}},
                }
            },
            '/api/v1/auth/login/': {
                'post': {
                    'tags': ['Auth'],
                    'summary': 'Login pengguna untuk memperoleh Access & Refresh Token JWT',
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/LoginRequest'}}}},
                    'responses': {'200': {'description': 'Token JWT diterbitkan'}, '401': {'description': 'Kredensial salah'}, '429': {'description': 'Rate limit terlampaui'}},
                }
            },
            '/api/v1/auth/refresh/': {
                'post': {
                    'tags': ['Auth'],
                    'summary': 'Perbarui Access Token menggunakan Refresh Token',
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'type': 'object', 'properties': {'refresh_token': {'type': 'string'}}}}}},
                    'responses': {'200': {'description': 'Access token baru'}, '401': {'description': 'Refresh token tidak valid'}},
                }
            },
            '/api/v1/auth/logout/': {
                'post': {
                    'tags': ['Auth'],
                    'summary': 'Cabut (revoke) token JWT agar tidak bisa dipakai kembali',
                    'security': [{'BearerAuth': []}],
                    'responses': {'200': {'description': 'Logout berhasil'}, '401': {'description': 'Belum terautentikasi'}},
                }
            },
            '/api/v1/auth/me/': {
                'get': {
                    'tags': ['Auth'],
                    'summary': 'Profil & statistik pengguna yang sedang terautentikasi',
                    'security': [{'BearerAuth': []}],
                    'responses': {'200': {'description': 'Data profil pengguna'}, '401': {'description': 'Token tidak valid / tidak disertakan'}},
                }
            },
            '/api/v1/courses/': {
                'get': {
                    'tags': ['Courses'],
                    'summary': 'Daftar mata kuliah (mendukung Pagination, Filtering, Sorting)',
                    'parameters': _pagination_params([
                        {'name': 'semester', 'in': 'query', 'schema': {'type': 'integer'}},
                        {'name': 'credits', 'in': 'query', 'schema': {'type': 'integer'}},
                        {'name': 'min_price', 'in': 'query', 'schema': {'type': 'integer'}},
                        {'name': 'max_price', 'in': 'query', 'schema': {'type': 'integer'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar mata kuliah terpaginasi'}},
                },
                'post': {
                    'tags': ['Courses'],
                    'summary': 'Buat mata kuliah baru',
                    'security': [{'BearerAuth': []}],
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/CourseInput'}}}},
                    'responses': {'201': {'description': 'Mata kuliah berhasil dibuat'}, '401': {'description': 'Butuh autentikasi'}},
                },
            },
            '/api/v1/courses/{id}/': {
                'get': {
                    'tags': ['Courses'],
                    'summary': 'Detail mata kuliah beserta jadwal ruang, materi & peserta',
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'responses': {'200': {'description': 'Detail mata kuliah'}, '404': {'description': 'Tidak ditemukan'}},
                },
                'patch': {
                    'tags': ['Courses'],
                    'summary': 'Perbarui mata kuliah (hanya pengampu / Admin)',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'requestBody': {'content': {'application/json': {'schema': {'$ref': '#/components/schemas/CourseInput'}}}},
                    'responses': {'200': {'description': 'Berhasil diperbarui'}, '403': {'description': 'Bukan pengampu'}},
                },
                'delete': {
                    'tags': ['Courses'],
                    'summary': 'Hapus mata kuliah (hanya pengampu / Admin)',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'responses': {'200': {'description': 'Berhasil dihapus'}, '403': {'description': 'Bukan pengampu'}},
                },
            },
            '/api/v1/courses/{id}/enroll/': {
                'post': {
                    'tags': ['Courses'],
                    'summary': 'Daftarkan pengguna saat ini ke mata kuliah',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'responses': {'201': {'description': 'Terdaftar'}, '200': {'description': 'Sudah terdaftar'}},
                },
                'delete': {
                    'tags': ['Courses'],
                    'summary': 'Batalkan pendaftaran mata kuliah',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'responses': {'200': {'description': 'Berhasil keluar'}},
                },
            },
            '/api/v1/buildings/': {
                'get': {
                    'tags': ['Campus Map'],
                    'summary': 'Daftar gedung & fasilitas kampus beserta koordinat peta & ruangan',
                    'parameters': _pagination_params([
                        {'name': 'category', 'in': 'query', 'schema': {'type': 'string', 'enum': ['academic', 'lab', 'library', 'admin', 'facility']}},
                        {'name': 'min_floors', 'in': 'query', 'schema': {'type': 'integer'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar gedung kampus'}},
                },
                'post': {
                    'tags': ['Campus Map'],
                    'summary': 'Tambah gedung kampus baru (khusus Admin/Staff)',
                    'security': [{'BearerAuth': []}],
                    'responses': {'201': {'description': 'Gedung dibuat'}, '403': {'description': 'Khusus Admin'}},
                },
            },
            '/api/v1/rooms/': {
                'get': {
                    'tags': ['Campus Map'],
                    'summary': 'Daftar ruang kelas & laboratorium kampus',
                    'parameters': _pagination_params([
                        {'name': 'building_code', 'in': 'query', 'schema': {'type': 'string', 'example': 'GD-H'}},
                        {'name': 'room_type', 'in': 'query', 'schema': {'type': 'string', 'enum': ['classroom', 'lab', 'auditorium', 'discussion']}},
                        {'name': 'min_capacity', 'in': 'query', 'schema': {'type': 'integer'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar ruangan'}},
                }
            },
            '/api/v1/schedules/': {
                'get': {
                    'tags': ['Calendar & Schedules'],
                    'summary': 'Jadwal mingguan mata kuliah beserta lokasi ruang & gedung',
                    'parameters': _pagination_params([
                        {'name': 'day', 'in': 'query', 'schema': {'type': 'integer', 'description': '1=Senin .. 7=Minggu'}},
                        {'name': 'course_id', 'in': 'query', 'schema': {'type': 'integer'}},
                        {'name': 'building_code', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'session_type', 'in': 'query', 'schema': {'type': 'string'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar jadwal kuliah'}},
                },
                'post': {
                    'tags': ['Calendar & Schedules'],
                    'summary': 'Tambah jadwal kuliah baru (otomatis validasi anti-bentrok ruangan)',
                    'security': [{'BearerAuth': []}],
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/ScheduleInput'}}}},
                    'responses': {'201': {'description': 'Jadwal dibuat'}, '400': {'description': 'Ruangan bentrok di jam yang sama'}},
                },
            },
            '/api/v1/events/': {
                'get': {
                    'tags': ['Calendar & Schedules'],
                    'summary': 'Agenda kalender akademik, jadwal UTS/UAS, deadline tugas & seminar',
                    'parameters': _pagination_params([
                        {'name': 'event_type', 'in': 'query', 'schema': {'type': 'string', 'enum': ['exam', 'assignment', 'seminar', 'holiday', 'announcement']}},
                        {'name': 'month', 'in': 'query', 'schema': {'type': 'string', 'example': '2026-12'}},
                        {'name': 'important', 'in': 'query', 'schema': {'type': 'boolean'}},
                        {'name': 'upcoming', 'in': 'query', 'schema': {'type': 'boolean'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar agenda kalender'}},
                },
                'post': {
                    'tags': ['Calendar & Schedules'],
                    'summary': 'Buat agenda kalender akademik / tugas baru',
                    'security': [{'BearerAuth': []}],
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/EventInput'}}}},
                    'responses': {'201': {'description': 'Agenda dibuat'}},
                },
            },
            '/api/v1/materials/': {
                'get': {
                    'tags': ['Materials'],
                    'summary': 'Daftar materi belajar per mata kuliah',
                    'parameters': _pagination_params([
                        {'name': 'course_id', 'in': 'query', 'schema': {'type': 'integer'}},
                    ]),
                    'responses': {'200': {'description': 'Daftar materi'}},
                }
            },
            '/api/v1/tasks/': {
                'get': {
                    'tags': ['Study Tasks'],
                    'summary': 'Daftar target belajar pribadi milik pengguna yang login',
                    'security': [{'BearerAuth': []}],
                    'parameters': _pagination_params([
                        {'name': 'status', 'in': 'query', 'schema': {'type': 'string', 'enum': ['todo', 'in_progress', 'done']}},
                        {'name': 'priority', 'in': 'query', 'schema': {'type': 'string', 'enum': ['low', 'medium', 'high']}},
                    ]),
                    'responses': {'200': {'description': 'Daftar target belajar'}, '401': {'description': 'Wajib login'}},
                },
                'post': {
                    'tags': ['Study Tasks'],
                    'summary': 'Tambah target belajar pribadi baru',
                    'security': [{'BearerAuth': []}],
                    'requestBody': {'required': True, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StudyTaskInput'}}}},
                    'responses': {'201': {'description': 'Target belajar dibuat'}},
                },
            },
            '/api/v1/tasks/{id}/': {
                'patch': {
                    'tags': ['Study Tasks'],
                    'summary': 'Ubah status / detail target belajar milik sendiri',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'requestBody': {'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StudyTaskInput'}}}},
                    'responses': {'200': {'description': 'Target diperbarui'}, '403': {'description': 'Milik pengguna lain'}},
                },
                'delete': {
                    'tags': ['Study Tasks'],
                    'summary': 'Hapus target belajar milik sendiri',
                    'security': [{'BearerAuth': []}],
                    'parameters': [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                    'responses': {'200': {'description': 'Target dihapus'}},
                },
            },
        },
    }


@portal_access_required(ADMIN_ONLY)
def swagger_ui_view(request):
    return render(request, 'core/api_docs.html')
