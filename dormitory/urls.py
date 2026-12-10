from django.urls import path

from . import views

urlpatterns = [
    path("dormitories/", views.dormitory_list, name="dormitory_list"),
    path("dormitories/new/", views.dormitory_create, name="dormitory_create"),
    path("dormitories/<int:pk>/edit/", views.dormitory_edit, name="dormitory_edit"),
    path("dormitories/<int:pk>/delete/", views.dormitory_delete, name="dormitory_delete"),
    path("blocks/new/", views.block_create, name="block_create"),
    path("blocks/<int:pk>/edit/", views.block_edit, name="block_edit"),
    path("blocks/<int:pk>/delete/", views.block_delete, name="block_delete"),
    path("rooms/", views.room_list, name="room_list"),
    path("rooms/new/", views.room_create, name="room_create"),
    path("rooms/<int:pk>/", views.room_detail, name="room_detail"),
    path("rooms/<int:pk>/edit/", views.room_edit, name="room_edit"),
    path("rooms/<int:pk>/delete/", views.room_delete, name="room_delete"),
    path("placements/", views.placement_list, name="placement_list"),
    path("placements/new/", views.placement_create, name="placement_create"),
    path("placements/<int:pk>/move/", views.placement_move, name="placement_move"),
    path("placements/<int:pk>/evict/", views.placement_evict, name="placement_evict"),
]
