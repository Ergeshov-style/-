from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    """Создаёт группы пользователей для ролей после применения миграций."""
    from django.contrib.auth.models import Group

    from .roles import ROLE_CHOICES

    for name, _ in ROLE_CHOICES:
        Group.objects.get_or_create(name=name)


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Пользователи"

    def ready(self):
        post_migrate.connect(create_role_groups, sender=self)
