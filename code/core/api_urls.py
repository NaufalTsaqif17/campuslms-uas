from django.urls import path
from . import api_docs, api_views

urlpatterns = [
    # Health, Summary & OpenAPI Schema
    path('health/', api_views.health_view, name='api-health'),
    path('summary/', api_views.summary_view, name='api-summary'),
    path('openapi.json', api_docs.openapi_schema_view, name='api-openapi'),

    # Autentikasi JWT (AUTH)
    path('auth/register/', api_views.auth_register_view, name='api-auth-register'),
    path('auth/login/', api_views.auth_login_view, name='api-auth-login'),
    path('auth/refresh/', api_views.auth_refresh_view, name='api-auth-refresh'),
    path('auth/logout/', api_views.auth_logout_view, name='api-auth-logout'),
    path('auth/me/', api_views.auth_me_view, name='api-auth-me'),

    # Mata Kuliah (Courses) & Pendaftaran
    path('courses/', api_views.courses_list_create, name='api-courses'),
    path('courses/<int:pk>/', api_views.course_detail, name='api-course-detail'),
    path('courses/<int:pk>/enroll/', api_views.course_enroll, name='api-course-enroll'),

    # Peta Kampus: Gedung & Ruangan
    path('buildings/', api_views.buildings_list_create, name='api-buildings'),
    path('buildings/<int:pk>/', api_views.building_detail, name='api-building-detail'),
    path('rooms/', api_views.rooms_list_create, name='api-rooms'),
    path('rooms/<int:pk>/', api_views.room_detail, name='api-room-detail'),

    # Jadwal Kuliah Mingguan & Kalender Akademik
    path('schedules/', api_views.schedules_list_create, name='api-schedules'),
    path('schedules/<int:pk>/', api_views.schedule_detail, name='api-schedule-detail'),
    path('events/', api_views.events_list_create, name='api-events'),
    path('events/<int:pk>/', api_views.event_detail, name='api-event-detail'),

    # Materi Belajar & Diskusi
    path('materials/', api_views.materials_list_create, name='api-materials'),
    path('materials/<int:pk>/comments/', api_views.material_comments, name='api-material-comments'),

    # Target Belajar Pribadi (Terproteksi Auth)
    path('tasks/', api_views.tasks_list_create, name='api-tasks'),
    path('tasks/<int:pk>/', api_views.task_detail, name='api-task-detail'),

    # Daftar Mahasiswa Kelas yang Diampu (Khusus Dosen & Admin)
    path('my-students/', api_views.my_students_view, name='api-my-students'),
]
