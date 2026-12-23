from django.contrib import admin
from .models import (
    AcademicEvent,
    CampusBuilding,
    CampusRoom,
    Comment,
    Completion,
    Course,
    CourseContent,
    CourseMember,
    CourseSchedule,
    RevokedToken,
    StudyTask,
)


@admin.register(CampusBuilding)
class CampusBuildingAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'floors', 'open_hours')
    list_filter = ('category',)
    search_fields = ('code', 'name', 'facilities')


@admin.register(CampusRoom)
class CampusRoomAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'building', 'floor', 'capacity', 'room_type', 'is_active')
    list_filter = ('room_type', 'building', 'is_active')
    search_fields = ('code', 'name')
    list_select_related = ('building',)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'credits', 'semester', 'price', 'teacher')
    list_filter = ('semester', 'credits')
    search_fields = ('code', 'name', 'description')
    list_select_related = ('teacher',)


@admin.register(CourseMember)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('course_id', 'user_id', 'roles')
    list_filter = ('roles',)
    list_select_related = ('course_id', 'user_id')


@admin.register(CourseContent)
class ContentAdmin(admin.ModelAdmin):
    list_display = ('name', 'course_id', 'parent_id')
    list_select_related = ('course_id', 'parent_id')


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('comment', 'content_id', 'member_id', 'created_at')
    list_select_related = ('content_id', 'member_id__course_id', 'member_id__user_id')


@admin.register(Completion)
class CompletionAdmin(admin.ModelAdmin):
    list_display = ('member_id', 'content_id', 'last_update')
    list_select_related = ('content_id', 'member_id__course_id', 'member_id__user_id')


@admin.register(CourseSchedule)
class CourseScheduleAdmin(admin.ModelAdmin):
    list_display = ('course', 'day_of_week', 'start_time', 'end_time', 'room', 'session_type')
    list_filter = ('day_of_week', 'session_type')
    list_select_related = ('course', 'room', 'room__building')


@admin.register(AcademicEvent)
class AcademicEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'start_date', 'end_date', 'course', 'building', 'is_important')
    list_filter = ('event_type', 'is_important')
    search_fields = ('title', 'description')
    list_select_related = ('course', 'building')


@admin.register(StudyTask)
class StudyTaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'course', 'priority', 'status', 'due_date')
    list_filter = ('status', 'priority')
    search_fields = ('title', 'user__username')
    list_select_related = ('user', 'course')


@admin.register(RevokedToken)
class RevokedTokenAdmin(admin.ModelAdmin):
    list_display = ('jti', 'revoked_at', 'expires_at')
