"""Management command to release inventory held by stale PENDING bookings."""

from django.core.management.base import BaseCommand, CommandParser

from apps.bookings.services import release_expired_pending_bookings


class Command(BaseCommand):
    help = "Cancel stale PENDING bookings older than --minutes and restore ticket inventory."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--minutes",
            type=int,
            default=30,
            help="Age threshold in minutes for PENDING bookings (default: 30).",
        )

    def handle(self, *args: object, **options: object) -> None:
        minutes = int(options["minutes"])  # type: ignore[arg-type]
        count = release_expired_pending_bookings(older_than_minutes=minutes)
        self.stdout.write(
            self.style.SUCCESS(f"Released {count} expired pending booking(s).")
        )
