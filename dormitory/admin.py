from django.contrib import admin

from .models import Block, Dormitory, Room, StudentPlacement

admin.site.register(Dormitory)
admin.site.register(Block)


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("room_number", "block", "capacity")
    list_filter = ("block__dormitory",)


@admin.register(StudentPlacement)
class StudentPlacementAdmin(admin.ModelAdmin):
    list_display = ("student", "room", "bed_number", "check_in_date", "check_out_date", "is_active")
    list_filter = ("is_active",)
