from django.contrib import admin

from .models import Assignment, Exercise, LearningMaterial, MusicClass, Profile, Submission


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
    search_fields = ("user__username", "user__email")


@admin.register(MusicClass)
class MusicClassAdmin(admin.ModelAdmin):
    list_display = ("name", "teacher", "created_at")
    search_fields = ("name", "teacher__username")
    filter_horizontal = ("students",)


@admin.register(LearningMaterial)
class LearningMaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "teacher", "music_class", "created_at")
    list_filter = ("kind",)


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ("title", "area", "teacher", "music_class", "created_at")
    list_filter = ("area",)


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("exercise", "student", "assigned_by", "due_date", "created_at")
    list_filter = ("exercise__area", "due_date")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("assignment", "student", "submitted_at", "reviewed_at")
    list_filter = ("reviewed_at", "assignment__exercise__area")
    readonly_fields = ("analysis", "submitted_at")
