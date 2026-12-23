from time import perf_counter

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.db import connection
from django.db.models import Avg, Count, Max, Min
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.test.utils import CaptureQueriesContext
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Course, CourseContent, CourseMember, CourseSchedule
from .permissions import (
    ADMIN_ONLY,
    ALL_ROLES,
    AUTHENTICATED_ROLES,
    ROLE_ADMIN,
    ROLE_GUEST,
    ROLE_TEACHER,
    TEACHER_OR_ADMIN,
    access_denied_response,
    ensure_default_groups,
    get_teacher_student_ids,
    portal_access_required,
)
from .presentation import browser_page, page
from .queries import course_rows, member_rows


# ---------------------------------------------------------------------------
# Sistem Login, Register, Guest Mode & Logout
# ---------------------------------------------------------------------------

def _safe_next_url(request, candidate: str | None) -> str:
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return '/'


def login_page(request):
    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.method == 'GET':
        if request.user.is_authenticated:
            return redirect(_safe_next_url(request, next_url))
        info_message = 'Anda telah keluar dari sesi.' if request.GET.get('logged_out') == '1' else ''
        return render(request, 'core/login.html', {'next': next_url, 'info_message': info_message})

    username = (request.POST.get('username') or '').strip()
    password = request.POST.get('password') or ''
    remember_me = request.POST.get('remember_me') == '1'

    if not username or not password:
        return render(
            request,
            'core/login.html',
            {
                'error': 'Username dan password wajib diisi.',
                'username_value': username,
                'next': next_url,
            },
            status=400,
        )

    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active:
        return render(
            request,
            'core/login.html',
            {
                'error': 'Username atau password salah. Silakan periksa kembali data login Anda.',
                'username_value': username,
                'next': next_url,
            },
            status=401,
        )

    request.session.pop('guest_mode', None)
    auth_login(request, user)
    request.session.set_expiry(30 * 86400 if remember_me else 0)
    return redirect(_safe_next_url(request, next_url))


def guest_login_view(request):
    if request.method != 'POST':
        return redirect('login')
    if request.user.is_authenticated:
        auth_logout(request)
    request.session['guest_mode'] = True
    request.session.set_expiry(0)
    return redirect('/')


def register_page(request):
    if request.method == 'GET':
        if request.user.is_authenticated:
            return redirect('/')
        return render(request, 'core/register.html')

    first_name = (request.POST.get('first_name') or '').strip()
    last_name = (request.POST.get('last_name') or '').strip()
    username = (request.POST.get('username') or '').strip()
    email = (request.POST.get('email') or '').strip()
    password = request.POST.get('password') or ''
    password_confirm = request.POST.get('password_confirm') or ''
    form_data = {'first_name': first_name, 'last_name': last_name, 'username': username, 'email': email}

    if len(username) < 3 or not username.replace('_', '').replace('.', '').replace('-', '').isalnum():
        return render(
            request,
            'core/register.html',
            {'error': 'Username minimal 3 karakter dan hanya boleh huruf, angka, titik, strip, atau garis bawah.', 'form': form_data},
            status=400,
        )
    if len(password) < 8:
        return render(
            request,
            'core/register.html',
            {'error': 'Password minimal harus 8 karakter.', 'form': form_data},
            status=400,
        )
    if password != password_confirm:
        return render(
            request,
            'core/register.html',
            {'error': 'Konfirmasi password tidak cocok.', 'form': form_data},
            status=400,
        )
    if User.objects.filter(username__iexact=username).exists():
        return render(
            request,
            'core/register.html',
            {'error': 'Username sudah digunakan. Silakan pilih username lain.', 'form': form_data},
            status=400,
        )

    _, mhs_group = ensure_default_groups()
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    user.groups.add(mhs_group)
    request.session.pop('guest_mode', None)
    auth_login(request, user)
    return redirect('/')


def logout_view(request):
    request.session.pop('guest_mode', None)
    if request.user.is_authenticated:
        auth_logout(request)
    return redirect('/login/?logged_out=1')


# ---------------------------------------------------------------------------
# Halaman Web Portal (Dilindungi Gerbang Login & RBAC)
# ---------------------------------------------------------------------------

def home(request):
    return page(request, 'dashboard')


def screen(request, section):
    return page(request, section)


# ---------------------------------------------------------------------------
# Endpoint Akademik & Kampus (Dapat diakses Guest, Mahasiswa, Dosen, Admin)
# ---------------------------------------------------------------------------

@browser_page('courses')
@portal_access_required(ALL_ROLES)
def all_courses(request):
    return JsonResponse(course_rows(request.GET.get('optimized') == '1'), safe=False)


@portal_access_required(ALL_ROLES)
def catalog(request):
    user = request.portal_user
    enrolled_ids = set()
    if user:
        enrolled_ids = set(
            CourseMember.objects.filter(user_id=user).values_list('course_id_id', flat=True)
        )
    courses = (
        Course.objects.select_related('teacher')
        .annotate(
            member_total=Count('coursemember', distinct=True),
            content_total=Count('coursecontent', distinct=True),
            schedule_total=Count('schedules', distinct=True),
        )
        .order_by('id')
    )
    return JsonResponse({
        'courses': [
            {
                'id': c.pk,
                'code': c.code,
                'name': c.name,
                'description': c.description,
                'credits': c.credits,
                'semester': c.semester,
                'price': c.price,
                'teacher': c.teacher.get_full_name() or c.teacher.username,
                'teacher_id': c.teacher_id,
                'member_count': c.member_total,
                'content_count': c.content_total,
                'schedule_count': c.schedule_total,
                'is_enrolled': c.pk in enrolled_ids,
                'is_mine': bool(user and c.teacher_id == user.pk),
                'image': c.image.url if c.image else None,
            }
            for c in courses
        ]
    })


@portal_access_required(ALL_ROLES)
def materials(request):
    is_guest = request.portal_role == ROLE_GUEST
    qs = CourseContent.objects.select_related('course_id').order_by('course_id', 'id')
    return JsonResponse({
        'locked': is_guest,
        'materials': [
            {
                'id': m.pk,
                'name': m.name,
                'description': m.description,
                'course': m.course_id.name,
                'course_id': m.course_id_id,
                'has_file': bool(m.file_attachment),
                'has_video': bool(m.video_url),
                'locked': is_guest,
                'file': None if is_guest else (m.file_attachment.url if m.file_attachment else None),
                'video': None if is_guest else m.video_url,
            }
            for m in qs
        ],
    })


# ---------------------------------------------------------------------------
# Komunitas & Insight Dosen (Hanya Dosen untuk kelasnya sendiri, & Admin semua)
# ---------------------------------------------------------------------------

@browser_page('members')
@portal_access_required(TEACHER_OR_ADMIN)
def course_members(request):
    teacher_filter = request.portal_user if request.portal_role == ROLE_TEACHER else None
    return JsonResponse(
        member_rows(request.GET.get('optimized') == '1', teacher=teacher_filter),
        safe=False,
    )


@browser_page('users')
@portal_access_required(TEACHER_OR_ADMIN)
def users(request):
    qs = User.objects.filter(is_staff=False, is_superuser=False)
    if request.portal_role == ROLE_TEACHER:
        student_ids = get_teacher_student_ids(request.portal_user)
        qs = qs.filter(pk__in=student_ids)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(username__icontains=q)
    return JsonResponse(list(qs.order_by('id').values('id', 'username')), safe=False)


@portal_access_required(TEACHER_OR_ADMIN)
def people(request):
    role = request.portal_role
    user = request.portal_user

    if role == ROLE_TEACHER:
        # Dosen HANYA melihat mahasiswa yang terdaftar pada kelas yang mereka ampu
        memberships = (
            CourseMember.objects.select_related('user_id', 'course_id')
            .filter(course_id__teacher=user)
            .order_by('user_id__first_name', 'user_id__username')
        )
        grouped = {}
        for m in memberships:
            u = m.user_id
            entry = grouped.setdefault(
                u.pk,
                {
                    'id': u.pk,
                    'username': u.username,
                    'first_name': u.first_name,
                    'last_name': u.last_name,
                    'email': u.email,
                    'teaching': 0,
                    'enrolled': 0,
                    'courses': [],
                },
            )
            entry['enrolled'] += 1
            entry['courses'].append({
                'id': m.course_id_id,
                'code': m.course_id.code,
                'name': m.course_id.name,
                'role': m.roles,
                'role_label': m.get_roles_display(),
            })
        return JsonResponse({
            'scope': 'teacher_students',
            'teacher_name': user.get_full_name() or user.username,
            'users': list(grouped.values()),
        })

    # Admin melihat seluruh pengguna sistem
    qs = User.objects.filter(is_staff=False, is_superuser=False).annotate(
        teaching=Count('course', distinct=True),
        enrolled=Count('coursemember', distinct=True),
    )
    return JsonResponse({
        'scope': 'all_users',
        'users': list(
            qs.order_by('id').values(
                'id', 'username', 'first_name', 'last_name', 'email', 'teaching', 'enrolled'
            )
        ),
    })


@portal_access_required(TEACHER_OR_ADMIN)
def teacher_insights(request):
    """Insight ringkas khusus kelas yang diampu Dosen (bukan statistik global / ORM)."""
    user = request.portal_user
    role = request.portal_role
    qs = Course.objects.select_related('teacher').annotate(
        member_total=Count('coursemember', distinct=True),
        content_total=Count('coursecontent', distinct=True),
        schedule_total=Count('schedules', distinct=True),
    )
    if role == ROLE_TEACHER:
        qs = qs.filter(teacher=user)
        unique_students = (
            CourseMember.objects.filter(course_id__teacher=user)
            .values('user_id')
            .distinct()
            .count()
        )
        total_enrollments = CourseMember.objects.filter(course_id__teacher=user).count()
        schedules_qs = CourseSchedule.objects.select_related('course', 'room', 'room__building').filter(
            course__teacher=user
        )
    else:
        unique_students = CourseMember.objects.values('user_id').distinct().count()
        total_enrollments = CourseMember.objects.count()
        schedules_qs = CourseSchedule.objects.select_related('course', 'room', 'room__building').all()

    courses_list = [
        {
            'id': c.pk,
            'code': c.code,
            'name': c.name,
            'credits': c.credits,
            'semester': c.semester,
            'teacher': c.teacher.get_full_name() or c.teacher.username,
            'member_count': c.member_total,
            'content_count': c.content_total,
            'schedule_count': c.schedule_total,
        }
        for c in qs.order_by('-member_total', 'name')
    ]
    return JsonResponse({
        'scope': 'teacher' if role == ROLE_TEACHER else 'admin',
        'summary': {
            'total_courses': len(courses_list),
            'unique_students': unique_students,
            'total_enrollments': total_enrollments,
            'total_materials': sum(c['content_count'] for c in courses_list),
            'total_schedules': schedules_qs.count(),
        },
        'courses': courses_list,
    })


@browser_page('teacher')
@portal_access_required(TEACHER_OR_ADMIN)
def user_courses(request, pk):
    if request.portal_role == ROLE_TEACHER and request.portal_user.pk != pk:
        return access_denied_response(
            request,
            request.portal_role,
            ADMIN_ONLY,
            'Dosen hanya dapat melihat daftar mata kuliah yang diampu oleh dirinya sendiri.',
        )
    target = get_object_or_404(User, pk=pk)
    courses = Course.objects.filter(teacher=target)
    return JsonResponse({
        'username': target.username,
        'courses': list(courses.order_by('id').values('id', 'code', 'name', 'price')),
    })


# ---------------------------------------------------------------------------
# Statistik Sistem & Optimasi ORM (KHUSUS ADMINISTRATOR — HTTP 403 bagi lainnya)
# ---------------------------------------------------------------------------

@browser_page('statistics')
@portal_access_required(ADMIN_ONLY)
def course_stat(request):
    qs = Course.objects.all()
    summary = qs.aggregate(
        course_count=Count('id'),
        max_price=Max('price'),
        min_price=Min('price'),
        avg_price=Avg('price'),
    )
    count = summary.pop('course_count')
    ranked = qs.annotate(member_count=Count('coursemember', distinct=True))
    fields = ('id', 'name', 'price', 'member_count')
    return JsonResponse({
        'course_count': count,
        'stats': summary,
        'cheapest': list(qs.filter(price=summary['min_price']).order_by('id').values('id', 'name', 'price')),
        'expensive': list(qs.filter(price=summary['max_price']).order_by('id').values('id', 'name', 'price')),
        'popular': list(ranked.order_by('-member_count', 'id').values(*fields)[:5]),
        'unpopular': list(ranked.order_by('member_count', 'id').values(*fields)[:5]),
    })


@browser_page('members')
@portal_access_required(ADMIN_ONLY)
def course_member_stat(request):
    qs = Course.objects.filter(description__icontains='python')
    qs = qs.annotate(member_count=Count('coursemember', distinct=True))
    data = list(qs.order_by('id').values('id', 'name', 'member_count'))
    return JsonResponse({'data_count': len(data), 'data': data})


@browser_page('people_stats')
@portal_access_required(ADMIN_ONLY)
def user_stats(request):
    people_qs = User.objects.filter(is_staff=False, is_superuser=False)
    with_courses = people_qs.filter(course__isnull=False).distinct()
    enrolled = CourseMember.objects.values_list('user_id', flat=True)
    counts = people_qs.annotate(total=Count('coursemember', distinct=True))
    active = counts.filter(total__gt=0)
    top = active.order_by('-total', 'id').values('id', 'username', 'total').first()
    return JsonResponse({
        'total_non_admin_users': people_qs.count(),
        'total_users_with_courses': with_courses.count(),
        'total_users_without_courses': people_qs.exclude(pk__in=with_courses.values('pk')).count(),
        'average_courses_per_user': counts.aggregate(avg=Avg('total'))['avg'] or 0,
        'average_courses_per_enrolled_user': active.aggregate(avg=Avg('total'))['avg'] or 0,
        'top_user': top,
        'users_no_courses': list(people_qs.exclude(pk__in=enrolled).order_by('id').values('id', 'username')),
    })


@portal_access_required(ADMIN_ONLY)
def query_comparison(request):
    result = []
    for label, function in [
        ('Pengajar mata kuliah', course_rows),
        ('Peserta mata kuliah', member_rows),
    ]:
        measured = []
        outputs = []
        for optimized in [False, True]:
            with CaptureQueriesContext(connection) as captured:
                started = perf_counter()
                outputs.append(function(optimized))
                elapsed = (perf_counter() - started) * 1000
            queries = [
                q for q in captured.captured_queries if q['sql'].lstrip().upper().startswith('SELECT')
            ]
            measured.append({'queries': len(queries), 'duration_ms': round(elapsed, 2)})
        result.append({
            'label': label,
            'before': measured[0],
            'after': measured[1],
            'same_data': outputs[0] == outputs[1],
        })
    return JsonResponse({
        'results': result,
        'course_count': Course.objects.count(),
        'membership_count': CourseMember.objects.count(),
    })


def csrf_failure(request, reason=''):
    return render(request, 'core/csrf_failure.html', {'retry_path': request.path}, status=403)
