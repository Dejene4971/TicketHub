"""Point-of-sale and scanner staff account and event assignment models."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class POSAccount(models.Model):
    """Point-of-sale staff account created and managed by an organizer."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pos_account",
    )
    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.CASCADE,
        related_name="pos_accounts",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "staff_pos_account"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"POS: {self.user.email} ({self.organizer.organization_name})"


class ScannerAccount(models.Model):
    """Entrance scanner staff account created and managed by an organizer."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scanner_account",
    )
    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.CASCADE,
        related_name="scanner_accounts",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "staff_scanner_account"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Scanner: {self.user.email} ({self.organizer.organization_name})"


class POSAssignment(models.Model):
    """Assigns a POS account to an event owned by the same organizer."""

    pos_account = models.ForeignKey(
        POSAccount,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="pos_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "staff_pos_assignment"
        constraints = [
            models.UniqueConstraint(
                fields=["pos_account", "event"],
                name="staff_pos_assignment_unique",
            ),
        ]

    def clean(self) -> None:
        if self.pos_account.organizer_id != self.event.organizer_id:
            raise ValidationError(
                "POS account and assigned event must belong to the same organizer."
            )

    def __str__(self) -> str:
        return f"{self.pos_account.user.email} -> {self.event.title}"


class ScannerAssignment(models.Model):
    """Assigns a scanner account to an event owned by the same organizer."""

    scanner_account = models.ForeignKey(
        ScannerAccount,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="scanner_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "staff_scanner_assignment"
        constraints = [
            models.UniqueConstraint(
                fields=["scanner_account", "event"],
                name="staff_scanner_assignment_unique",
            ),
        ]

    def clean(self) -> None:
        if self.scanner_account.organizer_id != self.event.organizer_id:
            raise ValidationError(
                "Scanner account and assigned event must belong to the same organizer."
            )

    def __str__(self) -> str:
        return f"{self.scanner_account.user.email} -> {self.event.title}"
