from functools import wraps

from django.contrib.auth.models import Group, User
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from .models import Course, CourseMember

ROLE_GUEST = 'guest'
ROLE_STUDENT = 'student'
ROLE_TEACHER = 'teacher'
ROLE_ADMIN = 'admin'

ROLE_LABELS = {
    ROLE_GUEST: 'Guest',
    ROLE_STUDENT: 'Mahasiswa',
    ROLE_TEACHER: 'Dosen',
    ROLE_ADMIN: 'Administrator',
}

ALL_ROLES = (ROLE_GUEST, ROLE_STUDENT, ROLE_TEACHER, ROLE_ADMIN)
AUTHENTICATED_ROLES = (ROLE_STUDENT, ROLE_TEACHER, ROLE_ADMIN)
TEACHER_OR_ADMIN = (ROLE_TEACHER, ROLE_ADMIN)
ADMIN_ONLY = (ROLE_ADMIN,)

# Pemetaan izin per bagian halaman web (Single Source of Truth)
SECTION_PERMISSIONS = {
    'dashboard': ALL_ROLES,
    'campus_map': ALL_ROLES,
    'calendar': ALL_ROLES,
    'courses': ALL_ROLES,
    'materials': ALL_ROLES,
    'planner': AUTHENTICATED_ROLES,
    'profile': AUTHENTICATED_ROLES,
    'members': TEACHER_OR_ADMIN,
    'users': TEACHER_OR_ADMIN,
    'teacher': TEACHER_OR_ADMIN,
    'teacher_insights': TEACHER_OR_ADMIN,
    'statistics': ADMIN_ONLY,
    'people_stats': ADMIN_ONLY,
    'profiling': ADMIN_ONLY,
    'playground': ADMIN_ONLY,
}


def get_user_role(user: User | None) -> str:
    """Menentukan peran kanonik pengguna: admin, teacher (Dosen), student (Mahasiswa), atau guest."""
    if not user or not getattr(user, 'is_authenticated', False):
        return ROLE_GUEST
    if user.is_superuser or user.is_staff:
        return ROLE_ADMIN
    if user.groups.filter(name='Dosen').exists() or Course.objects.filter(teacher=user).exists():
        return ROLE_TEACHER
    return ROLE_STUDENT


def get_role_label(role: str) -> str:
    return ROLE_LABELS.get(role, 'Guest')


def ensure_default_groups() -> tuple[Group, Group]:
    dosen_group, _ = Group.objects.get_or_create(name='Dosen')
    mhs_group, _ = Group.objects.get_or_create(name='Mahasiswa')
    return dosen_group, mhs_group


def has_portal_access(request) -> bool:
    """True bila pengunjung sudah login dengan akun atau memilih masuk sebagai Guest."""
    if getattr(request, 'user', None) and request.user.is_authenticated:
        return True
    return bool(request.session.get('guest_mode', False))


def resolve_web_or_jwt_user(request) -> tuple[User | None, str]:
    """Mengambil user aktif baik dari JWT Bearer header maupun sesi login Django."""
    auth_header = request.headers.get('Authorization', '').strip()
    if auth_header:
        from .api_auth import resolve_request_user
        user, _ = resolve_request_user(request)
        return user, get_user_role(user)
    if getattr(request, 'user', None) and request.user.is_authenticated:
        return request.user, get_user_role(request.user)
    return None, ROLE_GUEST


def get_teacher_student_ids(teacher: User):
    """Mengembalikan daftar ID mahasiswa unik yang terdaftar pada kelas yang diampu dosen."""
    return (
        CourseMember.objects.filter(course_id__teacher=teacher)
        .values_list('user_id', flat=True)
        .distinct()
    )


def wants_json_response(request) -> bool:
    accept = request.headers.get('Accept', '')
    return (
        request.path.startswith('/api/')
        or request.GET.get('format') == 'json'
        or ('application/json' in accept and 'text/html' not in accept)
    )


def access_denied_response(request, current_role: str, allowed_roles: tuple[str, ...], message: str | None = None):
    allowed_text = ', '.join(get_role_label(r) for r in allowed_roles)
    detail = message or (
        f'Akses ditolak. Peran Anda saat ini ({get_role_label(current_role)}) '
        f'tidak memiliki izin untuk halaman ini. Hak akses khusus: {allowed_text}.'
    )
    if wants_json_response(request):
        return JsonResponse(
            {
                'error': 'permission_denied',
                'detail': detail,
                'current_role': current_role,
                'allowed_roles': list(allowed_roles),
            },
            status=403,
        )
    return render(
        request,
        'core/access_denied.html',
        {
            'detail': detail,
            'current_role': current_role,
            'current_role_label': get_role_label(current_role),
            'allowed_roles_text': allowed_text,
            'is_guest': current_role == ROLE_GUEST,
        },
        status=403,
    )


def portal_access_required(allowed_roles: tuple[str, ...] = ALL_ROLES):
    """Decorator gerbang login & verifikasi RBAC untuk halaman web dan endpoint JSON dashboard."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            # 1. Cek jika request membawa Authorization Bearer JWT
            auth_header = request.headers.get('Authorization', '').strip()
            if auth_header:
                try:
                    user, role = resolve_web_or_jwt_user(request)
                except Exception as exc:
                    return JsonResponse(
                        {'error': 'authentication_failed', 'detail': str(exc)},
                        status=401,
                    )
                request.portal_user = user
                request.portal_role = role
                if role not in allowed_roles:
                    return access_denied_response(request, role, allowed_roles)
                return view_func(request, *args, **kwargs)

            # 2. Cek sesi login Django atau mode Guest
            if not has_portal_access(request):
                if wants_json_response(request):
                    # Jika endpoint hanya mengizinkan role tertentu (bukan guest), balas 401/403
                    if ROLE_GUEST not in allowed_roles:
                        return JsonResponse(
                            {
                                'error': 'authentication_required',
                                'detail': 'Silakan login terlebih dahulu untuk mengakses data ini.',
                            },
                            status=401,
                        )
                    # Endpoint publik / guest tetap bisa diakses bila guest diizinkan
                    request.portal_user = None
                    request.portal_role = ROLE_GUEST
                    return view_func(request, *args, **kwargs)

                login_url = reverse('login')
                next_path = request.get_full_path()
                if next_path and next_path != '/':
                    return redirect(f'{login_url}?next={next_path}')
                return redirect(login_url)

            user = request.user if request.user.is_authenticated else None
            role = get_user_role(user)
            request.portal_user = user
            request.portal_role = role

            if role not in allowed_roles:
                return access_denied_response(request, role, allowed_roles)

            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
