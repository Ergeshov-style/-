from django.contrib import messages
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.roles import MANAGE_DORMITORY, role_required
from core.utils import confirm_delete, paginate, search_q

from . import services
from .forms import BlockForm, DormitoryForm, MoveForm, PlacementForm, RoomForm
from .models import Block, Dormitory, Room, StudentPlacement


# ---------- Общежития и блоки ----------

@role_required(MANAGE_DORMITORY)
def dormitory_list(request):
    dormitories = Dormitory.objects.prefetch_related("blocks__rooms").all()
    for dorm in dormitories:
        rooms = [room for block in dorm.blocks.all() for room in block.rooms.all()]
        dorm.rooms_count = len(rooms)
        dorm.places_count = sum(room.capacity for room in rooms)
        dorm.occupied_count = StudentPlacement.objects.filter(room__block__dormitory=dorm, is_active=True).count()
        dorm.free_count = dorm.places_count - dorm.occupied_count
    return render(request, "dormitories/list.html", {"dormitories": dormitories})


@role_required(MANAGE_DORMITORY)
def dormitory_create(request):
    form = DormitoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Общежитие добавлено.")
        return redirect("dormitory_list")
    return render(request, "dormitories/form.html", {"form": form, "title": "Новое общежитие", "back": "dormitory_list"})


@role_required(MANAGE_DORMITORY)
def dormitory_edit(request, pk):
    dormitory = get_object_or_404(Dormitory, pk=pk)
    form = DormitoryForm(request.POST or None, instance=dormitory)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные общежития сохранены.")
        return redirect("dormitory_list")
    return render(request, "dormitories/form.html", {"form": form, "title": f"Изменить: {dormitory.name}", "back": "dormitory_list"})


@role_required(MANAGE_DORMITORY)
def dormitory_delete(request, pk):
    dormitory = get_object_or_404(Dormitory, pk=pk)
    blocked = None
    if StudentPlacement.objects.filter(room__block__dormitory=dormitory, is_active=True).exists():
        blocked = "В общежитии проживают студенты. Сначала выселите их или переселите."
    return confirm_delete(
        request, dormitory,
        title=f"Удалить общежитие «{dormitory.name}»?",
        text="Вместе с общежитием будут удалены его блоки и комнаты.",
        back_url="dormitory_list", success_url="dormitory_list",
        success_message="Общежитие удалено.", blocked_reason=blocked,
    )


@role_required(MANAGE_DORMITORY)
def block_create(request):
    initial = {"dormitory": request.GET.get("dormitory")} if request.GET.get("dormitory") else None
    form = BlockForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Блок добавлен.")
        return redirect("dormitory_list")
    return render(request, "dormitories/form.html", {"form": form, "title": "Новый блок", "back": "dormitory_list"})


@role_required(MANAGE_DORMITORY)
def block_edit(request, pk):
    block = get_object_or_404(Block, pk=pk)
    form = BlockForm(request.POST or None, instance=block)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Блок сохранён.")
        return redirect("dormitory_list")
    return render(request, "dormitories/form.html", {"form": form, "title": f"Изменить блок: {block.name}", "back": "dormitory_list"})


@role_required(MANAGE_DORMITORY)
def block_delete(request, pk):
    block = get_object_or_404(Block, pk=pk)
    blocked = None
    if StudentPlacement.objects.filter(room__block=block, is_active=True).exists():
        blocked = "В комнатах блока проживают студенты. Сначала выселите их или переселите."
    return confirm_delete(
        request, block,
        title=f"Удалить блок «{block.name}, {block.floor} этаж»?",
        text="Вместе с блоком будут удалены его комнаты.",
        back_url="dormitory_list", success_url="dormitory_list",
        success_message="Блок удалён.", blocked_reason=blocked,
    )


# ---------- Комнаты ----------

@role_required(MANAGE_DORMITORY)
def room_list(request):
    rooms = Room.objects.with_occupancy().select_related("block__dormitory").order_by(*Room._meta.ordering)
    q = request.GET.get("q", "").strip()
    dormitory = request.GET.get("dormitory", "")
    floor = request.GET.get("floor", "")
    availability = request.GET.get("availability", "")

    if q:
        rooms = rooms.filter(search_q(q, "room_number"))
    if dormitory.isdigit():
        rooms = rooms.filter(block__dormitory_id=int(dormitory))
    if floor.isdigit():
        rooms = rooms.filter(block__floor=int(floor))
    if availability == "free":
        rooms = rooms.filter(occupied_total__lt=F("capacity"))
    elif availability == "full":
        rooms = rooms.filter(occupied_total__gte=F("capacity"))
    elif availability == "empty":
        rooms = rooms.filter(occupied_total=0)

    totals = rooms.aggregate(places=Sum("capacity"))
    page, query_string = paginate(request, rooms)
    return render(
        request, "rooms/list.html",
        {
            "page": page, "query_string": query_string, "q": q, "dormitory": dormitory,
            "floor": floor, "availability": availability,
            "dormitories": Dormitory.objects.all(),
            "floors": Block.objects.order_by("floor").values_list("floor", flat=True).distinct(),
            "places_total": totals["places"] or 0,
        },
    )


@role_required(MANAGE_DORMITORY)
def room_create(request):
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save()
        messages.success(request, f"Комната {room.room_number} создана.")
        return redirect("room_detail", pk=room.pk)
    return render(request, "rooms/create.html", {"form": form, "title": "Новая комната"})


@role_required(MANAGE_DORMITORY)
def room_edit(request, pk):
    room = get_object_or_404(Room, pk=pk)
    form = RoomForm(request.POST or None, instance=room)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Комната сохранена.")
        return redirect("room_detail", pk=room.pk)
    return render(request, "rooms/create.html", {"form": form, "title": f"Изменить комнату {room.room_number}", "room": room})


@role_required(MANAGE_DORMITORY)
def room_detail(request, pk):
    room = get_object_or_404(Room.objects.with_occupancy().select_related("block__dormitory"), pk=pk)
    residents = room.placements.filter(is_active=True).select_related("student").order_by("bed_number")
    history = room.placements.filter(is_active=False).select_related("student").order_by("-check_out_date", "-id")[:15]
    taken = {p.bed_number: p for p in residents}
    beds = [{"number": n, "placement": taken.get(n)} for n in range(1, room.capacity + 1)]
    return render(request, "rooms/detail.html", {"room": room, "beds": beds, "history": history})


@role_required(MANAGE_DORMITORY)
def room_delete(request, pk):
    room = get_object_or_404(Room.objects.with_occupancy(), pk=pk)
    blocked = None
    if room.occupied:
        blocked = "В комнате проживают студенты, удалять её нельзя. Сначала выселите или переселите жильцов."
    return confirm_delete(
        request, room,
        title=f"Удалить комнату {room.room_number}?",
        text="Комната будет удалена без возможности восстановления.",
        back_url=room.get_absolute_url(), success_url="room_list",
        success_message="Комната удалена.", blocked_reason=blocked,
    )


# ---------- Заселение ----------

@role_required(MANAGE_DORMITORY)
def placement_list(request):
    placements = StudentPlacement.objects.select_related("student", "room__block__dormitory")
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "active")
    dormitory = request.GET.get("dormitory", "")

    if q:
        placements = placements.filter(
            search_q(q, "student__last_name", "student__first_name", "student__student_id", "room__room_number")
        )
    if status == "active":
        placements = placements.filter(is_active=True)
    elif status == "history":
        placements = placements.filter(is_active=False)
    if dormitory.isdigit():
        placements = placements.filter(room__block__dormitory_id=int(dormitory))

    page, query_string = paginate(request, placements)
    return render(
        request, "placements/list.html",
        {"page": page, "query_string": query_string, "q": q, "status": status,
         "dormitory": dormitory, "dormitories": Dormitory.objects.all()},
    )


@role_required(MANAGE_DORMITORY)
def placement_create(request):
    initial = {}
    if request.GET.get("student"):
        initial["student"] = request.GET["student"]
    if request.GET.get("room"):
        initial["room"] = request.GET["room"]
    form = PlacementForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        mode = request.POST.get("action", "manual")
        try:
            if mode == "auto":
                placement = services.auto_check_in(data["student"], note=data["note"])
            else:
                if not data["room"]:
                    form.add_error("room", "Выберите комнату или нажмите «Заселить автоматически».")
                    raise services.PlacementError("")
                placement = services.check_in(data["student"], data["room"], data["bed_number"], data["note"])
        except services.NoFreePlacesError as error:
            messages.error(request, str(error))
        except services.PlacementError as error:
            if str(error):
                form.add_error(None, str(error))
        else:
            messages.success(
                request,
                f"Студент «{placement.student.short_name}» заселён: {placement.room.label}, место {placement.bed_number}.",
            )
            return redirect("placement_list")
    return render(request, "placements/create.html", {"form": form, "free_rooms": Room.objects.with_free_places().count()})


@role_required(MANAGE_DORMITORY)
def placement_move(request, pk):
    placement = get_object_or_404(
        StudentPlacement.objects.select_related("student", "room__block__dormitory"), pk=pk, is_active=True
    )
    form = MoveForm(request.POST or None, current_room=placement.room)
    if request.method == "POST" and form.is_valid():
        try:
            new = services.move(placement, form.cleaned_data["room"], form.cleaned_data["bed_number"], form.cleaned_data["note"])
        except services.PlacementError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, f"Студент переселён: {new.room.label}, место {new.bed_number}.")
            return redirect("student_detail", pk=placement.student_id)
    return render(request, "placements/move.html", {"form": form, "placement": placement})


@role_required(MANAGE_DORMITORY)
def placement_evict(request, pk):
    placement = get_object_or_404(
        StudentPlacement.objects.select_related("student", "room__block__dormitory"), pk=pk, is_active=True
    )
    if request.method == "POST":
        try:
            services.check_out(placement, note=request.POST.get("note", "").strip()[:255])
        except services.PlacementError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"Студент «{placement.student.short_name}» выселен.")
        return redirect("student_detail", pk=placement.student_id)
    return render(request, "placements/evict.html", {"placement": placement})
