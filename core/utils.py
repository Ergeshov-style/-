import re

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.shortcuts import redirect, render

PER_PAGE = 12


def search_q(term, *fields):
    """Регистронезависимый поиск по нескольким полям.

    В SQLite оператор icontains не различает регистр только для латиницы,
    поэтому для кириллицы используется iregex (сравнение выполняет Python).
    """
    pattern = re.escape(term.strip())
    query = Q()
    for field in fields:
        query |= Q(**{f"{field}__iregex": pattern})
    return query


def paginate(request, items, per_page=PER_PAGE):
    """Возвращает страницу и строку запроса без параметра page (для ссылок)."""
    paginator = Paginator(items, per_page)
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page, params.urlencode()


def confirm_delete(request, obj, *, title, text, back_url, success_url, success_message, blocked_reason=None):
    """Универсальная страница подтверждения удаления.

    Удаление выполняется только POST-запросом. Если удалять нельзя
    (blocked_reason), пользователь видит причину.
    """
    if request.method == "POST":
        if blocked_reason:
            messages.error(request, blocked_reason)
            return redirect(back_url)
        try:
            obj.delete()
        except ProtectedError:
            messages.error(
                request,
                "Удаление невозможно: объект связан с историей проживания или другими записями.",
            )
            return redirect(back_url)
        messages.success(request, success_message)
        return redirect(success_url)
    return render(
        request,
        "partials/confirm_delete.html",
        {"title": title, "text": text, "back_url": back_url, "blocked_reason": blocked_reason},
    )
