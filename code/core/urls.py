from django.urls import path
from . import views

urlpatterns = [
    # Gerbang Autentikasi (Login, Register, Mode Guest, Logout)
    path('login/', views.login_page, name='login'),
    path('login/guest/', views.guest_login_view, name='login-guest'),
    path('register/', views.register_page, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # Portal Utama (Akademik & Kampus)
    path('', views.home, name='home'),
    path('core/', views.home),
    path('campus-map/', views.screen, {'section': 'campus_map'}, name='campus-map'),
    path('calendar/', views.screen, {'section': 'calendar'}, name='calendar'),
    path('materials/', views.screen, {'section': 'materials'}, name='materials'),

    # Menu Pengguna Terautentikasi (Mahasiswa, Dosen, Admin)
    path('profile/', views.screen, {'section': 'profile'}, name='profile'),
    path('study-planner/', views.screen, {'section': 'planner'}, name='study-planner'),

    # Komunitas & Insight Kelas (Khusus Dosen & Admin)
    path('teacher-insights/', views.screen, {'section': 'teacher_insights'}, name='teacher-insights'),
    path('user-courses/', views.screen, {'section': 'members'}),
    path('users/', views.users, name='users'),
    path('all-courses/', views.all_courses, name='all-courses'),
    path('course-members/', views.course_members, name='course-members'),
    path('user-courses/<int:pk>/', views.user_courses),

    # Statistik Keseluruhan, Optimasi ORM & Developer (KHUSUS ADMIN)
    path('statistik-api/', views.screen, {'section': 'statistics'}),
    path('statistik/', views.screen, {'section': 'statistics'}),
    path('profiling/', views.screen, {'section': 'profiling'}, name='profiling'),
    path('api-playground/', views.screen, {'section': 'playground'}, name='api-playground'),
    path('course-stat/', views.course_stat, name='course-stat'),
    path('courses-member-stat/', views.course_member_stat),
    path('user-stats/', views.user_stats, name='user-stats'),

    # JSON Endpoints Dashboard Web (Tetap Dilindungi RBAC Backend)
    path('api/catalog/', views.catalog),
    path('api/people/', views.people),
    path('api/teacher-insights/', views.teacher_insights),
    path('api/materials/', views.materials),
    path('api/query-comparison/', views.query_comparison),
    path('api/users/', views.users),
    path('api/all-courses/', views.all_courses),
    path('api/course-members/', views.course_members),
    path('api/user-courses/<int:pk>/', views.user_courses),
    path('api/course-stat/', views.course_stat),
    path('api/courses-member-stat/', views.course_member_stat),
    path('api/user-stats/', views.user_stats),
]
