from datetime import date, datetime, time as dt_time
from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.db.models import Avg, Count, Max, Min, Q
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime, parse_time

from .api_auth import (
    AuthError,
    authenticate_credentials,
    decode_jwt,
    encode_jwt,
    get_user_profile_summary,
    issue_token_pair,
    revoke_token_payload,
    serialize_user,
)
from .api_utils import (
    ApiError,
    api_endpoint,
    apply_sorting,
    paginate_queryset,
    parse_int_param,
    parse_json_body,
)
from .permissions import (
    ADMIN_ONLY,
    ROLE_ADMIN,
    ROLE_GUEST,
    ROLE_TEACHER,
    TEACHER_OR_ADMIN,
    ensure_default_groups,
    get_role_label,
    get_user_role,
)
from .models import (
    AcademicEvent,
    CampusBuilding,
    CampusRoom,
    Comment,
    Course,
    CourseContent,
    CourseMember,
    CourseSchedule,
    StudyTask,
)


def _require_auth(request) -> User:
    if not getattr(request, 'api_user', None):
        raise AuthError(
            'Autentikasi diperlukan. Sertakan header Authorization: Bearer <access_token>.',
            code='authentication_required',
        )
    return request.api_user


def _require_staff(request) -> User:
    user = _require_auth(request)
    if not (user.is_staff or user.is_superuser):
        raise ApiError(
            'Akses ditolak. Hanya Administrator/Staff yang diizinkan.',
            status=403,
            code='permission_denied',
        )
    return user


def _require_roles(request, allowed_roles: tuple[str, ...]) -> User:
    user = _require_auth(request)
    role = get_user_role(user)
    if role not in allowed_roles:
        allowed_text = ', '.join(get_role_label(r) for r in allowed_roles)
        raise ApiError(
            f'Akses ditolak. Peran Anda ({get_role_label(role)}) tidak memiliki izin; khusus: {allowed_text}.',
            status=403,
            code='permission_denied',
        )
    return user


def _get_or_404(queryset, pk: int, label: str):
    obj = queryset.filter(pk=pk).first()
    if obj is None:
        raise ApiError(f'{label} dengan ID {pk} tidak ditemukan.', status=404, code='not_found')
    return obj


def _parse_time_field(raw, field_name: str) -> dt_time:
    if not raw or not isinstance(raw, str):
        raise ApiError(f"Field '{field_name}' wajib diisi dengan format HH:MM.", status=400)
    parsed = parse_time(raw.strip())
    if parsed is None:
        raise ApiError(f"Format waktu '{field_name}' tidak valid (gunakan HH:MM, mis. 08:40).", status=400)
    return parsed


def _parse_dt_field(raw, field_name: str) -> datetime:
    if not raw or not isinstance(raw, str):
        raise ApiError(f"Field '{field_name}' wajib diisi dengan format ISO-8601.", status=400)
    text = raw.strip()
    parsed = parse_datetime(text)
    if parsed is None:
        d = parse_date(text)
        if d is not None:
            parsed = datetime.combine(d, dt_time(8, 0))
    if parsed is None:
        raise ApiError(
            f"Format tanggal/waktu '{field_name}' tidak valid (gunakan YYYY-MM-DDTHH:MM:SS).",
            status=400,
        )
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _parse_optional_date(raw, field_name: str) -> date | None:
    if raw in (None, ''):
        return None
    if not isinstance(raw, str):
        raise ApiError(f"Field '{field_name}' harus berupa teks YYYY-MM-DD.", status=400)
    parsed = parse_date(raw.strip())
    if parsed is None:
        raise ApiError(f"Format tanggal '{field_name}' tidak valid (gunakan YYYY-MM-DD).", status=400)
    return parsed


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def serialize_room_brief(room: CampusRoom) -> dict:
    return {
        'id': room.pk,
        'code': room.code,
        'name': room.name,
        'floor': room.floor,
        'capacity': room.capacity,
        'room_type': room.room_type,
        'room_type_label': room.get_room_type_display(),
        'is_active': room.is_active,
        'building_id': room.building_id,
        'building_code': room.building.code if room.building_id else None,
        'building_name': room.building.name if room.building_id else None,
    }


def serialize_building(building: CampusBuilding, include_rooms: bool = True) -> dict:
    rooms_qs = list(building.rooms.all()) if include_rooms else []
    data = {
        'id': building.pk,
        'code': building.code,
        'name': building.name,
        'category': building.category,
        'category_label': building.get_category_display(),
        'description': building.description,
        'address': building.address,
        'latitude': building.latitude,
        'longitude': building.longitude,
        'map_x': building.map_x,
        'map_y': building.map_y,
        'floors': building.floors,
        'facilities': building.facilities,
        'open_hours': building.open_hours,
        'room_count': getattr(building, 'room_total', len(rooms_qs)),
        'google_maps_url': f'https://www.google.com/maps/search/?api=1&query={building.latitude},{building.longitude}',
    }
    if include_rooms:
        data['rooms'] = [
            {
                'id': r.pk,
                'code': r.code,
                'name': r.name,
                'floor': r.floor,
                'capacity': r.capacity,
                'room_type': r.room_type,
                'room_type_label': r.get_room_type_display(),
                'is_active': r.is_active,
            }
            for r in rooms_qs
        ]
    return data


def serialize_course(course: Course) -> dict:
    teacher_name = course.teacher.get_full_name() or course.teacher.username
    return {
        'id': course.pk,
        'code': course.code,
        'name': course.name,
        'description': course.description,
        'credits': course.credits,
        'semester': course.semester,
        'price': course.price,
        'image': course.image.url if course.image else None,
        'teacher': {
            'id': course.teacher_id,
            'username': course.teacher.username,
            'full_name': teacher_name,
        },
        'member_count': getattr(course, 'member_total', 0),
        'content_count': getattr(course, 'content_total', 0),
        'schedule_count': getattr(course, 'schedule_total', 0),
        'created_at': course.created_at.isoformat(),
        'updated_at': course.updated_at.isoformat(),
    }


def serialize_schedule(s: CourseSchedule) -> dict:
    room_info = None
    if s.room_id and s.room:
        room_info = {
            'id': s.room.pk,
            'code': s.room.code,
            'name': s.room.name,
            'floor': s.room.floor,
            'building_id': s.room.building_id,
            'building_code': s.room.building.code,
            'building_name': s.room.building.name,
            'latitude': s.room.building.latitude,
            'longitude': s.room.building.longitude,
        }
    return {
        'id': s.pk,
        'day_of_week': s.day_of_week,
        'day_name': s.get_day_of_week_display(),
        'start_time': s.start_time.strftime('%H:%M'),
        'end_time': s.end_time.strftime('%H:%M'),
        'session_type': s.session_type,
        'session_type_label': s.get_session_type_display(),
        'notes': s.notes,
        'course': {
            'id': s.course_id,
            'code': s.course.code,
            'name': s.course.name,
            'credits': s.course.credits,
            'semester': s.course.semester,
            'teacher': s.course.teacher.get_full_name() or s.course.teacher.username,
        },
        'room': room_info,
    }


def serialize_event(ev: AcademicEvent) -> dict:
    local_start = timezone.localtime(ev.start_date)
    local_end = timezone.localtime(ev.end_date)
    return {
        'id': ev.pk,
        'title': ev.title,
        'description': ev.description,
        'event_type': ev.event_type,
        'event_type_label': ev.get_event_type_display(),
        'start_date': local_start.isoformat(),
        'end_date': local_end.isoformat(),
        'date_only': local_start.strftime('%Y-%m-%d'),
        'is_important': ev.is_important,
        'course': (
            {'id': ev.course_id, 'code': ev.course.code, 'name': ev.course.name}
            if ev.course_id and ev.course
            else None
        ),
        'building': (
            {
                'id': ev.building_id,
                'code': ev.building.code,
                'name': ev.building.name,
                'latitude': ev.building.latitude,
                'longitude': ev.building.longitude,
            }
            if ev.building_id and ev.building
            else None
        ),
        'created_by': ev.created_by.username if ev.created_by_id else None,
    }


def serialize_material(m: CourseContent, hide_links: bool = False) -> dict:
    return {
        'id': m.pk,
        'name': m.name,
        'description': m.description,
        'has_video': bool(m.video_url),
        'has_file': bool(m.file_attachment),
        'locked': hide_links,
        'video_url': None if hide_links else m.video_url,
        'file_url': None if hide_links else (m.file_attachment.url if m.file_attachment else None),
        'course_id': m.course_id_id,
        'course_name': m.course_id.name,
        'parent_id': m.parent_id_id,
        'created_at': m.created_at.isoformat(),
    }


def serialize_task(t: StudyTask) -> dict:
    return {
        'id': t.pk,
        'title': t.title,
        'notes': t.notes,
        'due_date': t.due_date.isoformat() if t.due_date else None,
        'priority': t.priority,
        'priority_label': t.get_priority_display(),
        'status': t.status,
        'status_label': t.get_status_display(),
        'course': (
            {'id': t.course_id, 'code': t.course.code, 'name': t.course.name}
            if t.course_id and t.course
            else None
        ),
        'created_at': t.created_at.isoformat(),
        'updated_at': t.updated_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# 1. Health & Campus Summary
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET',))
def health_view(request):
    return {
        'status': 'ok',
        'service': 'CampusLMS REST API (Proyek 3 Mandiri UAS)',
        'version': '1.0.0',
        'database_vendor': connection.vendor,
        'timestamp': timezone.now().isoformat(),
        'features': [
            'jwt_auth_hs256',
            'rate_limit_throttling',
            'pagination',
            'filtering',
            'sorting',
            'campus_map',
            'course_calendar',
            'study_tasks',
            'openapi_3_docs',
        ],
    }


@api_endpoint(methods=('GET',))
def summary_view(request):
    upcoming_events = (
        AcademicEvent.objects.select_related('course', 'building')
        .filter(end_date__gte=timezone.now() - timezone.timedelta(days=1))
        .order_by('start_date')[:5]
    )
    today_iso = timezone.localtime().isoweekday()
    today_schedules = (
        CourseSchedule.objects.select_related('course', 'course__teacher', 'room', 'room__building')
        .filter(day_of_week=today_iso)
        .order_by('start_time')
    )
    counts = {
        'courses': Course.objects.count(),
        'buildings': CampusBuilding.objects.count(),
        'rooms': CampusRoom.objects.count(),
        'schedules': CourseSchedule.objects.count(),
        'upcoming_events': AcademicEvent.objects.filter(end_date__gte=timezone.now()).count(),
        'materials': CourseContent.objects.count(),
    }
    payload = {
        'role': request.api_role,
        'counts': counts,
        'today_day_of_week': today_iso,
        'today_schedules': [serialize_schedule(s) for s in today_schedules],
        'upcoming_events': [serialize_event(e) for e in upcoming_events],
    }
    if request.api_role == ROLE_ADMIN:
        course_agg = Course.objects.aggregate(
            avg_price=Avg('price'),
            min_price=Min('price'),
            max_price=Max('price'),
        )
        counts['users'] = User.objects.filter(is_staff=False, is_superuser=False).count()
        counts['enrollments'] = CourseMember.objects.count()
        payload['price_stats'] = {
            'avg_price': round(course_agg['avg_price'] or 0, 2),
            'min_price': course_agg['min_price'] or 0,
            'max_price': course_agg['max_price'] or 0,
        }
    return payload


# ---------------------------------------------------------------------------
# 2. Authentication Endpoints (JWT Bearer)
# ---------------------------------------------------------------------------

@api_endpoint(methods=('POST',), throttle_scope='auth')
def auth_register_view(request):
    body = parse_json_body(request)
    username = (body.get('username') or '').strip()
    password = body.get('password') or ''
    email = (body.get('email') or '').strip()
    first_name = (body.get('first_name') or '').strip()
    last_name = (body.get('last_name') or '').strip()

    if len(username) < 3:
        raise ApiError('Username minimal harus 3 karakter.', status=400)
    if not username.replace('_', '').replace('.', '').replace('-', '').isalnum():
        raise ApiError('Username hanya boleh berisi huruf, angka, titik, strip, atau garis bawah.', status=400)
    if len(password) < 8:
        raise ApiError('Password minimal harus 8 karakter.', status=400)
    if User.objects.filter(username__iexact=username).exists():
        raise ApiError('Username sudah digunakan. Silakan pilih username lain.', status=400, code='username_taken')

    _, mhs_group = ensure_default_groups()
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    user.groups.add(mhs_group)
    tokens = issue_token_pair(user)
    return {'message': 'Registrasi akun berhasil.', **tokens}, 201


@api_endpoint(methods=('POST',), throttle_scope='auth')
def auth_login_view(request):
    body = parse_json_body(request)
    username = body.get('username') or ''
    password = body.get('password') or ''
    if not username or not password:
        raise ApiError('Field username dan password wajib diisi.', status=400)
    user = authenticate_credentials(username, password)
    tokens = issue_token_pair(user)
    return {'message': 'Login berhasil.', **tokens}


@api_endpoint(methods=('POST',), throttle_scope='auth')
def auth_refresh_view(request):
    body = parse_json_body(request)
    refresh_token = (body.get('refresh_token') or '').strip()
    if not refresh_token:
        raise ApiError('Field refresh_token wajib diisi.', status=400)
    payload = decode_jwt(refresh_token, expected_type='refresh')
    try:
        user = User.objects.get(pk=payload.get('sub'), is_active=True)
    except User.DoesNotExist as exc:
        raise AuthError('Pengguna tidak ditemukan.') from exc

    import time
    import uuid
    now_ts = int(time.time())
    access_ttl = getattr(settings, 'JWT_ACCESS_TTL_SECONDS', 3600)
    access_payload = {
        'sub': user.pk,
        'username': user.username,
        'is_staff': user.is_staff,
        'type': 'access',
        'jti': uuid.uuid4().hex,
        'iat': now_ts,
        'exp': now_ts + access_ttl,
    }
    return {
        'token_type': 'Bearer',
        'expires_in': access_ttl,
        'access_token': encode_jwt(access_payload),
        'user': serialize_user(user),
    }


@api_endpoint(methods=('POST',), auth_required=True)
def auth_logout_view(request):
    if request.jwt_payload:
        revoke_token_payload(request.jwt_payload)
    body = parse_json_body(request) if request.body else {}
    refresh_token = (body.get('refresh_token') or '').strip()
    if refresh_token:
        try:
            r_payload = decode_jwt(refresh_token, expected_type='refresh')
            revoke_token_payload(r_payload)
        except AuthError:
            pass
    return {'message': 'Logout berhasil. Token telah dicabut.'}


@api_endpoint(methods=('GET', 'PATCH'), auth_required=True)
def auth_me_view(request):
    user = request.api_user
    if request.method == 'PATCH':
        body = parse_json_body(request)
        updated_fields = []
        if 'first_name' in body:
            user.first_name = (body.get('first_name') or '').strip()[:150]
            updated_fields.append('first_name')
        if 'last_name' in body:
            user.last_name = (body.get('last_name') or '').strip()[:150]
            updated_fields.append('last_name')
        if 'email' in body:
            user.email = (body.get('email') or '').strip()[:254]
            updated_fields.append('email')
        if updated_fields:
            user.save(update_fields=updated_fields)
    return get_user_profile_summary(user)


# ---------------------------------------------------------------------------
# 3. Courses API (Pagination, Filtering, Sorting, CRUD, Enrollment)
# ---------------------------------------------------------------------------

def _annotated_courses_qs():
    return Course.objects.select_related('teacher').annotate(
        member_total=Count('coursemember', distinct=True),
        content_total=Count('coursecontent', distinct=True),
        schedule_total=Count('schedules', distinct=True),
    )


@api_endpoint(methods=('GET', 'POST'))
def courses_list_create(request):
    if request.method == 'GET':
        qs = _annotated_courses_qs()
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(description__icontains=search)
                | Q(teacher__username__icontains=search)
                | Q(teacher__first_name__icontains=search)
                | Q(teacher__last_name__icontains=search)
            )
        semester = parse_int_param(request.GET.get('semester'), 'semester', minimum=1, maximum=14)
        if semester is not None:
            qs = qs.filter(semester=semester)
        credits = parse_int_param(request.GET.get('credits'), 'credits', minimum=1, maximum=8)
        if credits is not None:
            qs = qs.filter(credits=credits)
        teacher_id = parse_int_param(request.GET.get('teacher_id'), 'teacher_id', minimum=1)
        if teacher_id is not None:
            qs = qs.filter(teacher_id=teacher_id)
        min_price = parse_int_param(request.GET.get('min_price'), 'min_price', minimum=0)
        if min_price is not None:
            qs = qs.filter(price__gte=min_price)
        max_price = parse_int_param(request.GET.get('max_price'), 'max_price', minimum=0)
        if max_price is not None:
            qs = qs.filter(price__lte=max_price)

        allowed_sort = {
            'id': 'id',
            'code': 'code',
            'name': 'name',
            'price': 'price',
            'credits': 'credits',
            'semester': 'semester',
            'member_count': 'member_total',
            'created_at': 'created_at',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering='id')
        return paginate_queryset(qs, request, serialize_course)

    user = _require_roles(request, TEACHER_OR_ADMIN)
    body = parse_json_body(request)
    name = (body.get('name') or '').strip()
    if not name:
        raise ApiError("Field 'name' (nama mata kuliah) wajib diisi.", status=400)

    teacher = user
    if body.get('teacher_id') and (user.is_staff or user.is_superuser):
        teacher = _get_or_404(User.objects, int(body['teacher_id']), 'Pengajar')

    code_val = (body.get('code') or '').strip() or None
    course = Course(
        code=code_val,
        name=name,
        description=(body.get('description') or '-').strip() or '-',
        credits=parse_int_param(body.get('credits', 3), 'credits', default=3, minimum=1, maximum=8),
        semester=parse_int_param(body.get('semester', 4), 'semester', default=4, minimum=1, maximum=14),
        price=parse_int_param(body.get('price', 10000), 'price', default=10000, minimum=0),
        teacher=teacher,
    )
    course.full_clean()
    course.save()
    refreshed = _annotated_courses_qs().get(pk=course.pk)
    return serialize_course(refreshed), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'))
def course_detail(request, pk: int):
    course = _get_or_404(_annotated_courses_qs(), pk, 'Mata kuliah')

    if request.method == 'GET':
        data = serialize_course(course)
        schedules = (
            CourseSchedule.objects.select_related('course', 'course__teacher', 'room', 'room__building')
            .filter(course=course)
            .order_by('day_of_week', 'start_time')
        )
        materials = CourseContent.objects.select_related('course_id').filter(course_id=course).order_by('id')
        user = getattr(request, 'api_user', None)
        can_view_members = bool(
            user and (user.is_staff or user.is_superuser or course.teacher_id == user.pk)
        )
        data['schedules'] = [serialize_schedule(s) for s in schedules]
        hide_material_links = getattr(request, 'api_role', ROLE_GUEST) == ROLE_GUEST
        data['materials'] = [serialize_material(m, hide_links=hide_material_links) for m in materials]
        data['is_enrolled'] = bool(
            user and CourseMember.objects.filter(course_id=course, user_id=user).exists()
        )
        data['can_view_members'] = can_view_members
        if can_view_members:
            members = CourseMember.objects.select_related('user_id').filter(course_id=course).order_by('id')
            data['members'] = [
                {
                    'id': m.user_id_id,
                    'username': m.user_id.username,
                    'full_name': m.user_id.get_full_name() or m.user_id.username,
                    'role': m.roles,
                    'role_label': m.get_roles_display(),
                }
                for m in members
            ]
        return data

    user = _require_auth(request)
    if not (user.is_staff or user.is_superuser or course.teacher_id == user.pk):
        raise ApiError(
            'Akses ditolak. Hanya dosen pengampu mata kuliah ini atau Administrator yang dapat mengubahnya.',
            status=403,
            code='permission_denied',
        )

    if request.method == 'DELETE':
        deleted_name = course.name
        course.delete()
        return {'message': f"Mata kuliah '{deleted_name}' berhasil dihapus."}

    body = parse_json_body(request)
    if 'code' in body:
        course.code = (body.get('code') or '').strip() or None
    if 'name' in body:
        new_name = (body.get('name') or '').strip()
        if not new_name:
            raise ApiError("Field 'name' tidak boleh kosong.", status=400)
        course.name = new_name
    if 'description' in body:
        course.description = (body.get('description') or '-').strip() or '-'
    if 'credits' in body:
        course.credits = parse_int_param(body.get('credits'), 'credits', minimum=1, maximum=8)
    if 'semester' in body:
        course.semester = parse_int_param(body.get('semester'), 'semester', minimum=1, maximum=14)
    if 'price' in body:
        course.price = parse_int_param(body.get('price'), 'price', minimum=0)

    course.full_clean()
    course.save()
    refreshed = _annotated_courses_qs().get(pk=course.pk)
    return serialize_course(refreshed)


@api_endpoint(methods=('POST', 'DELETE'), auth_required=True)
def course_enroll(request, pk: int):
    course = _get_or_404(Course.objects.select_related('teacher'), pk, 'Mata kuliah')
    user = request.api_user

    if request.method == 'POST':
        # Khusus Dosen: mendaftar ke mata kuliah berarti mengambil alih sebagai pengajar, bukan peserta
        if request.api_role == ROLE_TEACHER:
            CourseMember.objects.filter(course_id=course, user_id=user).delete()
            if course.teacher_id == user.pk:
                return (
                    {
                        'message': f"Anda sudah menjadi dosen pengampu mata kuliah '{course.name}'.",
                        'assigned_as_teacher': True,
                        'enrolled': False,
                        'course_id': course.pk,
                        'course_name': course.name,
                        'teacher': user.get_full_name() or user.username,
                    },
                    200,
                )
            previous_teacher = course.teacher.get_full_name() or course.teacher.username
            course.teacher = user
            course.save(update_fields=['teacher', 'updated_at'])
            return (
                {
                    'message': (
                        f"Anda kini menjadi dosen pengampu mata kuliah '{course.name}' "
                        f'menggantikan {previous_teacher}.'
                    ),
                    'assigned_as_teacher': True,
                    'enrolled': False,
                    'course_id': course.pk,
                    'course_name': course.name,
                    'previous_teacher': previous_teacher,
                    'new_teacher': user.get_full_name() or user.username,
                },
                200,
            )

        body = parse_json_body(request) if request.body else {}
        role = body.get('roles', 'std')
        if role not in ('std', 'ast'):
            raise ApiError("Field 'roles' hanya boleh 'std' (Siswa) atau 'ast' (Asisten).", status=400)
        member, created = CourseMember.objects.get_or_create(
            course_id=course,
            user_id=user,
            defaults={'roles': role},
        )
        return (
            {
                'message': 'Pendaftaran kelas berhasil.' if created else 'Anda sudah terdaftar di kelas ini.',
                'enrolled': True,
                'course_id': course.pk,
                'course_name': course.name,
                'role': member.roles,
            },
            201 if created else 200,
        )

    deleted_count, _ = CourseMember.objects.filter(course_id=course, user_id=user).delete()
    if not deleted_count:
        raise ApiError('Anda belum terdaftar pada mata kuliah ini.', status=404, code='not_enrolled')
    return {'message': f"Berhasil keluar dari mata kuliah '{course.name}'.", 'enrolled': False}


# ---------------------------------------------------------------------------
# 4. Campus Map API: Buildings & Rooms
# ---------------------------------------------------------------------------

def _annotated_buildings_qs():
    return CampusBuilding.objects.prefetch_related('rooms').annotate(
        room_total=Count('rooms', distinct=True)
    )


@api_endpoint(methods=('GET', 'POST'))
def buildings_list_create(request):
    if request.method == 'GET':
        qs = _annotated_buildings_qs()
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(facilities__icontains=search)
                | Q(rooms__code__icontains=search)
                | Q(rooms__name__icontains=search)
            ).distinct()
        category = (request.GET.get('category') or '').strip()
        if category:
            qs = qs.filter(category=category)
        min_floors = parse_int_param(request.GET.get('min_floors'), 'min_floors', minimum=1)
        if min_floors is not None:
            qs = qs.filter(floors__gte=min_floors)

        allowed_sort = {
            'id': 'id',
            'code': 'code',
            'name': 'name',
            'category': 'category',
            'floors': 'floors',
            'room_count': 'room_total',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering='code')
        return paginate_queryset(qs, request, serialize_building)

    _require_staff(request)
    body = parse_json_body(request)
    code = (body.get('code') or '').strip().upper()
    name = (body.get('name') or '').strip()
    if not code or not name:
        raise ApiError("Field 'code' dan 'name' gedung wajib diisi.", status=400)

    building = CampusBuilding(
        code=code,
        name=name,
        category=body.get('category', 'academic'),
        description=(body.get('description') or '-').strip(),
        address=(body.get('address') or 'Kampus Pusat Semarang').strip(),
        latitude=float(body.get('latitude', -6.9826)),
        longitude=float(body.get('longitude', 110.4091)),
        map_x=parse_int_param(body.get('map_x', 50), 'map_x', default=50, minimum=0, maximum=100),
        map_y=parse_int_param(body.get('map_y', 50), 'map_y', default=50, minimum=0, maximum=100),
        floors=parse_int_param(body.get('floors', 1), 'floors', default=1, minimum=1, maximum=30),
        facilities=(body.get('facilities') or 'WiFi Kampus, AC').strip(),
        open_hours=(body.get('open_hours') or '07:00 - 21:00 WIB').strip(),
    )
    building.full_clean()
    building.save()
    refreshed = _annotated_buildings_qs().get(pk=building.pk)
    return serialize_building(refreshed), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'))
def building_detail(request, pk: int):
    building = _get_or_404(_annotated_buildings_qs(), pk, 'Gedung kampus')

    if request.method == 'GET':
        data = serialize_building(building, include_rooms=True)
        schedules = (
            CourseSchedule.objects.select_related('course', 'course__teacher', 'room', 'room__building')
            .filter(room__building=building)
            .order_by('day_of_week', 'start_time')
        )
        events = (
            AcademicEvent.objects.select_related('course', 'building')
            .filter(building=building)
            .order_by('start_date')[:10]
        )
        data['schedules'] = [serialize_schedule(s) for s in schedules]
        data['events'] = [serialize_event(e) for e in events]
        return data

    _require_staff(request)
    if request.method == 'DELETE':
        label = building.name
        building.delete()
        return {'message': f"Gedung '{label}' berhasil dihapus."}

    body = parse_json_body(request)
    for str_field in ('name', 'category', 'description', 'address', 'facilities', 'open_hours'):
        if str_field in body and body[str_field] is not None:
            setattr(building, str_field, str(body[str_field]).strip())
    if 'code' in body and body['code']:
        building.code = str(body['code']).strip().upper()
    if 'latitude' in body:
        building.latitude = float(body['latitude'])
    if 'longitude' in body:
        building.longitude = float(body['longitude'])
    if 'map_x' in body:
        building.map_x = parse_int_param(body['map_x'], 'map_x', minimum=0, maximum=100)
    if 'map_y' in body:
        building.map_y = parse_int_param(body['map_y'], 'map_y', minimum=0, maximum=100)
    if 'floors' in body:
        building.floors = parse_int_param(body['floors'], 'floors', minimum=1, maximum=30)

    building.full_clean()
    building.save()
    return serialize_building(_annotated_buildings_qs().get(pk=building.pk))


@api_endpoint(methods=('GET', 'POST'))
def rooms_list_create(request):
    if request.method == 'GET':
        qs = CampusRoom.objects.select_related('building')
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(building__name__icontains=search)
                | Q(building__code__icontains=search)
            )
        building_id = parse_int_param(request.GET.get('building_id'), 'building_id', minimum=1)
        if building_id is not None:
            qs = qs.filter(building_id=building_id)
        building_code = (request.GET.get('building_code') or '').strip()
        if building_code:
            qs = qs.filter(building__code__iexact=building_code)
        room_type = (request.GET.get('room_type') or '').strip()
        if room_type:
            qs = qs.filter(room_type=room_type)
        floor = parse_int_param(request.GET.get('floor'), 'floor', minimum=1)
        if floor is not None:
            qs = qs.filter(floor=floor)
        min_capacity = parse_int_param(request.GET.get('min_capacity'), 'min_capacity', minimum=1)
        if min_capacity is not None:
            qs = qs.filter(capacity__gte=min_capacity)

        allowed_sort = {
            'id': 'id',
            'code': 'code',
            'name': 'name',
            'floor': 'floor',
            'capacity': 'capacity',
            'building': 'building__code',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering='code')
        return paginate_queryset(qs, request, serialize_room_brief)

    _require_staff(request)
    body = parse_json_body(request)
    building_id = parse_int_param(body.get('building_id'), 'building_id', minimum=1)
    if not building_id:
        raise ApiError("Field 'building_id' wajib diisi.", status=400)
    building = _get_or_404(CampusBuilding.objects, building_id, 'Gedung kampus')
    code = (body.get('code') or '').strip().upper()
    name = (body.get('name') or '').strip()
    if not code or not name:
        raise ApiError("Field 'code' dan 'name' ruang wajib diisi.", status=400)

    room = CampusRoom(
        building=building,
        code=code,
        name=name,
        floor=parse_int_param(body.get('floor', 1), 'floor', default=1, minimum=1),
        capacity=parse_int_param(body.get('capacity', 40), 'capacity', default=40, minimum=1),
        room_type=body.get('room_type', 'classroom'),
        is_active=bool(body.get('is_active', True)),
    )
    room.full_clean()
    room.save()
    return serialize_room_brief(room), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'))
def room_detail(request, pk: int):
    room = _get_or_404(CampusRoom.objects.select_related('building'), pk, 'Ruang kampus')
    if request.method == 'GET':
        data = serialize_room_brief(room)
        schedules = (
            CourseSchedule.objects.select_related('course', 'course__teacher', 'room', 'room__building')
            .filter(room=room)
            .order_by('day_of_week', 'start_time')
        )
        data['schedules'] = [serialize_schedule(s) for s in schedules]
        return data

    _require_staff(request)
    if request.method == 'DELETE':
        code = room.code
        room.delete()
        return {'message': f"Ruang '{code}' berhasil dihapus."}

    body = parse_json_body(request)
    if 'name' in body and body['name']:
        room.name = str(body['name']).strip()
    if 'floor' in body:
        room.floor = parse_int_param(body['floor'], 'floor', minimum=1)
    if 'capacity' in body:
        room.capacity = parse_int_param(body['capacity'], 'capacity', minimum=1)
    if 'room_type' in body:
        room.room_type = body['room_type']
    if 'is_active' in body:
        room.is_active = bool(body['is_active'])
    room.full_clean()
    room.save()
    return serialize_room_brief(room)


# ---------------------------------------------------------------------------
# 5. Course Schedules API (Jadwal Mingguan Matkul + Anti-Bentrok Ruangan)
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET', 'POST'))
def schedules_list_create(request):
    if request.method == 'GET':
        qs = CourseSchedule.objects.select_related(
            'course', 'course__teacher', 'room', 'room__building'
        )
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(course__name__icontains=search)
                | Q(course__code__icontains=search)
                | Q(room__code__icontains=search)
                | Q(room__building__name__icontains=search)
                | Q(notes__icontains=search)
            )
        day = parse_int_param(request.GET.get('day'), 'day', minimum=1, maximum=7)
        if day is not None:
            qs = qs.filter(day_of_week=day)
        course_id = parse_int_param(request.GET.get('course_id'), 'course_id', minimum=1)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)
        room_id = parse_int_param(request.GET.get('room_id'), 'room_id', minimum=1)
        if room_id is not None:
            qs = qs.filter(room_id=room_id)
        building_code = (request.GET.get('building_code') or '').strip()
        if building_code:
            qs = qs.filter(room__building__code__iexact=building_code)
        session_type = (request.GET.get('session_type') or '').strip()
        if session_type:
            qs = qs.filter(session_type=session_type)

        allowed_sort = {
            'id': 'id',
            'day_of_week': 'day_of_week',
            'start_time': 'start_time',
            'course_name': 'course__name',
            'room_code': 'room__code',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering=('day_of_week', 'start_time'))
        return paginate_queryset(qs, request, serialize_schedule)

    user = _require_roles(request, TEACHER_OR_ADMIN)
    body = parse_json_body(request)
    course_id = parse_int_param(body.get('course_id'), 'course_id', minimum=1)
    if not course_id:
        raise ApiError("Field 'course_id' wajib diisi.", status=400)
    course = _get_or_404(Course.objects.select_related('teacher'), course_id, 'Mata kuliah')

    if not (user.is_staff or user.is_superuser or course.teacher_id == user.pk):
        raise ApiError(
            'Hanya dosen pengampu mata kuliah ini atau Administrator yang dapat menambah jadwal kuliah.',
            status=403,
            code='permission_denied',
        )

    room = None
    if body.get('room_id'):
        room = _get_or_404(
            CampusRoom.objects.select_related('building'),
            parse_int_param(body.get('room_id'), 'room_id', minimum=1),
            'Ruang kampus',
        )

    schedule = CourseSchedule(
        course=course,
        room=room,
        day_of_week=parse_int_param(body.get('day_of_week'), 'day_of_week', minimum=1, maximum=7),
        start_time=_parse_time_field(body.get('start_time'), 'start_time'),
        end_time=_parse_time_field(body.get('end_time'), 'end_time'),
        session_type=body.get('session_type', 'lecture'),
        notes=(body.get('notes') or '').strip(),
    )
    if schedule.day_of_week is None:
        raise ApiError("Field 'day_of_week' (1=Senin .. 7=Minggu) wajib diisi.", status=400)

    schedule.full_clean()
    schedule.save()
    return serialize_schedule(schedule), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'))
def schedule_detail(request, pk: int):
    schedule = _get_or_404(
        CourseSchedule.objects.select_related('course', 'course__teacher', 'room', 'room__building'),
        pk,
        'Jadwal kuliah',
    )
    if request.method == 'GET':
        return serialize_schedule(schedule)

    user = _require_auth(request)
    if not (user.is_staff or user.is_superuser or schedule.course.teacher_id == user.pk):
        raise ApiError(
            'Akses ditolak. Anda bukan pengampu jadwal mata kuliah ini.',
            status=403,
            code='permission_denied',
        )

    if request.method == 'DELETE':
        schedule.delete()
        return {'message': 'Jadwal kuliah berhasil dihapus.'}

    body = parse_json_body(request)
    if 'day_of_week' in body:
        schedule.day_of_week = parse_int_param(body['day_of_week'], 'day_of_week', minimum=1, maximum=7)
    if 'start_time' in body:
        schedule.start_time = _parse_time_field(body['start_time'], 'start_time')
    if 'end_time' in body:
        schedule.end_time = _parse_time_field(body['end_time'], 'end_time')
    if 'room_id' in body:
        schedule.room = (
            _get_or_404(CampusRoom.objects.select_related('building'), int(body['room_id']), 'Ruang kampus')
            if body['room_id']
            else None
        )
    if 'session_type' in body:
        schedule.session_type = body['session_type']
    if 'notes' in body:
        schedule.notes = (body.get('notes') or '').strip()

    schedule.full_clean()
    schedule.save()
    return serialize_schedule(schedule)


# ---------------------------------------------------------------------------
# 6. Academic Calendar Events API (Kalender Matkul, UTS/UAS, Tugas, Seminar)
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET', 'POST'))
def events_list_create(request):
    if request.method == 'GET':
        qs = AcademicEvent.objects.select_related('course', 'building', 'created_by')
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(course__name__icontains=search)
                | Q(building__name__icontains=search)
            )
        event_type = (request.GET.get('event_type') or '').strip()
        if event_type:
            qs = qs.filter(event_type=event_type)
        course_id = parse_int_param(request.GET.get('course_id'), 'course_id', minimum=1)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)
        building_id = parse_int_param(request.GET.get('building_id'), 'building_id', minimum=1)
        if building_id is not None:
            qs = qs.filter(building_id=building_id)
        month = (request.GET.get('month') or '').strip()
        if month:
            parts = month.split('-')
            if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
                raise ApiError("Parameter 'month' harus berformat YYYY-MM (mis. 2026-12).", status=400)
            year_num, month_num = int(parts[0]), int(parts[1])
            if not (1 <= month_num <= 12):
                raise ApiError("Bulan pada parameter 'month' harus antara 01 sampai 12.", status=400)
            qs = qs.filter(start_date__year=year_num, start_date__month=month_num)
        if request.GET.get('important') in ('1', 'true', 'True'):
            qs = qs.filter(is_important=True)
        if request.GET.get('upcoming') in ('1', 'true', 'True'):
            qs = qs.filter(end_date__gte=timezone.now())

        allowed_sort = {
            'id': 'id',
            'start_date': 'start_date',
            'end_date': 'end_date',
            'title': 'title',
            'event_type': 'event_type',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering='start_date')
        return paginate_queryset(qs, request, serialize_event)

    user = _require_roles(request, TEACHER_OR_ADMIN)
    body = parse_json_body(request)
    title = (body.get('title') or '').strip()
    if not title:
        raise ApiError("Field 'title' (judul agenda) wajib diisi.", status=400)

    course = None
    if body.get('course_id'):
        course = _get_or_404(Course.objects, parse_int_param(body['course_id'], 'course_id', minimum=1), 'Mata kuliah')
    building = None
    if body.get('building_id'):
        building = _get_or_404(
            CampusBuilding.objects,
            parse_int_param(body['building_id'], 'building_id', minimum=1),
            'Gedung kampus',
        )

    start_dt = _parse_dt_field(body.get('start_date'), 'start_date')
    end_dt = _parse_dt_field(body.get('end_date') or body.get('start_date'), 'end_date')

    ev = AcademicEvent(
        title=title,
        description=(body.get('description') or '-').strip(),
        event_type=body.get('event_type', 'announcement'),
        course=course,
        building=building,
        start_date=start_dt,
        end_date=end_dt,
        is_important=bool(body.get('is_important', False)),
        created_by=user,
    )
    ev.full_clean()
    ev.save()
    return serialize_event(ev), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'))
def event_detail(request, pk: int):
    ev = _get_or_404(
        AcademicEvent.objects.select_related('course', 'building', 'created_by'),
        pk,
        'Agenda kalender',
    )
    if request.method == 'GET':
        return serialize_event(ev)

    user = _require_auth(request)
    is_owner = ev.created_by_id == user.pk or (ev.course_id and ev.course.teacher_id == user.pk)
    if not (user.is_staff or user.is_superuser or is_owner):
        raise ApiError(
            'Akses ditolak. Hanya pembuat agenda, dosen mata kuliah terkait, atau Admin yang dapat mengubahnya.',
            status=403,
            code='permission_denied',
        )

    if request.method == 'DELETE':
        ev.delete()
        return {'message': 'Agenda kalender berhasil dihapus.'}

    body = parse_json_body(request)
    if 'title' in body:
        title = (body.get('title') or '').strip()
        if not title:
            raise ApiError("Field 'title' tidak boleh kosong.", status=400)
        ev.title = title
    if 'description' in body:
        ev.description = (body.get('description') or '').strip()
    if 'event_type' in body:
        ev.event_type = body['event_type']
    if 'start_date' in body:
        ev.start_date = _parse_dt_field(body['start_date'], 'start_date')
    if 'end_date' in body:
        ev.end_date = _parse_dt_field(body['end_date'], 'end_date')
    if 'is_important' in body:
        ev.is_important = bool(body['is_important'])
    if 'course_id' in body:
        ev.course = _get_or_404(Course.objects, int(body['course_id']), 'Mata kuliah') if body['course_id'] else None
    if 'building_id' in body:
        ev.building = (
            _get_or_404(CampusBuilding.objects, int(body['building_id']), 'Gedung kampus')
            if body['building_id']
            else None
        )

    ev.full_clean()
    ev.save()
    return serialize_event(ev)


# ---------------------------------------------------------------------------
# 7. Course Materials & Comments API
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET', 'POST'))
def materials_list_create(request):
    if request.method == 'GET':
        qs = CourseContent.objects.select_related('course_id')
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(course_id__name__icontains=search)
            )
        course_id = parse_int_param(request.GET.get('course_id'), 'course_id', minimum=1)
        if course_id is not None:
            qs = qs.filter(course_id_id=course_id)

        allowed_sort = {'id': 'id', 'name': 'name', 'created_at': 'created_at'}
        qs = apply_sorting(qs, request, allowed_sort, default_ordering='id')
        hide_links = getattr(request, 'api_role', ROLE_GUEST) == ROLE_GUEST
        return paginate_queryset(qs, request, lambda item: serialize_material(item, hide_links=hide_links))

    user = _require_roles(request, TEACHER_OR_ADMIN)
    body = parse_json_body(request)
    course_id = parse_int_param(body.get('course_id'), 'course_id', minimum=1)
    if not course_id:
        raise ApiError("Field 'course_id' wajib diisi.", status=400)
    course = _get_or_404(Course.objects, course_id, 'Mata kuliah')
    if not (user.is_staff or user.is_superuser or course.teacher_id == user.pk):
        raise ApiError(
            'Hanya pengajar mata kuliah terkait atau Administrator yang dapat menambah materi.',
            status=403,
            code='permission_denied',
        )
    name = (body.get('name') or '').strip()
    if not name:
        raise ApiError("Field 'name' (judul materi) wajib diisi.", status=400)

    parent = None
    if body.get('parent_id'):
        parent = _get_or_404(CourseContent.objects, int(body['parent_id']), 'Induk materi')

    content = CourseContent(
        course_id=course,
        parent_id=parent,
        name=name,
        description=(body.get('description') or '-').strip(),
        video_url=(body.get('video_url') or '').strip() or None,
    )
    content.full_clean()
    content.save()
    return serialize_material(content), 201


@api_endpoint(methods=('GET', 'POST'))
def material_comments(request, pk: int):
    content = _get_or_404(CourseContent.objects.select_related('course_id'), pk, 'Materi belajar')
    if request.method == 'GET':
        qs = (
            Comment.objects.select_related('member_id__user_id')
            .filter(content_id=content)
            .order_by('-created_at')
        )
        return paginate_queryset(
            qs,
            request,
            lambda c: {
                'id': c.pk,
                'comment': c.comment,
                'author': c.member_id.user_id.username,
                'role': c.member_id.roles,
                'created_at': c.created_at.isoformat(),
            },
        )

    user = _require_auth(request)
    member = CourseMember.objects.filter(course_id=content.course_id, user_id=user).first()
    if not member:
        raise ApiError(
            'Anda harus terdaftar sebagai peserta/asisten mata kuliah ini untuk mengirim komentar.',
            status=403,
            code='membership_required',
        )
    body = parse_json_body(request)
    text = (body.get('comment') or '').strip()
    if not text:
        raise ApiError("Field 'comment' tidak boleh kosong.", status=400)

    c_obj = Comment(content_id=content, member_id=member, comment=text)
    c_obj.full_clean()
    c_obj.save()
    return {
        'id': c_obj.pk,
        'comment': c_obj.comment,
        'author': user.username,
        'role': member.roles,
        'created_at': c_obj.created_at.isoformat(),
    }, 201


# ---------------------------------------------------------------------------
# 8. Personal Study Tasks API (Terproteksi Auth per Pengguna)
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET', 'POST'), auth_required=True)
def tasks_list_create(request):
    user = request.api_user
    if request.method == 'GET':
        qs = StudyTask.objects.select_related('course').filter(user=user)
        search = (request.GET.get('search') or request.GET.get('q') or '').strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(notes__icontains=search))
        status_val = (request.GET.get('status') or '').strip()
        if status_val:
            qs = qs.filter(status=status_val)
        priority_val = (request.GET.get('priority') or '').strip()
        if priority_val:
            qs = qs.filter(priority=priority_val)
        course_id = parse_int_param(request.GET.get('course_id'), 'course_id', minimum=1)
        if course_id is not None:
            qs = qs.filter(course_id=course_id)

        allowed_sort = {
            'id': 'id',
            'due_date': 'due_date',
            'priority': 'priority',
            'status': 'status',
            'created_at': 'created_at',
        }
        qs = apply_sorting(qs, request, allowed_sort, default_ordering=('due_date', '-id'))
        return paginate_queryset(qs, request, serialize_task)

    body = parse_json_body(request)
    title = (body.get('title') or '').strip()
    if not title:
        raise ApiError("Field 'title' wajib diisi.", status=400)
    course = None
    if body.get('course_id'):
        course = _get_or_404(Course.objects, parse_int_param(body['course_id'], 'course_id', minimum=1), 'Mata kuliah')

    task = StudyTask(
        user=user,
        course=course,
        title=title,
        notes=(body.get('notes') or '').strip(),
        due_date=_parse_optional_date(body.get('due_date'), 'due_date'),
        priority=body.get('priority', 'medium'),
        status=body.get('status', 'todo'),
    )
    task.full_clean()
    task.save()
    return serialize_task(task), 201


@api_endpoint(methods=('GET', 'PUT', 'PATCH', 'DELETE'), auth_required=True)
def task_detail(request, pk: int):
    task = _get_or_404(StudyTask.objects.select_related('course'), pk, 'Target belajar')
    if task.user_id != request.api_user.pk:
        raise ApiError('Akses ditolak. Target belajar ini milik pengguna lain.', status=403, code='permission_denied')

    if request.method == 'GET':
        return serialize_task(task)

    if request.method == 'DELETE':
        task.delete()
        return {'message': 'Target belajar berhasil dihapus.'}

    body = parse_json_body(request)
    if 'title' in body:
        title = (body.get('title') or '').strip()
        if not title:
            raise ApiError("Field 'title' tidak boleh kosong.", status=400)
        task.title = title
    if 'notes' in body:
        task.notes = (body.get('notes') or '').strip()
    if 'due_date' in body:
        task.due_date = _parse_optional_date(body.get('due_date'), 'due_date')
    if 'priority' in body:
        task.priority = body['priority']
    if 'status' in body:
        task.status = body['status']
    if 'course_id' in body:
        task.course = _get_or_404(Course.objects, int(body['course_id']), 'Mata kuliah') if body['course_id'] else None

    task.full_clean()
    task.save()
    return serialize_task(task)


# ---------------------------------------------------------------------------
# 9. My Students API (Khusus Dosen untuk kelas yang diampu, & Admin semua)
# ---------------------------------------------------------------------------

@api_endpoint(methods=('GET',), auth_required=True, allowed_roles=TEACHER_OR_ADMIN)
def my_students_view(request):
    user = request.api_user
    role = request.api_role
    qs = CourseMember.objects.select_related('user_id', 'course_id', 'course_id__teacher')
    if role == ROLE_TEACHER:
        qs = qs.filter(course_id__teacher=user)

    search = (request.GET.get('search') or request.GET.get('q') or '').strip()
    if search:
        qs = qs.filter(
            Q(user_id__username__icontains=search)
            | Q(user_id__first_name__icontains=search)
            | Q(user_id__last_name__icontains=search)
            | Q(course_id__name__icontains=search)
        )
    course_id = parse_int_param(request.GET.get('course_id'), 'course_id', minimum=1)
    if course_id is not None:
        qs = qs.filter(course_id_id=course_id)
    role_filter = (request.GET.get('role') or '').strip()
    if role_filter in ('std', 'ast'):
        qs = qs.filter(roles=role_filter)

    allowed_sort = {
        'id': 'id',
        'username': 'user_id__username',
        'course_name': 'course_id__name',
        'created_at': 'created_at',
    }
    qs = apply_sorting(qs, request, allowed_sort, default_ordering=('course_id__name', 'user_id__username'))
    return paginate_queryset(
        qs,
        request,
        lambda m: {
            'membership_id': m.pk,
            'student_id': m.user_id_id,
            'username': m.user_id.username,
            'full_name': m.user_id.get_full_name() or m.user_id.username,
            'email': m.user_id.email,
            'role': m.roles,
            'role_label': m.get_roles_display(),
            'course': {
                'id': m.course_id_id,
                'code': m.course_id.code,
                'name': m.course_id.name,
                'teacher': m.course_id.teacher.get_full_name() or m.course_id.teacher.username,
            },
            'joined_at': m.created_at.isoformat(),
        },
    )
