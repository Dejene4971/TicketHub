export type UserRole = "ADMIN" | "ORGANIZER" | "ATTENDEE" | "POS" | "SCANNER";

export type OrganizerStatus = "PENDING" | "APPROVED" | "REJECTED";

export interface OrganizerProfileBrief {
  id: number;
  organization_name: string;
  phone: string;
  description: string;
  status: OrganizerStatus;
  reviewed_at: string | null;
  rejection_note: string;
  created_at: string;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  is_active: boolean;
  date_joined: string;
  organizer_status: OrganizerStatus | null;
  organizer_profile: OrganizerProfileBrief | null;
}

export interface OrganizerProfileDetail {
  id: number;
  user_id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  organization_name: string;
  phone: string;
  description: string;
  status: OrganizerStatus;
  reviewed_by_email: string | null;
  reviewed_at: string | null;
  rejection_note: string;
  created_at: string;
  updated_at: string;
}

export interface AdminUserItem {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: User;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}

export type EventCategory =
  | "CONCERT"
  | "CONFERENCE"
  | "WORKSHOP"
  | "SPORTS"
  | "OTHER";

export type EventStatus = "DRAFT" | "PUBLISHED" | "CANCELLED";

export interface TicketType {
  id: number;
  event: number;
  name: string;
  price: string;
  total_quantity: number;
  sold_quantity: number;
  remaining: number;
  sale_start: string;
  sale_end: string;
  max_per_purchase: number;
  is_on_sale: boolean;
  sale_status: string;
  created_at: string;
  updated_at: string;
}

export interface EventSummary {
  id: number;
  organizer_id: number;
  organizer_name: string;
  title: string;
  description: string;
  category: EventCategory;
  venue: string;
  starts_at: string;
  ends_at: string;
  image: string | null;
  status: EventStatus;
  total_remaining: number;
  min_price: string | null;
  created_at: string;
  updated_at: string;
}

export interface EventDetail extends EventSummary {
  ticket_types: TicketType[];
}

export type BookingChannel = "ONLINE" | "POS";
export type BookingStatus = "PENDING" | "CONFIRMED" | "FAILED" | "CANCELLED";
export type PaymentMethod = "SIMULATED_ONLINE" | "CASH";
export type PaymentStatus = "INITIATED" | "SUCCESS" | "FAILED";
export type TicketStatus = "VALID" | "USED" | "CANCELLED";

export interface BookingItemRead {
  id: number;
  ticket_type: number;
  ticket_type_name: string;
  quantity: number;
  unit_price: string;
  line_total: string;
}

export interface Payment {
  id: number;
  booking: number;
  method: PaymentMethod;
  amount: string;
  status: PaymentStatus;
  created_at: string;
  completed_at: string | null;
}

export interface Ticket {
  id: number;
  ticket_number: string;
  qr_token: string;
  status: TicketStatus;
  issued_at: string;
  event: number;
  event_title: string;
  event_venue: string;
  event_starts_at: string;
  event_ends_at: string;
  ticket_type_name: string;
  booking_reference: string;
}

export interface BookingListItem {
  id: number;
  reference: string;
  event: number;
  event_title: string;
  attendee: number | null;
  pos_user: number | null;
  channel: BookingChannel;
  status: BookingStatus;
  total_amount: string;
  items: BookingItemRead[];
  created_at: string;
  confirmed_at: string | null;
}

export interface BookingDetail extends BookingListItem {
  payments: Payment[];
  tickets: Ticket[];
  pos_user_email?: string;
}

export interface SimulatePaymentResponse {
  code: string;
  already_processed: boolean;
  payment: Payment;
  booking: BookingDetail;
}

export interface AssignedEventBrief {
  id: number;
  title: string;
  venue: string;
  starts_at: string;
  ends_at: string;
  status: EventStatus;
}

export interface StaffAccount {
  id: number;
  user_id: number;
  email: string;
  full_name: string;
  phone: string;
  role: "POS" | "SCANNER";
  is_active: boolean;
  created_at: string;
  assigned_events: AssignedEventBrief[];
}

export interface POSEvent {
  id: number;
  title: string;
  category: EventCategory;
  venue: string;
  starts_at: string;
  ends_at: string;
  status: EventStatus;
  ticket_types: TicketType[];
}

export interface TicketTypeStat {
  ticket_type_id: number;
  name: string;
  total_quantity: number;
  remaining: number;
  online_sold: number;
  pos_sold: number;
  total_sold: number;
  checked_in_count: number;
}

export interface OrganizerEventStats {
  event_id: number;
  event_title: string;
  event_status: EventStatus;
  total_capacity: number;
  total_remaining: number;
  total_sold: number;
  online_sold: number;
  pos_sold: number;
  checked_in_count: number;
  by_ticket_type: TicketTypeStat[];
}

export interface ScannerEvent {
  id: number;
  title: string;
  venue: string;
  starts_at: string;
  ends_at: string;
  status: EventStatus;
  total_tickets_sold: number;
  checked_in_count: number;
}

export interface TicketScanInfo {
  id: number;
  ticket_number: string;
  status: TicketStatus;
  ticket_type: string;
  event_id: number;
  event_name: string;
  event_venue: string;
  event_starts_at: string;
  event_ends_at: string;
}

export interface CheckInBrief {
  id: number;
  checked_in_at: string;
  scanner_email: string;
  scanner_name: string;
}

export interface TicketValidateResponse {
  result: string;
  message: string;
  ticket: TicketScanInfo | null;
  check_in?: CheckInBrief | null;
}

export interface CheckInRecord {
  id: number;
  ticket_number: string;
  ticket_type: string;
  scanner_email: string;
  scanner_name: string;
  checked_in_at: string;
}

export interface EventAttendanceResponse {
  event: AssignedEventBrief;
  summary: {
    total_tickets_sold: number;
    checked_in_count: number;
    remaining_to_check_in: number;
  };
  check_ins: CheckInRecord[];
}

export interface BalanceSummary {
  gross_revenue: string;
  platform_fees: string;
  net_income: string;
  approved_payouts: string;
  pending_payouts: string;
  available_balance: string;
}

export type PayoutAccountType = "BANK" | "MOBILE_MONEY";
export type PayoutStatus = "PENDING" | "APPROVED" | "REJECTED";
export type TransactionType = "SALE" | "PLATFORM_FEE" | "PAYOUT";

export interface PayoutAccount {
  id: number;
  account_type: PayoutAccountType;
  bank_name: string;
  account_name: string;
  masked_account_number: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PayoutRequest {
  id: number;
  organizer: number;
  organizer_name: string;
  payout_account: number;
  payout_account_summary: PayoutAccount;
  amount: string;
  status: PayoutStatus;
  admin_notes: string;
  requested_at: string;
  reviewed_by_email: string | null;
  reviewed_at: string | null;
}

export interface FinancialTransaction {
  id: number;
  organizer: number;
  organizer_name: string;
  type: TransactionType;
  channel: BookingChannel | null;
  amount: string;
  booking: number | null;
  booking_reference: string | null;
  payout_request: number | null;
  event: number | null;
  event_title: string | null;
  created_at: string;
}

export interface PlatformSettings {
  fee_percent: string;
  updated_by_email: string | null;
  updated_at: string;
}

export interface OrganizerDashboardData {
  role: "ORGANIZER";
  total_events: number;
  total_tickets_sold: number;
  online_sales: number;
  pos_sales: number;
  online_tickets_sold: number;
  pos_tickets_sold: number;
  online_revenue: string;
  pos_revenue: string;
  gross_revenue: string;
  platform_fees: string;
  net_payable_income: string;
  pending_payout_requests: number;
  pending_payout_amount: string;
  approved_payouts: string;
  approved_payout_count: number;
  available_balance: string;
}

export interface AdminDashboardData {
  role: "ADMIN";
  total_organizers: number;
  approved_organizers: number;
  pending_organizers: number;
  total_events: number;
  total_tickets_sold: number;
  total_online_sales: number;
  total_pos_sales: number;
  online_revenue: string;
  pos_revenue: string;
  total_ticket_revenue: string;
  total_platform_fees: string;
  pending_payout_requests: number;
  pending_payout_amount: string;
  approved_payouts: number;
  approved_payout_amount: string;
  rejected_payouts: number;
  rejected_payout_amount: string;
}

export interface POSDashboardData {
  role: "POS";
  assigned_events_count: number;
  total_sales_count: number;
  total_tickets_sold: number;
  total_cash_collected: string;
}

export interface ScannerDashboardData {
  role: "SCANNER";
  assigned_events_count: number;
  total_check_ins: number;
  assigned_events_total_check_ins: number;
}

export interface AttendeeDashboardData {
  role: "ATTENDEE";
  total_bookings: number;
  confirmed_bookings: number;
  total_tickets: number;
  upcoming_events_count: number;
}

export type DashboardData =
  | OrganizerDashboardData
  | AdminDashboardData
  | POSDashboardData
  | ScannerDashboardData
  | AttendeeDashboardData;
