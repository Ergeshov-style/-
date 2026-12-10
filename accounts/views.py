from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render

from core.utils import paginate, search_q

from .forms import LoginForm, UserCreateForm, UserUpdateForm
from .roles import MANAGE_USERS, get_role, role_required


class SiteLoginView(LoginView):
    template_name = "login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


@role_required(MANAGE_USERS)
def user_list(request):
    q = request.GET.get("q", "").strip()
    users = User.objects.prefetch_related("groups").order_by("username")
    if q:
        users = users.filter(search_q(q, "username", "first_name", "last_name"))
    page, query_string = paginate(request, users)
    for user in page:
        user.role_name = get_role(user)
    return render(request, "accounts/user_list.html", {"page": page, "q": q, "query_string": query_string})


@role_required(MANAGE_USERS)
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Пользователь «{user.username}» создан.")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "Новый пользователь"})


@role_required(MANAGE_USERS)
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = UserUpdateForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        if user == request.user and not form.cleaned_data["is_active"]:
            form.add_error("is_active", "Нельзя отключить собственную учётную запись.")
        elif user == request.user and form.cleaned_data["role"] != get_role(user):
            form.add_error("role", "Нельзя менять собственную роль.")
        else:
            form.save()
            messages.success(request, f"Данные пользователя «{user.username}» сохранены.")
            return redirect("user_list")
    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "title": f"Пользователь {user.username}", "edit": True},
    )
