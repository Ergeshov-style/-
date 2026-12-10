"""Роли системы и проверка прав доступа."""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

ROLE_ADMIN = "Администратор"
ROLE_STAFF = "Сотрудник общежития"
ROLE_ACCOUNTANT = "Бухгалтер"

ROLE_CHOICES = [
    (ROLE_ADMIN, ROLE_ADMIN),
    (ROLE_STAFF, ROLE_STAFF),
    (ROLE_ACCOUNTANT, ROLE_ACCOUNTANT),
]

# Наборы ролей для разных разделов системы
VIEW_STUDENTS = {ROLE_ADMIN, ROLE_STAFF, ROLE_ACCOUNTANT}
EDIT_STUDENTS = {ROLE_ADMIN, ROLE_STAFF}
MANAGE_DORMITORY = {ROLE_ADMIN, ROLE_STAFF}
MANAGE_PAYMENTS = {ROLE_ADMIN, ROLE_ACCOUNTANT}
VIEW_REPORTS = {ROLE_ADMIN, ROLE_ACCOUNTANT}
MANAGE_USERS = {ROLE_ADMIN}


def get_role(user):
    """Возвращает название роли пользователя или None."""
    if not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return ROLE_ADMIN
    names = set(user.groups.values_list("name", flat=True))
    for role, _ in ROLE_CHOICES:
        if role in names:
            return role
    return None


def has_role(user, allowed_roles):
    return get_role(user) in allowed_roles


def role_required(allowed_roles):
    """Декоратор: пускает только авторизованных пользователей с нужной ролью."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not has_role(request.user, allowed_roles):
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def login_with_role_required(view_func):
    """Доступ любому авторизованному пользователю с назначенной ролью."""
    return role_required({ROLE_ADMIN, ROLE_STAFF, ROLE_ACCOUNTANT})(view_func)
