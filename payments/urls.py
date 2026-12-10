from django.urls import path

from . import views

urlpatterns = [
    path("", views.payment_list, name="payment_list"),
    path("new/", views.payment_create, name="payment_create"),
    path("debtors/", views.debtor_list, name="debtor_list"),
    path("<int:pk>/edit/", views.payment_edit, name="payment_edit"),
    path("<int:pk>/delete/", views.payment_delete, name="payment_delete"),
    path("<int:pk>/paid/", views.payment_mark_paid, name="payment_mark_paid"),
]
