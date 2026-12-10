from django.conf import settings
from django.db import models


class Profile(models.Model):
    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Administrator"
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"


class MusicClass(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_classes"
    )
    students = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="enrolled_music_classes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class LearningMaterial(models.Model):
    class Kind(models.TextChoices):
        SHEET_MUSIC = "sheet_music", "Sheet music"
        AUDIO = "audio", "Audio demonstration"
        RESOURCE = "resource", "Learning resource"

    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.RESOURCE)
    file = models.FileField(upload_to="materials/%Y/%m/", blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_materials"
    )
    music_class = models.ForeignKey(
        MusicClass, on_delete=models.SET_NULL, null=True, blank=True, related_name="materials"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Exercise(models.Model):
    class Area(models.TextChoices):
        SOLFEGE = "solfege", "Solfège"
        SINGING = "singing", "Singing"

    title = models.CharField(max_length=160)
    area = models.CharField(max_length=10, choices=Area.choices)
    instructions = models.TextField()
    expected_notes = models.JSONField(default=list, blank=True)
    expected_rhythm = models.JSONField(default=list, blank=True)
    reference_audio = models.FileField(upload_to="exercises/%Y/%m/", blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exercises"
    )
    music_class = models.ForeignKey(
        MusicClass, on_delete=models.SET_NULL, null=True, blank=True, related_name="exercises"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Assignment(models.Model):
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name="assignments")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_assignments"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_assignments"
    )
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["exercise", "student"], name="unique_exercise_assignment_per_student"
            )
        ]

    def __str__(self):
        return f"{self.exercise.title} — {self.student.username}"


class Submission(models.Model):
    assignment = models.ForeignKey(
        Assignment, on_delete=models.CASCADE, related_name="submissions"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_submissions"
    )
    audio = models.FileField(upload_to="submissions/%Y/%m/")
    analysis = models.JSONField(default=dict, blank=True)
    teacher_feedback = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.assignment.exercise.title} — {self.student.username}"
