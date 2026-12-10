from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group, User

from core.forms import StyledFormMixin

from .roles import ROLE_CHOICES, get_role


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="Логин", widget=forms.TextInput(attrs={"autofocus": True}))
    password = forms.CharField(label="Пароль", strip=False, widget=forms.PasswordInput)

    error_messages = {
        "invalid_login": "Неверный логин или пароль. Проверьте данные и попробуйте снова.",
        "inactive": "Эта учётная запись отключена. Обратитесь к администратору.",
    }


class UserCreateForm(StyledFormMixin, forms.ModelForm):
    role = forms.ChoiceField(label="Роль", choices=ROLE_CHOICES)
    password1 = forms.CharField(label="Пароль", strip=False, widget=forms.PasswordInput)
    password2 = forms.CharField(label="Повторите пароль", strip=False, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["username", "last_name", "first_name", "email"]
        labels = {
            "username": "Логин",
            "last_name": "Фамилия",
            "first_name": "Имя",
            "email": "Электронная почта",
        }
        help_texts = {"username": "Только буквы, цифры и символы @ . + - _"}

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Пароли не совпадают.")
        elif p1:
            temp_user = User(username=cleaned.get("username", ""))
            try:
                password_validation.validate_password(p1, temp_user)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        user.is_staff = self.cleaned_data["role"] == "Администратор"
        user.save()
        user.groups.set(Group.objects.filter(name=self.cleaned_data["role"]))
        return user


class UserUpdateForm(StyledFormMixin, forms.ModelForm):
    role = forms.ChoiceField(label="Роль", choices=ROLE_CHOICES)
    new_password = forms.CharField(
        label="Новый пароль",
        required=False,
        strip=False,
        widget=forms.PasswordInput,
        help_text="Оставьте пустым, если менять пароль не нужно.",
    )

    class Meta:
        model = User
        fields = ["last_name", "first_name", "email", "is_active"]
        labels = {
            "last_name": "Фамилия",
            "first_name": "Имя",
            "email": "Электронная почта",
            "is_active": "Учётная запись активна",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].initial = get_role(self.instance)

    def clean_new_password(self):
        password = self.cleaned_data.get("new_password")
        if password:
            password_validation.validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("new_password"):
            user.set_password(self.cleaned_data["new_password"])
        user.is_staff = self.cleaned_data["role"] == "Администратор"
        user.save()
        user.groups.set(Group.objects.filter(name=self.cleaned_data["role"]))
        return user
