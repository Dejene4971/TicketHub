"""Idempotent management command to populate realistic TicketHub demo data."""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import (
    approve_organizer,
    register_attendee,
    register_organizer,
)
from apps.bookings.services import (
    create_booking,
    initiate_payment,
    simulate_payment,
)
from apps.events.models import Event
from apps.events.services import (
    cancel_event,
    create_event,
    create_ticket_type,
    publish_event,
)
from apps.finance.models import PayoutAccount
from apps.finance.services import (
    approve_payout_request,
    create_payout_account,
    reject_payout_request,
    submit_payout_request,
)
from apps.staff.models import (
    POSAccount,
    POSAssignment,
    ScannerAccount,
    ScannerAssignment,
)
from apps.staff.services import (
    create_pos_sale,
    create_staff_account,
    set_staff_event_assignments,
)
from apps.tickets.models import Ticket
from apps.tickets.services import validate_and_checkin_ticket

DEMO_PASSWORD = "DemoPass123!"


class Command(BaseCommand):
    help = "Seed idempotent demo users, events, bookings, POS sales, check-ins, and payouts."

    def _get_or_create_admin(self) -> User:
        admin = User.objects.filter(email="admin@tickethub.test").first()
        if admin is not None:
            return admin
        return User.objects.create_superuser(
            email="admin@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="TicketHub Admin",
        )

    @transaction.atomic
    def _seed(self) -> bool:
        if Event.objects.filter(title="Addis Soundwave Concert").exists():
            return False

        admin = self._get_or_create_admin()

        # Organizers: 2 approved, 1 pending
        org1 = register_organizer(
            email="organizer1@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Selamawit Bekele",
            phone="+251911100001",
            organization_name="Addis Live Events",
            description="Concerts, festivals, and major live shows.",
        )
        approve_organizer(profile_id=org1.organizer_profile.id, admin_user=admin)

        org2 = register_organizer(
            email="organizer2@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Dawit Tadesse",
            phone="+251911100002",
            organization_name="Ethio Tech & Culture",
            description="Workshops, tech summits, and community runs.",
        )
        approve_organizer(profile_id=org2.organizer_profile.id, admin_user=admin)

        register_organizer(
            email="organizer.pending@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Meron Alemu",
            phone="+251911100003",
            organization_name="Horizon Festivals",
            description="Pending organizer waiting for admin approval.",
        )

        # Attendees: 3
        att1 = register_attendee(
            email="attendee1@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Abebe Kebede",
            phone="+251911200001",
        )
        att2 = register_attendee(
            email="attendee2@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Sara Tesfaye",
            phone="+251911200002",
        )
        att3 = register_attendee(
            email="attendee3@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Yonas Girma",
            phone="+251911200003",
        )

        # Events across categories and statuses
        now = timezone.now()
        sale_start = now - timedelta(days=2)
        sale_end = now + timedelta(days=20)

        ev1 = create_event(
            organizer=org1.organizer_profile,
            title="Addis Soundwave Concert",
            description="An unforgettable evening of contemporary Ethiopian music and live bands.",
            category=Event.Category.CONCERT,
            venue="Millennium Hall, Addis Ababa",
            starts_at=now + timedelta(days=14),
            ends_at=now + timedelta(days=14, hours=5),
        )
        ev1_early = create_ticket_type(
            event_id=ev1.id,
            organizer=org1.organizer_profile,
            name="Early Bird",
            price=Decimal("300.00"),
            total_quantity=50,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=4,
        )
        ev1_reg = create_ticket_type(
            event_id=ev1.id,
            organizer=org1.organizer_profile,
            name="Regular",
            price=Decimal("500.00"),
            total_quantity=100,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=6,
        )
        ev1_vip = create_ticket_type(
            event_id=ev1.id,
            organizer=org1.organizer_profile,
            name="VIP Lounge",
            price=Decimal("1200.00"),
            total_quantity=25,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=4,
        )
        publish_event(event_id=ev1.id, organizer=org1.organizer_profile)

        ev2 = create_event(
            organizer=org1.organizer_profile,
            title="East Africa Dev Summit",
            description="Two-track engineering conference covering cloud, AI, and distributed systems.",
            category=Event.Category.CONFERENCE,
            venue="Skylight Convention Center",
            starts_at=now + timedelta(days=21),
            ends_at=now + timedelta(days=21, hours=8),
        )
        ev2_std = create_ticket_type(
            event_id=ev2.id,
            organizer=org1.organizer_profile,
            name="Standard Pass",
            price=Decimal("800.00"),
            total_quantity=80,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=5,
        )
        create_ticket_type(
            event_id=ev2.id,
            organizer=org1.organizer_profile,
            name="Executive Pass",
            price=Decimal("1500.00"),
            total_quantity=30,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=3,
        )
        publish_event(event_id=ev2.id, organizer=org1.organizer_profile)

        ev3 = create_event(
            organizer=org2.organizer_profile,
            title="Product Design Workshop",
            description="Hands-on UI/UX and design systems bootcamp.",
            category=Event.Category.WORKSHOP,
            venue="IceAddis Innovation Hub",
            starts_at=now + timedelta(days=10),
            ends_at=now + timedelta(days=10, hours=6),
        )
        ev3_seat = create_ticket_type(
            event_id=ev3.id,
            organizer=org2.organizer_profile,
            name="Workshop Seat",
            price=Decimal("450.00"),
            total_quantity=40,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=3,
        )
        publish_event(event_id=ev3.id, organizer=org2.organizer_profile)

        ev4_draft = create_event(
            organizer=org2.organizer_profile,
            title="City Half Marathon",
            description="21K and 10K community road race (draft preview).",
            category=Event.Category.SPORTS,
            venue="Meskel Square",
            starts_at=now + timedelta(days=30),
            ends_at=now + timedelta(days=30, hours=5),
        )
        create_ticket_type(
            event_id=ev4_draft.id,
            organizer=org2.organizer_profile,
            name="Runner Entry",
            price=Decimal("250.00"),
            total_quantity=200,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=5,
        )

        ev5_cancelled = create_event(
            organizer=org1.organizer_profile,
            title="Winter Acoustic Night",
            description="Cancelled indoor acoustic showcase.",
            category=Event.Category.CONCERT,
            venue="National Theatre",
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=3),
        )
        ev5_tt = create_ticket_type(
            event_id=ev5_cancelled.id,
            organizer=org1.organizer_profile,
            name="Standard",
            price=Decimal("200.00"),
            total_quantity=60,
            sale_start=sale_start,
            sale_end=sale_end,
            max_per_purchase=4,
        )
        publish_event(event_id=ev5_cancelled.id, organizer=org1.organizer_profile)

        # Staff accounts (2 POS, 2 Scanners) + assignments
        pos1 = create_staff_account(
            organizer=org1.organizer_profile,
            email="pos1@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="POS Booth 1 (Addis Live)",
            role=User.Role.POS,
            account_model=POSAccount,
        )
        set_staff_event_assignments(
            account_id=pos1.id,
            organizer=org1.organizer_profile,
            account_model=POSAccount,
            assignment_model=POSAssignment,
            account_fk_name="pos_account",
            event_ids=[ev1.id, ev2.id],
        )

        pos2 = create_staff_account(
            organizer=org2.organizer_profile,
            email="pos2@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="POS Booth 2 (Ethio Tech)",
            role=User.Role.POS,
            account_model=POSAccount,
        )
        set_staff_event_assignments(
            account_id=pos2.id,
            organizer=org2.organizer_profile,
            account_model=POSAccount,
            assignment_model=POSAssignment,
            account_fk_name="pos_account",
            event_ids=[ev3.id],
        )

        scanner1 = create_staff_account(
            organizer=org1.organizer_profile,
            email="scanner1@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Gate Scanner 1 (Addis Live)",
            role=User.Role.SCANNER,
            account_model=ScannerAccount,
        )
        set_staff_event_assignments(
            account_id=scanner1.id,
            organizer=org1.organizer_profile,
            account_model=ScannerAccount,
            assignment_model=ScannerAssignment,
            account_fk_name="scanner_account",
            event_ids=[ev1.id, ev2.id, ev5_cancelled.id],
        )

        scanner2 = create_staff_account(
            organizer=org2.organizer_profile,
            email="scanner2@tickethub.test",
            password=DEMO_PASSWORD,
            full_name="Gate Scanner 2 (Ethio Tech)",
            role=User.Role.SCANNER,
            account_model=ScannerAccount,
        )
        set_staff_event_assignments(
            account_id=scanner2.id,
            organizer=org2.organizer_profile,
            account_model=ScannerAccount,
            assignment_model=ScannerAssignment,
            account_fk_name="scanner_account",
            event_ids=[ev3.id],
        )

        # Online bookings: confirmed, failed, pending
        b1 = create_booking(
            user=att1,
            event_id=ev1.id,
            items=[
                {"ticket_type_id": ev1_reg.id, "quantity": 2},
                {"ticket_type_id": ev1_vip.id, "quantity": 1},
            ],
        )
        p1, _ = initiate_payment(booking_id=b1.id, user=att1)
        simulate_payment(payment_id=p1.id, user=att1, result="success")

        b2 = create_booking(
            user=att2,
            event_id=ev2.id,
            items=[{"ticket_type_id": ev2_std.id, "quantity": 2}],
        )
        p2, _ = initiate_payment(booking_id=b2.id, user=att2)
        simulate_payment(payment_id=p2.id, user=att2, result="success")

        b3 = create_booking(
            user=att3,
            event_id=ev3.id,
            items=[{"ticket_type_id": ev3_seat.id, "quantity": 2}],
        )
        p3, _ = initiate_payment(booking_id=b3.id, user=att3)
        simulate_payment(payment_id=p3.id, user=att3, result="success")

        # Failed booking
        b_fail = create_booking(
            user=att2,
            event_id=ev1.id,
            items=[{"ticket_type_id": ev1_early.id, "quantity": 1}],
        )
        p_fail, _ = initiate_payment(booking_id=b_fail.id, user=att2)
        simulate_payment(payment_id=p_fail.id, user=att2, result="failure")

        # Pending booking (awaiting payment)
        create_booking(
            user=att3,
            event_id=ev1.id,
            items=[{"ticket_type_id": ev1_early.id, "quantity": 1}],
        )

        # Ticket purchased on ev5 before event cancellation
        b_cancel_ev = create_booking(
            user=att1,
            event_id=ev5_cancelled.id,
            items=[{"ticket_type_id": ev5_tt.id, "quantity": 1}],
        )
        p_cancel_ev, _ = initiate_payment(booking_id=b_cancel_ev.id, user=att1)
        simulate_payment(payment_id=p_cancel_ev.id, user=att1, result="success")
        cancel_event(event_id=ev5_cancelled.id, organizer=org1.organizer_profile)

        # POS sales
        create_pos_sale(
            user=pos1.user,
            event_id=ev1.id,
            items=[{"ticket_type_id": ev1_reg.id, "quantity": 2}],
        )
        create_pos_sale(
            user=pos2.user,
            event_id=ev3.id,
            items=[{"ticket_type_id": ev3_seat.id, "quantity": 1}],
        )

        # Check-ins
        ev1_tickets = list(Ticket.objects.filter(event=ev1).order_by("id")[:2])
        for ticket in ev1_tickets:
            validate_and_checkin_ticket(
                scanner_user=scanner1.user,
                ticket_identifier=ticket.qr_token,
                event_id=ev1.id,
            )

        ev3_ticket = Ticket.objects.filter(event=ev3).order_by("id").first()
        if ev3_ticket is not None:
            validate_and_checkin_ticket(
                scanner_user=scanner2.user,
                ticket_identifier=ev3_ticket.qr_token,
                event_id=ev3.id,
            )

        # Payout accounts and payout requests (APPROVED, REJECTED, PENDING)
        pa1 = create_payout_account(
            organizer=org1.organizer_profile,
            account_type=PayoutAccount.AccountType.BANK,
            bank_name="Commercial Bank of Ethiopia",
            account_name="Addis Live Events PLC",
            account_number="1000234567890",
        )
        pr1_approved = submit_payout_request(
            organizer=org1.organizer_profile,
            payout_account_id=pa1.id,
            amount=Decimal("1000.00"),
        )
        approve_payout_request(
            payout_request_id=pr1_approved.id,
            admin_user=admin,
            admin_notes="Settled via bank transfer.",
        )

        pr1_rejected = submit_payout_request(
            organizer=org1.organizer_profile,
            payout_account_id=pa1.id,
            amount=Decimal("500.00"),
        )
        reject_payout_request(
            payout_request_id=pr1_rejected.id,
            admin_user=admin,
            admin_notes="Please confirm branch details.",
        )

        submit_payout_request(
            organizer=org1.organizer_profile,
            payout_account_id=pa1.id,
            amount=Decimal("800.00"),
        )

        pa2 = create_payout_account(
            organizer=org2.organizer_profile,
            account_type=PayoutAccount.AccountType.MOBILE_MONEY,
            bank_name="Telebirr Business",
            account_name="Ethio Tech & Culture",
            account_number="0911100002",
        )
        submit_payout_request(
            organizer=org2.organizer_profile,
            payout_account_id=pa2.id,
            amount=Decimal("400.00"),
        )
        return True

    def handle(self, *args: object, **options: object) -> None:
        created = self._seed()
        if created:
            self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
        else:
            self.stdout.write(self.style.WARNING("Demo data already exists; skipping creation."))

        self.stdout.write("")
        self.stdout.write("Demo Credentials (password for all accounts: " + DEMO_PASSWORD + "):")
        rows = [
            ("ADMIN", "admin@tickethub.test", "Full platform administration"),
            ("ORGANIZER (Approved)", "organizer1@tickethub.test", "Addis Live Events"),
            ("ORGANIZER (Approved)", "organizer2@tickethub.test", "Ethio Tech & Culture"),
            ("ORGANIZER (Pending)", "organizer.pending@tickethub.test", "Horizon Festivals (awaiting approval)"),
            ("ATTENDEE", "attendee1@tickethub.test", "Has confirmed bookings & tickets"),
            ("ATTENDEE", "attendee2@tickethub.test", "Has confirmed & failed bookings"),
            ("ATTENDEE", "attendee3@tickethub.test", "Has confirmed & pending bookings"),
            ("POS", "pos1@tickethub.test", "Assigned to Addis Soundwave & Dev Summit"),
            ("POS", "pos2@tickethub.test", "Assigned to Product Design Workshop"),
            ("SCANNER", "scanner1@tickethub.test", "Assigned to Addis Live events"),
            ("SCANNER", "scanner2@tickethub.test", "Assigned to Product Design Workshop"),
        ]
        for role, email, note in rows:
            self.stdout.write(f"  - {role:22s} | {email:32s} | {note}")
