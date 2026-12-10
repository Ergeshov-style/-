from django import forms


class StyledFormMixin:
    """Добавляет CSS-классы ко всем виджетам формы (без JavaScript)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css = "checkbox" if isinstance(widget, forms.CheckboxInput) else "input"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class DateInput(forms.DateInput):
    """Нативное поле даты браузера (HTML5), значение в формате ISO."""

    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")
