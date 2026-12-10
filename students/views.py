from django.contrib import messages
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render

from accounts.roles import EDIT_STUDENTS, VIEW_STUDENTS, role_required
from core.utils import confirm_delete, paginate, search_q
from dormitory.models import StudentPlacement

from .forms import StudentForm
from .models import Student


def _students_with_placement():
    active = StudentPlacement.objects.filter(is_active=True).select_related("room__block__dormitory")
    return Student.objects.prefetch_related(Prefetch("placements", queryset=active, to_attr="active_placements"))


@role_required(VIEW_STUDENTS)
def student_list(request):
    students = _students_with_placement()
    q = request.GET.get("q", "").strip()
    faculty = request.GET.get("faculty", "")
    course = request.GET.get("course", "")
    group = request.GET.get("group", "")
    living = request.GET.get("living", "")

    if q:
        students = students.filter(search_q(q, "first_name", "last_name", "middle_name", "student_id"))
    if faculty:
        students = students.filter(faculty=faculty)
    if course.isdigit():
        students = students.filter(course=int(course))
    if group:
        students = students.filter(group=group)
    if living == "yes":
        students = students.filter(placements__is_active=True)
    elif living == "no":
        students = students.exclude(placements__is_active=True)

    page, query_string = paginate(request, students)
    return render(
        request,
        "students/list.html",
        {
            "page": page,
            "query_string": query_string,
            "q": q,
            "faculty": faculty,
            "course": course,
            "group": group,
            "living": living,
            "faculties": Student.objects.order_by("faculty").values_list("faculty", flat=True).distinct(),
            "groups": Student.objects.order_by("group").values_list("group", flat=True).distinct(),
            "courses": Student.COURSE_CHOICES,
        },
    )


@role_required(VIEW_STUDENTS)
def student_detail(request, pk):
    student = get_object_or_404(_students_with_placement(), pk=pk)
    placements = student.placements.select_related("room__block__dormitory").order_by("-is_active", "-check_in_date", "-id")
    payments = student.payments.order_by("-payment_date", "-id")[:10]
    return render(
        request,
        "students/detail.html",
        {"student": student, "placement": student.current_placement, "placements": placements, "payments": payments},
    )


@role_required(EDIT_STUDENTS)
def student_create(request):
    form = StudentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"Студент «{student.short_name}» добавлен.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "students/create.html", {"form": form})


@role_required(EDIT_STUDENTS)
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentForm(request.POST or None, instance=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные студента сохранены.")
        return redirect("student_detail", pk=student.pk)
    return render(request, "students/edit.html", {"form": form, "student": student})


@role_required(EDIT_STUDENTS)
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    blocked = None
    if student.placements.filter(is_active=True).exists():
        blocked = "Студент сейчас проживает в общежитии. Сначала выселите его."
    return confirm_delete(
        request,
        student,
        title=f"Удалить студента «{student.short_name}»?",
        text="Будут удалены данные студента, история заселений и платежи. Это действие нельзя отменить.",
        back_url=student.get_absolute_url(),
        success_url="student_list",
        success_message="Студент удалён.",
        blocked_reason=blocked,
    )
