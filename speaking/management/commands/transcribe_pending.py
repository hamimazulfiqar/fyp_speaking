from django.core.management.base import BaseCommand

from speaking.models import ResponseRecord
from speaking.transcription_jobs import run_job


class Command(BaseCommand):
    help = "Transcribe answers left pending or processing (for example after a restart)."

    def add_arguments(self, parser):
        parser.add_argument("--retry-failed", action="store_true")

    def handle(self, *args, **options):
        statuses = ["pending", "processing"]
        if options["retry_failed"]:
            statuses.append("failed")
        ids = list(
            ResponseRecord.objects.filter(transcription_status__in=statuses)
            .exclude(audio_path="")
            .values_list("id", flat=True)
        )
        for record_id in ids:
            run_job(record_id)
            self.stdout.write(f"Processed answer record {record_id}")
        self.stdout.write(self.style.SUCCESS(f"Done: {len(ids)} record(s)."))
