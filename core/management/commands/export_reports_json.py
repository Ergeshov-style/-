"""Сохраняет все отчёты в JSON-файлы на диск."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from reports.builders import REPORTS, build_json_payload, dump_json


class Command(BaseCommand):
    help = "Сохраняет все отчёты в формате JSON (по умолчанию в папку exports/)."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default="exports", help="Папка для файлов (по умолчанию exports)")

    def handle(self, *args, **options):
        target = Path(options["dir"])
        if not target.is_absolute():
            target = Path(settings.BASE_DIR) / target
        target.mkdir(parents=True, exist_ok=True)
        for slug in REPORTS:
            path = target / f"{slug}.json"
            path.write_text(dump_json(build_json_payload(slug)), encoding="utf-8")
            self.stdout.write(f"Сохранён отчёт: {path}")
        self.stdout.write(self.style.SUCCESS(f"Готово: {len(REPORTS)} отчётов в {target}"))
