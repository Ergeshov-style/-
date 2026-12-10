from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Dormitory Management System — администрирование"
admin.site.site_title = "Dormitory Management System"
admin.site.index_title = "Управление данными"

handler403 = "core.views.permission_denied"
handler404 = "core.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("", include("accounts.urls")),
    path("students/", include("students.urls")),
    path("", include("dormitory.urls")),
    path("payments/", include("payments.urls")),
    path("reports/", include("reports.urls")),
]
