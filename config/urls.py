from django.contrib import admin
from django.contrib.auth import views as auth_views
from django_prometheus import exports
from django.urls import include, path

from music_tutor import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/signup/", views.signup, name="signup"),
    path("health/", views.health, name="health"),
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("classes/", views.class_list, name="classes"),
    path("classes/create/", views.class_create, name="class-create"),
    path("classes/<int:pk>/", views.class_detail, name="class-detail"),
    path("classes/<int:pk>/enroll/", views.enroll_student, name="class-enroll"),
    path("classes/<int:pk>/register-student/", views.student_register, name="student-register"),
    path("materials/", views.material_list, name="materials"),
    path("materials/create/", views.material_create, name="material-create"),
    path("exercises/", views.exercise_list, name="exercises"),
    path("exercises/create/", views.exercise_create, name="exercise-create"),
    path("exercises/<int:pk>/", views.exercise_detail, name="exercise-detail"),
    path("assignments/create/", views.assignment_create, name="assignment-create"),
    path("assignments/<int:pk>/", views.assignment_detail, name="assignment-detail"),
    path("submissions/<int:pk>/feedback/", views.review_submission, name="submission-feedback"),
    path("submissions/<int:pk>/audio/", views.submission_file, name="submission-audio"),
    path("materials/<int:pk>/file/", views.material_file, name="material-file"),
    path("exercises/<int:pk>/audio/", views.exercise_file, name="exercise-audio"),
    path("progress/", views.progress, name="progress"),
    path("metrics/", exports.ExportToDjangoView, name="metrics"),
]
