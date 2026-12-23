import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db.models import Count

from .models import Course, CourseMember, CourseSchedule, RevokedToken, StudyTask
from .permissions import (
    ROLE_ADMIN,
    ROLE_STUDENT,
    ROLE_TEACHER,
    get_role_label,
    get_user_role,
)


class AuthError(Exception):
    def __init__(self, detail: str, code: str = 'authentication_failed', status: int = 401):
        super().__init__(detail)
        self.detail = detail
        self.code = code
        self.status = status


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _b64url_decode(segment: str) -> bytes:
    padding = '=' * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode('ascii'))


def encode_jwt(payload: dict, secret: str | None = None) -> str:
    """Membuat token JWT standar RFC 7519 menggunakan algoritma HMAC-SHA256 (HS256)."""
    key = (secret or settings.SECRET_KEY).encode('utf-8')
    header_b64 = _b64url_encode(
        json.dumps({'alg': 'HS256', 'typ': 'JWT'}, separators=(',', ':')).encode('utf-8')
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(',', ':')).encode('utf-8')
    )
    signing_input = f'{header_b64}.{payload_b64}'.encode('ascii')
    signature = hmac.new(key, signing_input, hashlib.sha256).digest()
    return f'{header_b64}.{payload_b64}.{_b64url_encode(signature)}'


def decode_jwt(token: str, expected_type: str | None = 'access', secret: str | None = None) -> dict:
    """Memvalidasi tanda tangan, masa berlaku (exp), tipe token, dan status revokasi JWT."""
    parts = (token or '').strip().split('.')
    if len(parts) != 3:
        raise AuthError('Format token JWT tidak valid.', code='invalid_token')

    header_b64, payload_b64, sig_b64 = parts
    key = (secret or settings.SECRET_KEY).encode('utf-8')
    signing_input = f'{header_b64}.{payload_b64}'.encode('ascii')
    expected_sig = hmac.new(key, signing_input, hashlib.sha256).digest()

    try:
        actual_sig = _b64url_decode(sig_b64)
        header = json.loads(_b64url_decode(header_b64).decode('utf-8'))
        payload = json.loads(_b64url_decode(payload_b64).decode('utf-8'))
    except Exception as exc:
        raise AuthError('Token JWT rusak atau tidak dapat dibaca.', code='invalid_token') from exc

    if header.get('alg') != 'HS256' or not hmac.compare_digest(actual_sig, expected_sig):
        raise AuthError('Tanda tangan token JWT tidak sah.', code='invalid_signature')

    now_ts = int(time.time())
    exp = payload.get('exp')
    if not isinstance(exp, int) or exp <= now_ts:
        raise AuthError('Token JWT sudah kedaluwarsa.', code='token_expired')

    if expected_type and payload.get('type') != expected_type:
        raise AuthError(
            f"Tipe token tidak sesuai (membutuhkan '{expected_type}').",
            code='wrong_token_type',
        )

    jti = payload.get('jti')
    if jti and RevokedToken.objects.filter(jti=jti).exists():
        raise AuthError('Token JWT telah di-logout (dicabut).', code='token_revoked')

    return payload


def serialize_user(user: User) -> dict:
    role = get_user_role(user)
    full_name = f'{user.first_name} {user.last_name}'.strip() or user.username
    return {
        'id': user.pk,
        'username': user.username,
        'full_name': full_name,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
        'role': role,
        'role_label': get_role_label(role),
        'is_staff': user.is_staff,
        'date_joined': user.date_joined.isoformat() if user.date_joined else None,
        'last_login': user.last_login.isoformat() if user.last_login else None,
    }


def issue_token_pair(user: User) -> dict:
    now_ts = int(time.time())
    access_ttl = getattr(settings, 'JWT_ACCESS_TTL_SECONDS', 3600)
    refresh_ttl = getattr(settings, 'JWT_REFRESH_TTL_SECONDS', 7 * 86400)
    role = get_user_role(user)

    access_payload = {
        'sub': user.pk,
        'username': user.username,
        'role': role,
        'is_staff': user.is_staff,
        'type': 'access',
        'jti': uuid.uuid4().hex,
        'iat': now_ts,
        'exp': now_ts + access_ttl,
    }
    refresh_payload = {
        'sub': user.pk,
        'username': user.username,
        'role': role,
        'type': 'refresh',
        'jti': uuid.uuid4().hex,
        'iat': now_ts,
        'exp': now_ts + refresh_ttl,
    }
    return {
        'token_type': 'Bearer',
        'expires_in': access_ttl,
        'access_token': encode_jwt(access_payload),
        'refresh_token': encode_jwt(refresh_payload),
        'user': serialize_user(user),
    }


def revoke_token_payload(payload: dict) -> None:
    jti = payload.get('jti')
    exp = payload.get('exp')
    if jti and exp:
        expires_dt = datetime.fromtimestamp(int(exp), tz=dt_timezone.utc)
        RevokedToken.objects.get_or_create(jti=jti, defaults={'expires_at': expires_dt})


def resolve_request_user(request) -> tuple[User | None, dict | None]:
    """Mengambil user dari header Authorization: Bearer <JWT> atau sesi login Django."""
    auth_header = request.headers.get('Authorization', '').strip()
    if auth_header:
        parts = auth_header.split(' ', 1)
        if len(parts) != 2 or parts[0].lower() != 'bearer' or not parts[1].strip():
            raise AuthError(
                'Gunakan format header Authorization: Bearer <access_token>.',
                code='invalid_authorization_header',
            )
        payload = decode_jwt(parts[1].strip(), expected_type='access')
        try:
            user = User.objects.get(pk=payload.get('sub'), is_active=True)
        except User.DoesNotExist as exc:
            raise AuthError('Akun pengguna tidak ditemukan atau tidak aktif.') from exc
        return user, payload

    if getattr(request, 'user', None) and request.user.is_authenticated:
        return request.user, None

    return None, None


def _brief_schedules_map(course_ids: list[int]) -> dict[int, list[dict]]:
    if not course_ids:
        return {}
    schedules = (
        CourseSchedule.objects.select_related('room', 'room__building')
        .filter(course_id__in=course_ids)
        .order_by('day_of_week', 'start_time')
    )
    grouped: dict[int, list[dict]] = {}
    for s in schedules:
        grouped.setdefault(s.course_id, []).append({
            'day_name': s.get_day_of_week_display(),
            'start_time': s.start_time.strftime('%H:%M'),
            'end_time': s.end_time.strftime('%H:%M'),
            'room_code': s.room.code if s.room_id else 'TBA',
            'building_code': s.room.building.code if s.room_id else None,
        })
    return grouped


def get_user_profile_summary(user: User) -> dict:
    """Profil pribadi lengkap sesuai role (data diri, kelas diikuti mahasiswa, kelas diampu dosen)."""
    profile = serialize_user(user)
    role = profile['role']

    # Kelas yang diikuti (Mahasiswa / Peserta)
    memberships = list(
        CourseMember.objects.select_related('course_id', 'course_id__teacher')
        .filter(user_id=user)
        .order_by('course_id__name')
    )
    enrolled_ids = [m.course_id_id for m in memberships]
    enrolled_sched_map = _brief_schedules_map(enrolled_ids)

    enrolled_courses = [
        {
            'id': m.course_id_id,
            'code': m.course_id.code,
            'name': m.course_id.name,
            'credits': m.course_id.credits,
            'semester': m.course_id.semester,
            'teacher_name': m.course_id.teacher.get_full_name() or m.course_id.teacher.username,
            'member_role': m.roles,
            'member_role_label': m.get_roles_display(),
            'joined_at': m.created_at.isoformat(),
            'schedules': enrolled_sched_map.get(m.course_id_id, []),
        }
        for m in memberships
    ]

    # Kelas yang diampu (Dosen / Admin)
    teaching_qs = list(
        Course.objects.filter(teacher=user)
        .annotate(
            member_total=Count('coursemember', distinct=True),
            content_total=Count('coursecontent', distinct=True),
        )
        .order_by('name')
    )
    teaching_ids = [c.pk for c in teaching_qs]
    teaching_sched_map = _brief_schedules_map(teaching_ids)

    teaching_courses = [
        {
            'id': c.pk,
            'code': c.code,
            'name': c.name,
            'credits': c.credits,
            'semester': c.semester,
            'price': c.price,
            'member_count': c.member_total,
            'content_count': c.content_total,
            'schedules': teaching_sched_map.get(c.pk, []),
        }
        for c in teaching_qs
    ]

    total_students_in_classes = (
        CourseMember.objects.filter(course_id__teacher=user)
        .values('user_id')
        .distinct()
        .count()
        if teaching_ids
        else 0
    )

    tasks_total = StudyTask.objects.filter(user=user).count()
    tasks_done = StudyTask.objects.filter(user=user, status='done').count()

    access_scope = {
        ROLE_STUDENT: [
            'Akses halaman Akademik & Kampus (Dashboard, Peta Kampus, Kalender, Mata Kuliah, Materi)',
            'Mendaftar mata kuliah & mengelola Target Belajar pribadi',
            'Melihat Profil Pribadi & daftar kelas yang diikuti',
        ],
        ROLE_TEACHER: [
            'Akses halaman Akademik & Kampus serta mengelola mata kuliah dan jadwal yang diampu',
            'Melihat daftar mahasiswa & peserta khusus pada kelas yang diampu',
            'Melihat Insight Kelas Saya & Profil Pribadi',
        ],
        ROLE_ADMIN: [
            'Akses penuh ke seluruh fitur Akademik, Kampus, Komunitas, dan Insight',
            'Akses Statistik Keseluruhan Sistem & Laboratorium Optimasi ORM',
            'Akses Developer (API Playground, Swagger OpenAPI) & Django Admin',
        ],
    }

    profile['enrolled_courses'] = enrolled_courses
    profile['teaching_courses'] = teaching_courses
    profile['access_scope'] = access_scope.get(role, [])
    profile['stats'] = {
        'teaching_courses': len(teaching_courses),
        'enrolled_courses': len(enrolled_courses),
        'total_students_in_my_classes': total_students_in_classes,
        'study_tasks_total': tasks_total,
        'study_tasks_done': tasks_done,
        'study_tasks_pending': tasks_total - tasks_done,
    }
    return profile


def authenticate_credentials(username: str, password: str) -> User:
    user = authenticate(username=(username or '').strip(), password=password or '')
    if not user:
        raise AuthError('Username atau password salah.', code='invalid_credentials')
    if not user.is_active:
        raise AuthError('Akun pengguna dinonaktifkan.', code='inactive_user')
    return user
