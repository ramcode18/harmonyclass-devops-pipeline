from django.apps import AppConfig


class MusicTutorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "music_tutor"

    def ready(self):
        from . import signals

        return signals
