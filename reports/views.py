import csv

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.roles import VIEW_REPORTS, role_required
from core.utils import paginate

from .builders import REPORTS, build_json_payload, dump_json


@role_required(VIEW_REPORTS)
def report_index(request):
    items = [{"slug": slug, "title": title, "description": desc} for slug, (title, desc, _) in REPORTS.items()]
    return render(request, "reports/index.html", {"reports": items})


def _get_report(slug):
    if slug not in REPORTS:
        raise Http404("Отчёт не найден")
    title, description, builder = REPORTS[slug]
    headers, rows = builder()
    return title, description, headers, rows


@role_required(VIEW_REPORTS)
def report_detail(request, slug):
    title, description, headers, rows = _get_report(slug)
    page, query_string = paginate(request, rows, per_page=20)
    return render(
        request, "reports/detail.html",
        {"slug": slug, "title": title, "description": description, "headers": headers,
         "page": page, "query_string": query_string, "total": len(rows)},
    )


@role_required(VIEW_REPORTS)
def report_csv(request, slug):
    title, _, headers, rows = _get_report(slug)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    filename = f"report_{slug}_{timezone.localdate():%Y%m%d}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # BOM: чтобы Excel на Windows корректно открыл кириллицу
    writer = csv.writer(response, delimiter=";")
    writer.writerow(headers)
    writer.writerows(rows)
    return response


@role_required(VIEW_REPORTS)
def report_json(request, slug):
    if slug not in REPORTS:
        raise Http404("Отчёт не найден")
    response = HttpResponse(dump_json(build_json_payload(slug)), content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="report_{slug}_{timezone.localdate():%Y%m%d}.json"'
    return response
