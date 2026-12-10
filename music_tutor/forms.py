from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Assignment, Exercise, LearningMaterial, MusicClass, Profile, Submission


class SignupForm(UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    role = forms.ChoiceField(
        choices=[
            (Profile.Role.TEACHER, "Teacher"),
            (Profile.Role.STUDENT, "Student"),
        ]
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "role")

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            user.profile.role = self.cleaned_data["role"]
            user.profile.save(update_fields=["role"])
        return user


class StudentRegistrationForm(UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            user.profile.role = Profile.Role.STUDENT
            user.profile.save(update_fields=["role"])
        return user


class MusicClassForm(forms.ModelForm):
    class Meta:
        model = MusicClass
        fields = ("name", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class EnrollmentForm(forms.Form):
    username = forms.CharField(max_length=150, label="Student username")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        try:
            student = User.objects.select_related("profile").get(username__iexact=username)
        except User.DoesNotExist as error:
            raise forms.ValidationError("No account has that username.") from error
        if student.profile.role != Profile.Role.STUDENT:
            raise forms.ValidationError("Only student accounts can be enrolled.")
        self.cleaned_data["student"] = student
        return username


class LearningMaterialForm(forms.ModelForm):
    class Meta:
        model = LearningMaterial
        fields = ("title", "description", "kind", "file", "music_class")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, teacher, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["music_class"].queryset = MusicClass.objects.filter(teacher=teacher)
        self.fields["music_class"].required = False


class ExerciseForm(forms.ModelForm):
    notes_text = forms.CharField(
        label="Expected notes / solfège syllables",
        required=False,
        help_text="Optional: enter notes separated by commas, e.g. Do, Re, Mi or C4, D4, E4.",
    )
    rhythm_text = forms.CharField(
        label="Expected rhythm intervals",
        required=False,
        help_text="Optional: enter beat lengths between notes, e.g. 1, 1, 2.",
    )

    class Meta:
        model = Exercise
        fields = ("title", "area", "instructions", "reference_audio", "music_class")
        widgets = {"instructions": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, teacher, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["music_class"].queryset = MusicClass.objects.filter(teacher=teacher)
        self.fields["music_class"].required = False

    def clean_rhythm_text(self):
        raw = self.cleaned_data["rhythm_text"].replace("\n", ",")
        if not raw.strip():
            return []
        try:
            intervals = [float(value.strip()) for value in raw.split(",") if value.strip()]
        except ValueError as error:
            raise forms.ValidationError(
                "Enter rhythm intervals as numbers separated by commas."
            ) from error
        if not intervals or any(interval <= 0 for interval in intervals):
            raise forms.ValidationError("Every rhythm interval must be greater than zero.")
        return intervals

    def save(self, commit=True):
        exercise = super().save(commit=False)
        exercise.expected_notes = [
            note.strip()
            for note in self.cleaned_data["notes_text"].replace("\n", ",").split(",")
            if note.strip()
        ]
        exercise.expected_rhythm = self.cleaned_data["rhythm_text"]
        if commit:
            exercise.save()
            self.save_m2m()
        return exercise


class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ("exercise", "student", "due_date")
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, teacher, *args, **kwargs):
        self.teacher = teacher
        super().__init__(*args, **kwargs)
        self.fields["exercise"].queryset = Exercise.objects.filter(teacher=teacher)
        self.fields["student"].queryset = User.objects.filter(
            profile__role=Profile.Role.STUDENT,
            enrolled_music_classes__teacher=teacher,
        ).distinct()
        self.fields["student"].label_from_instance = lambda user: (
            f"{user.get_full_name() or user.username} (@{user.username})"
        )

    def clean(self):
        cleaned_data = super().clean()
        exercise = cleaned_data.get("exercise")
        student = cleaned_data.get("student")
        if (
            exercise
            and student
            and exercise.music_class_id
            and not exercise.music_class.students.filter(pk=student.pk).exists()
        ):
            self.add_error("student", "Choose a student enrolled in this exercise's class.")
        return cleaned_data


class SubmissionForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ("audio",)
        widgets = {
            "audio": forms.ClearableFileInput(
                attrs={"accept": "audio/*", "class": "visually-hidden", "id": "audio-file"}
            )
        }

    def clean_audio(self):
        audio = self.cleaned_data["audio"]
        allowed_extensions = {".wav", ".mp3", ".ogg", ".oga", ".webm", ".m4a", ".flac"}
        extension = "." + audio.name.rsplit(".", 1)[-1].lower() if "." in audio.name else ""
        if extension not in allowed_extensions:
            raise forms.ValidationError("Upload an audio file (WAV, MP3, OGG, WebM, M4A or FLAC).")
        if audio.size > 20 * 1024 * 1024:
            raise forms.ValidationError("Audio recordings must be 20 MB or smaller.")
        return audio


class TeacherFeedbackForm(forms.Form):
    teacher_feedback = forms.CharField(
        max_length=4000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Share specific, encouraging guidance..."}),
    )
