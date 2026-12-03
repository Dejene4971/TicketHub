"""Finance service stubs/interfaces wired in Phase 3 and completed in Phase 5."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.bookings.models import Booking


def record_sale_for_booking(booking: "Booking") -> None:
    """
    Record SALE and PLATFORM_FEE ledger entries for a confirmed booking.

    Implemented in Phase 5 once PlatformSettings and FinancialTransaction models exist.
    Called inside the payment-confirmation / POS-sale transaction.
    """
    return None
