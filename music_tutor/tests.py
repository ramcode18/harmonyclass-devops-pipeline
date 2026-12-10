from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
import numpy as np
import soundfile as sf

from .analysis import analyze_audio
from .forms import AssignmentForm
from .models import Assignment, Exercise, MusicClass, Profile, Submission


class HarmonyClassTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=self.media_directory.name))
        self.teacher = User.objects.create_user(
            username="teacher",
            password="HarmonyTeacher123!",
            first_name="Taylor",
            email="teacher@example.com",
        )
        self.teacher.profile.role = Profile.Role.TEACHER
        self.teacher.profile.save()
        self.student = User.objects.create_user(
            username="student",
            password="HarmonyStudent123!",
            first_name="Sam",
            email="student@example.com",
        )
        self.music_class = MusicClass.objects.create(
            name="Beginner voices", teacher=self.teacher
        )
        self.music_class.students.add(self.student)
        self.exercise = Exercise.objects.create(
            title="Do-Re-Mi warm-up",
            area=Exercise.Area.SOLFEGE,
            instructions="Sing each note clearly and steadily.",
            expected_notes=["Do", "Re", "Mi"],
            teacher=self.teacher,
            music_class=self.music_class,
        )
        self.assignment = Assignment.objects.create(
            exercise=self.exercise, student=self.student, assigned_by=self.teacher
        )

    def test_homepage_and_health_endpoint_load(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Find your note")
        health_response = self.client.get(reverse("health"))
        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(health_response.json()["status"], "ok")

    def test_signup_creates_a_student_profile(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "newstudent",
                "first_name": "Ari",
                "last_name": "Lee",
                "email": "ari@example.com",
                "role": Profile.Role.STUDENT,
                "password1": "A-long-safe-password-214",
                "password2": "A-long-safe-password-214",
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        new_student = User.objects.get(username="newstudent")
        self.assertEqual(new_student.profile.role, Profile.Role.STUDENT)
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_teacher_can_create_class_and_enroll_a_student(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("class-create"),
            {"name": "Sight singing", "description": "Weekly practice"},
        )
        music_class = MusicClass.objects.get(name="Sight singing")
        self.assertRedirects(response, reverse("class-detail", args=[music_class.pk]))
        response = self.client.post(
            reverse("class-enroll", args=[music_class.pk]), {"username": "student"}
        )
        self.assertRedirects(response, reverse("class-detail", args=[music_class.pk]))
        self.assertTrue(music_class.students.filter(pk=self.student.pk).exists())

    def test_teacher_can_register_and_enroll_a_new_student(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("student-register", args=[self.music_class.pk]),
            {
                "username": "registered",
                "first_name": "Rae",
                "last_name": "Morgan",
                "email": "rae@example.com",
                "password1": "A-long-safe-password-214",
                "password2": "A-long-safe-password-214",
            },
        )
        self.assertRedirects(response, reverse("class-detail", args=[self.music_class.pk]))
        new_student = User.objects.get(username="registered")
        self.assertEqual(new_student.profile.role, Profile.Role.STUDENT)
        self.assertTrue(self.music_class.students.filter(pk=new_student.pk).exists())

    def test_teacher_can_create_exercise_with_note_and_rhythm_targets(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("exercise-create"),
            {
                "title": "Scale practice",
                "area": Exercise.Area.SOLFEGE,
                "instructions": "Sing each note.",
                "notes_text": "Do, Re, Mi",
                "rhythm_text": "1, 1, 2",
                "music_class": self.music_class.pk,
            },
        )
        self.assertRedirects(response, reverse("exercises"))
        exercise = Exercise.objects.get(title="Scale practice")
        self.assertEqual(exercise.expected_notes, ["Do", "Re", "Mi"])
        self.assertEqual(exercise.expected_rhythm, [1.0, 1.0, 2.0])

    def test_assignment_requires_student_in_exercise_class(self):
        other_class = MusicClass.objects.create(name="Other group", teacher=self.teacher)
        other_student = User.objects.create_user(username="other", password="not-a-real-password")
        other_class.students.add(other_student)
        form = AssignmentForm(
            self.teacher,
            {"exercise": self.exercise.pk, "student": other_student.pk, "due_date": ""},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("student", form.errors)

    def test_student_cannot_view_a_class_they_are_not_enrolled_in(self):
        another_class = MusicClass.objects.create(name="Private class", teacher=self.teacher)
        self.client.force_login(self.student)
        response = self.client.get(reverse("class-detail", args=[another_class.pk]))
        self.assertEqual(response.status_code, 403)

    def test_student_can_submit_recording_and_teacher_can_leave_feedback(self):
        self.client.force_login(self.student)
        upload = SimpleUploadedFile("practice.wav", b"test-audio", content_type="audio/wav")
        analysis = {
            "status": "analysed",
            "feedback": "2 of 3 expected notes matched.",
            "pitch_accuracy": 66.7,
            "pitch_stability_cents": 13.4,
            "detected_notes": ["C4", "D4"],
        }
        with patch("music_tutor.views.analyze_audio", return_value=analysis):
            response = self.client.post(
                reverse("assignment-detail", args=[self.assignment.pk]),
                {"audio": upload},
            )
        self.assertRedirects(response, reverse("assignment-detail", args=[self.assignment.pk]))
        submission = Submission.objects.get(assignment=self.assignment)
        self.assertEqual(submission.analysis["pitch_accuracy"], 66.7)
        self.assertEqual(
            self.client.get(reverse("submission-audio", args=[submission.pk])).status_code,
            200,
        )

        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("submission-feedback", args=[submission.pk]),
            {"teacher_feedback": "Nice steady breath. Practise the final note once more."},
        )
        self.assertRedirects(response, reverse("assignment-detail", args=[self.assignment.pk]))
        submission.refresh_from_db()
        self.assertTrue(submission.reviewed_at)
        self.assertIn("steady breath", submission.teacher_feedback)

    def test_student_cannot_read_another_students_submission(self):
        submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.student,
            audio=SimpleUploadedFile("practice.wav", b"audio", content_type="audio/wav"),
        )
        stranger = User.objects.create_user(username="stranger", password="not-a-real-password")
        self.client.force_login(stranger)
        response = self.client.get(reverse("submission-audio", args=[submission.pk]))
        self.assertEqual(response.status_code, 403)


class AudioAnalysisTests(TestCase):
    def test_pyin_matches_a440_to_expected_a4(self):
        sample_rate = 22050
        samples = np.sin(
            2 * np.pi * 440 * np.arange(sample_rate) / sample_rate
        ).astype("float32")
        with TemporaryDirectory() as directory:
            audio_path = Path(directory) / "reference.wav"
            sf.write(audio_path, samples, sample_rate)
            result = analyze_audio(audio_path, ["A4"])

        self.assertEqual(result["status"], "analysed")
        self.assertEqual(result["pitch_accuracy"], 100.0)
        self.assertIn("A4", result["detected_notes"])

    def test_pyin_reports_wrong_octave_instead_of_a_false_note_match(self):
        sample_rate = 22050
        samples = np.sin(
            2 * np.pi * 880 * np.arange(sample_rate) / sample_rate
        ).astype("float32")
        with TemporaryDirectory() as directory:
            audio_path = Path(directory) / "high-a.wav"
            sf.write(audio_path, samples, sample_rate)
            result = analyze_audio(audio_path, ["A4"])

        self.assertEqual(result["pitch_accuracy"], 0.0)
        self.assertEqual(result["note_results"][0]["detected"], "A5")

    def test_rhythm_pattern_scores_pitch_change_timing(self):
        sample_rate = 22050
        samples = np.zeros(sample_rate * 3, dtype="float32")
        timeline = np.arange(samples.size) / sample_rate
        starts = [0.15, 0.65, 1.65]
        frequencies = [440, 493.88, 523.25]
        for start, frequency in zip(starts, frequencies):
            segment = (timeline >= start) & (timeline < start + 0.32)
            samples[segment] = np.sin(
                2 * np.pi * frequency * timeline[segment]
            ).astype("float32")
        with TemporaryDirectory() as directory:
            audio_path = Path(directory) / "rhythm.wav"
            sf.write(audio_path, samples, sample_rate)
            result = analyze_audio(audio_path, ["A4", "B4", "C5"], [1, 2])

        self.assertEqual(result["rhythm_attacks"], 3)
        self.assertGreaterEqual(result["rhythm_accuracy"], 90)
