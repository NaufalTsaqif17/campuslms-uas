from functools import wraps

from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.vary import vary_on_headers

from .permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_GUEST,
    ROLE_STUDENT,
    ROLE_TEACHER,
    SECTION_PERMISSIONS,
    access_denied_response,
    get_role_label,
    get_user_role,
    has_portal_access,
)


def build_portal_context(request, section='dashboard', **extra):
    user = request.user if getattr(request, 'user', None) and request.user.is_authenticated else None
    role = get_user_role(user)
    full_name = (user.get_full_name() or user.username) if user else 'Pengunjung Guest'
    username = user.username if user else 'guest'
    initials = (username[:2] if user else 'GS').upper()

    return {
        'section': section,
        'portal_role': role,
        'portal_role_label': get_role_label(role),
        'portal_full_name': full_name,
        'portal_username': username,
        'portal_initials': initials,
        'is_guest': role == ROLE_GUEST,
        'is_student': role == ROLE_STUDENT,
        'is_teacher': role == ROLE_TEACHER,
        'is_admin': role == ROLE_ADMIN,
        'can_access_authenticated': role in (ROLE_STUDENT, ROLE_TEACHER, ROLE_ADMIN),
        'can_access_community': role in (ROLE_TEACHER, ROLE_ADMIN),
        'can_access_admin_tools': role == ROLE_ADMIN,
        **extra,
    }


def page(request, section='dashboard', **context):
    if not has_portal_access(request):
        login_url = reverse('login')
        next_path = request.get_full_path()
        if next_path and next_path != '/':
            return redirect(f'{login_url}?next={next_path}')
        return redirect(login_url)

    user = request.user if request.user.is_authenticated else None
    role = get_user_role(user)
    allowed_roles = SECTION_PERMISSIONS.get(section, ALL_ROLES)
    if role not in allowed_roles:
        return access_denied_response(request, role, allowed_roles)

    return render(request, 'core/home.html', build_portal_context(request, section=section, **context))


def browser_page(section):
    """Browser menerima HTML (dengan cek login & RBAC); /api/ dan ?format=json tetap JSON."""
    def decorate(view):
        @wraps(view)
        @vary_on_headers('Accept')
        def wrapped(request, *args, **kwargs):
            wants_html = 'text/html' in request.headers.get('Accept', '')
            if (
                wants_html
                and not request.path.startswith('/api/')
                and request.GET.get('format') != 'json'
            ):
                return page(request, section, object_id=kwargs.get('pk', ''))
            return view(request, *args, **kwargs)
        return wrapped
    return decorate
