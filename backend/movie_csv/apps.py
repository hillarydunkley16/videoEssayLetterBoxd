from django.apps import AppConfig
from django.db.models.signals import post_migrate


class MovieCsvConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'movie_csv'

    def ready(self):
        from .db_security import enable_rls_on_public_tables

        post_migrate.connect(
            enable_rls_on_public_tables,
            sender=self,
            dispatch_uid="movie_csv.enable_rls_on_public_tables",
        )
