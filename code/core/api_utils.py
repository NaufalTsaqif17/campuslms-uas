import json
import math
import time
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .api_auth import AuthError, resolve_request_user
from .permissions import get_role_label, get_user_role


class ApiError(Exception):
    def __init__(self, detail, status: int = 400, code: str = 'bad_request', errors=None):
        super().__init__(str(detail))
        self.detail = detail
        self.status = status
        self.code = code
        self.errors = errors


def get_client_ip(request) -> str:
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '127.0.0.1') or '127.0.0.1'


def check_throttle(request, user, explicit_scope: str | None = None) -> dict:
    """Memeriksa & memperbarui kuota rate-limit (throttling) berbasis cache."""
    rates = getattr(settings, 'API_THROTTLE_RATES', {})
    scope = explicit_scope or ('user' if user is not None else 'anon')
    limit, window = rates.get(scope, (60, 60))

    ident = f'u:{user.pk}' if (user is not None and scope != 'auth') else f'ip:{get_client_ip(request)}'
    cache_key = f'campuslms:throttle:{scope}:{ident}'
    now_ts = int(time.time())

    bucket = cache.get(cache_key)
    if not bucket or bucket.get('reset', 0) <= now_ts:
        bucket = {'count': 1, 'reset': now_ts + window}
    else:
        bucket['count'] += 1

    ttl = max(1, bucket['reset'] - now_ts)
    cache.set(cache_key, bucket, timeout=ttl)

    remaining = max(0, limit - bucket['count'])
    retry_after = max(1, bucket['reset'] - now_ts)
    return {
        'allowed': bucket['count'] <= limit,
        'scope': scope,
        'limit': limit,
        'remaining': remaining,
        'reset': bucket['reset'],
        'retry_after': retry_after,
    }


def attach_api_headers(response: HttpResponse, rate_info: dict | None = None) -> HttpResponse:
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, Accept'
    response['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
    if rate_info:
        response['X-RateLimit-Limit'] = str(rate_info['limit'])
        response['X-RateLimit-Remaining'] = str(rate_info['remaining'])
        response['X-RateLimit-Reset'] = str(rate_info['reset'])
        response['X-RateLimit-Scope'] = rate_info['scope']
    return response


def parse_json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError('Payload harus berformat JSON yang valid.', status=400, code='invalid_json') from exc
    if not isinstance(data, dict):
        raise ApiError('Payload JSON harus berupa objek {...}.', status=400, code='invalid_json_object')
    return data


def parse_int_param(raw_value, field_name: str, default=None, minimum=None, maximum=None):
    if raw_value is None or raw_value == '':
        return default
    try:
        value = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ApiError(f"Parameter '{field_name}' harus berupa bilangan bulat.", status=400) from exc
    if minimum is not None and value < minimum:
        raise ApiError(f"Parameter '{field_name}' minimal bernilai {minimum}.", status=400)
    if maximum is not None and value > maximum:
        raise ApiError(f"Parameter '{field_name}' maksimal bernilai {maximum}.", status=400)
    return value


def apply_sorting(queryset, request, allowed_fields: dict[str, str], default_ordering: str | tuple[str, ...]):
    """Menerapkan pengurutan (?ordering=field,-field atau ?sort=field) dengan validasi whitelist."""
    raw = (request.GET.get('ordering') or request.GET.get('sort') or '').strip()
    if not raw:
        if isinstance(default_ordering, (list, tuple)):
            return queryset.order_by(*default_ordering)
        return queryset.order_by(default_ordering)

    order_clauses = []
    for token in raw.split(','):
        token = token.strip()
        if not token:
            continue
        desc = token.startswith('-')
        clean_name = token[1:] if desc else (token[1:] if token.startswith('+') else token)
        if clean_name not in allowed_fields:
            valid_list = ', '.join(sorted(allowed_fields.keys()))
            raise ApiError(
                f"Field sorting '{clean_name}' tidak didukung. Pilihan valid: {valid_list}.",
                status=400,
                code='invalid_ordering',
            )
        target = allowed_fields[clean_name]
        order_clauses.append(f'-{target}' if desc else target)

    if not order_clauses:
        return queryset
    return queryset.order_by(*order_clauses)


def _build_page_link(request, page_number: int, page_size: int) -> str:
    query = request.GET.copy()
    query['page'] = str(page_number)
    query['page_size'] = str(page_size)
    return f'{request.path}?{urlencode(query, doseq=True)}'


def paginate_queryset(queryset, request, serializer_fn) -> dict:
    """Membagi hasil QuerySet ke format halaman standar (count, page, page_size, total_pages, next, previous, results)."""
    default_size = getattr(settings, 'API_DEFAULT_PAGE_SIZE', 10)
    max_size = getattr(settings, 'API_MAX_PAGE_SIZE', 100)
    page = parse_int_param(request.GET.get('page'), 'page', default=1, minimum=1)
    page_size = parse_int_param(
        request.GET.get('page_size'),
        'page_size',
        default=default_size,
        minimum=1,
        maximum=max_size,
    )

    total_count = queryset.count()
    total_pages = max(1, math.ceil(total_count / page_size)) if total_count else 1
    offset = (page - 1) * page_size
    items = list(queryset[offset:offset + page_size])

    next_url = _build_page_link(request, page + 1, page_size) if page < total_pages and total_count > 0 else None
    prev_url = _build_page_link(request, page - 1, page_size) if page > 1 and total_count > 0 else None

    return {
        'count': total_count,
        'page': page,
        'page_size': page_size,
        'total_pages': total_pages,
        'next': next_url,
        'previous': prev_url,
        'results': [serializer_fn(item) for item in items],
    }


def api_endpoint(
    methods=('GET',),
    auth_required: bool = False,
    staff_required: bool = False,
    allowed_roles: tuple[str, ...] | None = None,
    throttle_scope: str | None = None,
):
    """Decorator endpoint REST API v1 dengan penanganan CORS, Auth JWT, RBAC, Throttling, & Error JSON."""
    allowed_methods = tuple(m.upper() for m in methods)

    def decorator(view_func):
        @csrf_exempt
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if request.method == 'OPTIONS':
                resp = HttpResponse(status=204)
                return attach_api_headers(resp)

            if request.method not in allowed_methods:
                resp = JsonResponse(
                    {
                        'error': 'method_not_allowed',
                        'detail': f'Metode {request.method} tidak diizinkan pada endpoint ini.',
                        'allowed_methods': list(allowed_methods),
                    },
                    status=405,
                )
                resp['Allow'] = ', '.join(allowed_methods)
                return attach_api_headers(resp)

            rate_info = None
            try:
                user, token_payload = resolve_request_user(request)
                role = get_user_role(user)
                request.api_user = user
                request.api_role = role
                request.jwt_payload = token_payload

                rate_info = check_throttle(request, user, explicit_scope=throttle_scope)
                if not rate_info['allowed']:
                    resp = JsonResponse(
                        {
                            'error': 'rate_limit_exceeded',
                            'detail': 'Batas permintaan API terlampaui (throttling aktif). Silakan tunggu sebentar.',
                            'retry_after_seconds': rate_info['retry_after'],
                            'limit': rate_info['limit'],
                            'scope': rate_info['scope'],
                        },
                        status=429,
                    )
                    resp['Retry-After'] = str(rate_info['retry_after'])
                    return attach_api_headers(resp, rate_info)

                if (auth_required or staff_required or (allowed_roles and 'guest' not in allowed_roles)) and user is None:
                    raise AuthError(
                        'Autentikasi diperlukan. Sertakan header Authorization: Bearer <access_token> atau login terlebih dahulu.',
                        code='authentication_required',
                    )

                if staff_required and not (user.is_staff or user.is_superuser):
                    raise ApiError(
                        'Akses ditolak. Endpoint ini memerlukan hak akses Administrator.',
                        status=403,
                        code='permission_denied',
                    )

                if allowed_roles and role not in allowed_roles:
                    allowed_labels = ', '.join(get_role_label(r) for r in allowed_roles)
                    raise ApiError(
                        f'Akses ditolak. Peran Anda ({get_role_label(role)}) tidak memiliki izin; khusus: {allowed_labels}.',
                        status=403,
                        code='permission_denied',
                    )

                result = view_func(request, *args, **kwargs)
                if isinstance(result, HttpResponse):
                    return attach_api_headers(result, rate_info)
                status_code = 200
                payload = result
                if isinstance(result, tuple) and len(result) == 2:
                    payload, status_code = result
                resp = JsonResponse(payload, status=status_code, safe=isinstance(payload, dict))
                return attach_api_headers(resp, rate_info)

            except AuthError as exc:
                resp = JsonResponse({'error': exc.code, 'detail': exc.detail}, status=exc.status)
                return attach_api_headers(resp, rate_info)
            except ApiError as exc:
                body = {'error': exc.code, 'detail': exc.detail}
                if exc.errors is not None:
                    body['errors'] = exc.errors
                resp = JsonResponse(body, status=exc.status)
                return attach_api_headers(resp, rate_info)
            except ValidationError as exc:
                errors = exc.message_dict if hasattr(exc, 'message_dict') else exc.messages
                detail_msg = '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)
                resp = JsonResponse(
                    {
                        'error': 'validation_error',
                        'detail': detail_msg,
                        'errors': errors,
                    },
                    status=400,
                )
                return attach_api_headers(resp, rate_info)

        return wrapped

    return decorator
