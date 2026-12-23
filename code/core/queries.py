from django.db.models import Prefetch
from .models import Course, CourseMember


def course_rows(optimized=False, teacher=None):
    courses = Course.objects.order_by('id')
    if teacher is not None:
        courses = courses.filter(teacher=teacher)
    if optimized:
        courses = courses.select_related('teacher')
    return [{
        'id': c.id,
        'code': c.code,
        'name': c.name,
        'description': c.description,
        'credits': c.credits,
        'semester': c.semester,
        'price': c.price,
        'teacher': {'id': c.teacher.id, 'username': c.teacher.username},
    } for c in courses]


def member_rows(optimized=False, teacher=None):
    courses = Course.objects.order_by('id')
    if teacher is not None:
        courses = courses.filter(teacher=teacher)
    if optimized:
        courses = courses.prefetch_related(Prefetch(
            'coursemember_set',
            queryset=CourseMember.objects.select_related('user_id').order_by('id'),
        ))
    result = []
    for c in courses:
        members = c.coursemember_set.all()
        if not optimized:
            members = members.order_by('id')
        result.append({
            'id': c.id,
            'code': c.code,
            'name': c.name,
            'members': [
                {
                    'id': m.user_id_id,
                    'username': m.user_id.username,
                    'first_name': m.user_id.first_name,
                    'last_name': m.user_id.last_name,
                    'email': m.user_id.email,
                    'roles': m.roles,
                }
                for m in members
            ],
        })
    return result
