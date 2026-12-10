from . import roles as r


def roles(request):
    """Добавляет в шаблоны флаги доступа для построения меню."""
    user = request.user
    role = r.get_role(user)
    return {
        "user_role": role,
        "can_view_students": role in r.VIEW_STUDENTS,
        "can_edit_students": role in r.EDIT_STUDENTS,
        "can_manage_dormitory": role in r.MANAGE_DORMITORY,
        "can_manage_payments": role in r.MANAGE_PAYMENTS,
        "can_view_reports": role in r.VIEW_REPORTS,
        "can_manage_users": role in r.MANAGE_USERS,
    }
