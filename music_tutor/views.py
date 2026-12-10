import mimetypes
import logging

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError, OperationalError, connection
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .analysis import AudioAnalysisError, analyze_audio
from .forms import (
    AssignmentForm,
    EnrollmentForm,
    ExerciseForm,
    LearningMaterialForm,
    MusicClassForm,
    SignupForm,
    StudentRegistrationForm,
    SubmissionForm,
    TeacherFeedbackForm,
)
from .models import Assignment, Exercise, LearningMaterial, MusicClass, Profile, Submission

logger = logging.getLogger(__name__)


def _role(user):
    if user.is_superuser or user.is_staff:
        return Profile.Role.ADMINISTRATOR
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile.role


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your HarmonyClass account is ready.")
        return redirect("dashboard")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def dashboard(request):
    role = _role(request.user)
    context = {"role": role}
    if role == Profile.Role.ADMINISTRATOR:
        context.update(
            user_count=User.objects.count(),
            teacher_count=Profile.objects.filter(role=Profile.Role.TEACHER).count(),
            student_count=Profile.objects.filter(role=Profile.Role.STUDENT).count(),
            class_count=MusicClass.objects.count(),
            recent_submissions=Submission.objects.select_related(
                "student", "assignment__exercise"
            )[:5],
        )
    elif role == Profile.Role.TEACHER:
        classes = MusicClass.objects.filter(teacher=request.user).annotate(
            student_count=Count("students", distinct=True)
        )
        context.update(
            classes=classes,
            exercises=Exercise.objects.filter(teacher=request.user)[:5],
            pending_submissions=Submission.objects.filter(
                assignment__assigned_by=request.user, reviewed_at__isnull=True
            ).select_related("student", "assignment__exercise")[:6],
            pending_count=Submission.objects.filter(
                assignment__assigned_by=request.user, reviewed_at__isnull=True
            ).count(),
            student_count=User.objects.filter(enrolled_music_classes__teacher=request.user)
            .distinct()
            .count(),
        )
    else:
        context.update(
            assignments=Assignment.objects.filter(student=request.user)
            .select_related("exercise", "assigned_by")
            .prefetch_related("submissions"),
            materials=LearningMaterial.objects.filter(
                models_q_for_student(request.user)
            ).select_related("teacher")[:5],
            recent_submissions=Submission.objects.filter(student=request.user)
            .select_related("assignment__exercise")[:5],
        )
    return render(request, "dashboard.html", context)


def models_q_for_student(user):
    from django.db.models import Q

    return Q(music_class__isnull=True) | Q(music_class__students=user)


@login_required
def class_list(request):
    role = _role(request.user)
    if role == Profile.Role.ADMINISTRATOR:
        classes = MusicClass.objects.select_related("teacher").annotate(
            student_count=Count("students", distinct=True)
        )
    elif role == Profile.Role.TEACHER:
        classes = MusicClass.objects.filter(teacher=request.user).annotate(
            student_count=Count("students", distinct=True)
        )
    else:
        classes = MusicClass.objects.filter(students=request.user).select_related("teacher")
    return render(request, "classes/list.html", {"classes": classes, "role": role})


@login_required
def class_create(request):
    if _role(request.user) != Profile.Role.TEACHER:
        return HttpResponseForbidden("Only teachers can create classes.")
    form = MusicClassForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        music_class = form.save(commit=False)
        music_class.teacher = request.user
        music_class.save()
        messages.success(request, "Class created.")
        return redirect("class-detail", pk=music_class.pk)
    return render(request, "form_page.html", {"form": form, "title": "Create a class"})


@login_required
def class_detail(request, pk):
    music_class = get_object_or_404(MusicClass.objects.select_related("teacher"), pk=pk)
    role = _role(request.user)
    if role == Profile.Role.TEACHER and music_class.teacher_id != request.user.id:
        return HttpResponseForbidden("This class belongs to another teacher.")
    if role == Profile.Role.STUDENT and not music_class.students.filter(pk=request.user.pk).exists():
        return HttpResponseForbidden("You are not enrolled in this class.")
    if role not in (Profile.Role.ADMINISTRATOR, Profile.Role.TEACHER, Profile.Role.STUDENT):
        return HttpResponseForbidden()
    return render(
        request,
        "classes/detail.html",
        {
            "music_class": music_class,
            "role": role,
            "students": music_class.students.order_by("last_name", "username"),
            "exercises": music_class.exercises.all(),
            "materials": music_class.materials.all(),
        },
    )


@login_required
def enroll_student(request, pk):
    music_class = get_object_or_404(MusicClass, pk=pk, teacher=request.user)
    form = EnrollmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        music_class.students.add(student)
        messages.success(request, f"{student.get_username()} enrolled in {music_class.name}.")
        return redirect("class-detail", pk=music_class.pk)
    return render(
        request,
        "form_page.html",
        {"form": form, "title": f"Enroll a student in {music_class.name}"},
    )


@login_required
def student_register(request, pk):
    music_class = get_object_or_404(MusicClass, pk=pk, teacher=request.user)
    form = StudentRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        student = form.save()
        music_class.students.add(student)
        messages.success(
            request,
            f"Student account for {student.get_username()} created and enrolled in {music_class.name}.",
        )
        return redirect("class-detail", pk=music_class.pk)
    return render(
        request,
        "form_page.html",
        {"form": form, "title": f"Register a student in {music_class.name}"},
    )


@login_required
def material_list(request):
    role = _role(request.user)
    materials = LearningMaterial.objects.select_related("teacher", "music_class")
    if role == Profile.Role.TEACHER:
        materials = materials.filter(teacher=request.user)
    elif role == Profile.Role.STUDENT:
        materials = materials.filter(models_q_for_student(request.user))
    return render(request, "materials/list.html", {"materials": materials, "role": role})


@login_required
def material_create(request):
    if _role(request.user) != Profile.Role.TEACHER:
        return HttpResponseForbidden("Only teachers can upload learning materials.")
    form = LearningMaterialForm(request.user, request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        material = form.save(commit=False)
        material.teacher = request.user
        material.save()
        messages.success(request, "Learning material uploaded.")
        return redirect("materials")
    return render(request, "form_page.html", {"form": form, "title": "Upload learning material"})


@login_required
def exercise_list(request):
    role = _role(request.user)
    exercises = Exercise.objects.select_related("teacher", "music_class")
    if role == Profile.Role.TEACHER:
        exercises = exercises.filter(teacher=request.user)
    elif role == Profile.Role.STUDENT:
        exercises = exercises.filter(assignments__student=request.user).distinct()
    return render(request, "exercises/list.html", {"exercises": exercises, "role": role})


@login_required
def exercise_create(request):
    if _role(request.user) != Profile.Role.TEACHER:
        return HttpResponseForbidden("Only teachers can create exercises.")
    form = ExerciseForm(request.user, request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        exercise = form.save(commit=False)
        exercise.teacher = request.user
        exercise.save()
        messages.success(request, "Exercise created.")
        return redirect("exercises")
    return render(request, "form_page.html", {"form": form, "title": "Create an exercise"})


@login_required
def exercise_detail(request, pk):
    exercise = get_object_or_404(
        Exercise.objects.select_related("teacher", "music_class"), pk=pk
    )
    role = _role(request.user)
    if role == Profile.Role.TEACHER and exercise.teacher_id != request.user.id:
        return HttpResponseForbidden("This exercise belongs to another teacher.")
    if role == Profile.Role.STUDENT and not exercise.assignments.filter(
        student=request.user
    ).exists():
        return HttpResponseForbidden("This exercise has not been assigned to you.")
    assignments = exercise.assignments.filter(student=request.user) if role == Profile.Role.STUDENT else None
    return render(
        request,
        "exercises/detail.html",
        {"exercise": exercise, "role": role, "assignments": assignments},
    )


@login_required
def assignment_create(request):
    if _role(request.user) != Profile.Role.TEACHER:
        return HttpResponseForbidden("Only teachers can assign exercises.")
    form = AssignmentForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        assignment = form.save(commit=False)
        assignment.assigned_by = request.user
        try:
            assignment.save()
        except IntegrityError:
            form.add_error(None, "This exercise is already assigned to that student.")
        else:
            messages.success(request, "Exercise assigned to the student.")
            return redirect("dashboard")
    return render(request, "form_page.html", {"form": form, "title": "Assign an exercise"})


@login_required
def assignment_detail(request, pk):
    assignment = get_object_or_404(
        Assignment.objects.select_related("exercise", "student", "assigned_by"), pk=pk
    )
    role = _role(request.user)
    if role == Profile.Role.STUDENT and assignment.student_id != request.user.id:
        return HttpResponseForbidden("This assignment belongs to another student.")
    if role == Profile.Role.TEACHER and assignment.assigned_by_id != request.user.id:
        return HttpResponseForbidden("This assignment belongs to another teacher.")
    submission = assignment.submissions.filter(student=assignment.student).first()
    form = SubmissionForm()
    if request.method == "POST":
        if role != Profile.Role.STUDENT or assignment.student_id != request.user.id:
            return HttpResponseForbidden("Only the assigned student can submit a recording.")
        form = SubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            submission = form.save(commit=False)
            submission.assignment = assignment
            submission.student = request.user
            submission.save()
            try:
                submission.analysis = analyze_audio(
                    submission.audio.path,
                    assignment.exercise.expected_notes,
                    assignment.exercise.expected_rhythm,
                )
            except AudioAnalysisError as error:
                messages.error(
                    request,
                    f"Your recording was saved, but automated analysis could not complete: {error}",
                )
            else:
                submission.save(update_fields=["analysis"])
                messages.success(request, "Recording submitted and pitch analysis is ready.")
            return redirect("assignment-detail", pk=assignment.pk)
    analysis = submission.analysis if submission else {}
    needs_more_practice = (
        analysis.get("pitch_accuracy") is not None
        and analysis["pitch_accuracy"] < 80
    ) or (
        analysis.get("rhythm_accuracy") is not None
        and analysis["rhythm_accuracy"] < 70
    )
    recommendations = (
        Assignment.objects.filter(
            student=request.user,
            exercise__area=assignment.exercise.area,
            submissions__isnull=True,
        )
        .exclude(pk=assignment.pk)
        .select_related("exercise")[:3]
        if role == Profile.Role.STUDENT and submission and needs_more_practice
        else []
    )
    return render(
        request,
        "assignments/detail.html",
        {
            "assignment": assignment,
            "submission": submission,
            "form": form,
            "role": role,
            "recommendations": recommendations,
        },
    )


@login_required
@require_POST
def review_submission(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related("assignment__exercise"),
        pk=pk,
        assignment__assigned_by=request.user,
    )
    if _role(request.user) != Profile.Role.TEACHER:
        return HttpResponseForbidden("Only the assigning teacher can review this recording.")
    form = TeacherFeedbackForm(request.POST)
    if form.is_valid():
        submission.teacher_feedback = form.cleaned_data["teacher_feedback"]
        submission.reviewed_at = timezone.now()
        submission.save(update_fields=["teacher_feedback", "reviewed_at"])
        messages.success(request, "Feedback saved.")
    else:
        messages.error(request, "Feedback cannot be empty.")
    return redirect("assignment-detail", pk=submission.assignment_id)


@login_required
def progress(request):
    role = _role(request.user)
    submissions = Submission.objects.select_related(
        "assignment__exercise", "student", "assignment__assigned_by"
    )
    if role == Profile.Role.STUDENT:
        submissions = submissions.filter(student=request.user)
    elif role == Profile.Role.TEACHER:
        submissions = submissions.filter(assignment__assigned_by=request.user)
    return render(request, "progress.html", {"submissions": submissions, "role": role})


def health(request):
    try:
        connection.ensure_connection()
    except OperationalError:
        logger.exception("Database health check failed")
        return JsonResponse(
            {"status": "error", "database": "unavailable"},
            status=503,
        )
    return JsonResponse({"status": "ok", "service": "harmonyclass"})


@login_required
def material_file(request, pk):
    material = get_object_or_404(LearningMaterial, pk=pk)
    role = _role(request.user)
    if role == Profile.Role.TEACHER and material.teacher_id != request.user.id:
        return HttpResponseForbidden("This material belongs to another teacher.")
    if role == Profile.Role.STUDENT and material.music_class_id and not material.music_class.students.filter(
        pk=request.user.pk
    ).exists():
        return HttpResponseForbidden("This material is not available to you.")
    if not material.file:
        raise Http404("No file is attached to this material.")
    return _serve_audio(material.file)


@login_required
def exercise_file(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    role = _role(request.user)
    if role == Profile.Role.TEACHER and exercise.teacher_id != request.user.id:
        return HttpResponseForbidden("This exercise belongs to another teacher.")
    if role == Profile.Role.STUDENT and not exercise.assignments.filter(
        student=request.user
    ).exists():
        return HttpResponseForbidden("This exercise has not been assigned to you.")
    if not exercise.reference_audio:
        raise Http404("No reference recording is attached to this exercise.")
    return _serve_audio(exercise.reference_audio)


@login_required
def submission_file(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related("assignment"),
        pk=pk,
    )
    role = _role(request.user)
    allowed = (
        role == Profile.Role.ADMINISTRATOR
        or (role == Profile.Role.STUDENT and submission.student_id == request.user.id)
        or (role == Profile.Role.TEACHER and submission.assignment.assigned_by_id == request.user.id)
    )
    if not allowed:
        return HttpResponseForbidden("You cannot access this recording.")
    return _serve_audio(submission.audio)


def _serve_audio(audio_file):
    if not audio_file:
        raise Http404("Audio file is unavailable.")
    content_type = mimetypes.guess_type(audio_file.name)[0] or "application/octet-stream"
    response = FileResponse(audio_file.open("rb"), content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    return response
