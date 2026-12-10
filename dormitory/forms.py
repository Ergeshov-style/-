from django import forms

from core.forms import StyledFormMixin
from students.models import Student

from .models import Block, Dormitory, Room


class DormitoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Dormitory
        fields = ["name", "address", "total_floors", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        error_messages = {"name": {"unique": "Общежитие с таким названием уже существует."}}


class BlockForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Block
        fields = ["dormitory", "name", "floor"]

    def clean(self):
        cleaned = super().clean()
        dormitory, floor = cleaned.get("dormitory"), cleaned.get("floor")
        if dormitory and floor and floor > dormitory.total_floors:
            self.add_error("floor", f"В этом общежитии только {dormitory.total_floors} эт.")
        return cleaned



class BlockChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.dormitory.name} — {obj.name}, {obj.floor} этаж"


class RoomForm(StyledFormMixin, forms.ModelForm):
    block = BlockChoiceField(label="Блок", queryset=Block.objects.select_related("dormitory"))

    class Meta:
        model = Room
        fields = ["block", "room_number", "capacity", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity > 20:
            raise forms.ValidationError("Вместимость комнаты не может быть больше 20 мест.")
        if self.instance.pk and capacity < self.instance.occupied:
            raise forms.ValidationError(
                f"Нельзя уменьшить вместимость: сейчас в комнате проживает {self.instance.occupied} чел."
            )
        return capacity



class RoomChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.label} — свободно {obj.free} из {obj.capacity}"


class PlacementForm(StyledFormMixin, forms.Form):
    student = forms.ModelChoiceField(label="Студент", queryset=Student.objects.none())
    room = RoomChoiceField(
        label="Комната",
        queryset=Room.objects.none(),
        required=False,
        help_text="Для автоматического заселения комнату выбирать не нужно.",
    )
    bed_number = forms.IntegerField(
        label="Место", min_value=1, required=False, help_text="Если не указано — выбирается первое свободное."
    )
    note = forms.CharField(label="Примечание", max_length=255, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.exclude(placements__is_active=True)
        self.fields["room"].queryset = Room.objects.with_free_places().select_related("block__dormitory")


class MoveForm(StyledFormMixin, forms.Form):
    room = RoomChoiceField(label="Новая комната", queryset=Room.objects.none())
    bed_number = forms.IntegerField(label="Место", min_value=1, required=False)
    note = forms.CharField(label="Причина переселения", max_length=255, required=False)

    def __init__(self, *args, current_room=None, **kwargs):
        super().__init__(*args, **kwargs)
        rooms = Room.objects.with_free_places().select_related("block__dormitory")
        if current_room:
            rooms = rooms.exclude(pk=current_room.pk)
        self.fields["room"].queryset = rooms
