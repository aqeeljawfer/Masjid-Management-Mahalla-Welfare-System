export type UserRole = "SUPER_ADMIN" | "TREASURER" | "OFFICE_CLERK";

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Household {
  id: number;
  household_id: string;
  head_name: string;
  address: string;
  street_zone: string;
  phone: string;
  whatsapp_phone?: string;
  preferred_language: "EN" | "SI" | "TA";
  zakat_eligible: boolean;
  sandha_status: "STANDARD" | "CUSTOM" | "EXEMPT";
  custom_sandha_fee: string | null;
  effective_monthly_fee: string;
  living_member_count: number;
  total_member_count?: number;
  qr_payload: string;
  notes?: string;
  members?: Member[];
}

export interface Member {
  id: number;
  household: number;
  household_code: string;
  household_head: string;
  full_name: string;
  nic: string | null;
  date_of_birth: string | null;
  gender: "MALE" | "FEMALE";
  relationship: string;
  phone: string;
  blood_group: string;
  occupation: string;
  living_status: "ALIVE" | "DECEASED";
  deceased_date: string | null;
}

export interface Fund {
  id: number;
  code: "SANDHA" | "ZAKAT" | "FITRAH" | "SADAKAH" | "JUMMA_TILL";
  name: string;
  description: string;
  is_active: boolean;
  total_credits: string;
  total_debits: string;
  balance: string;
}

export interface FundTransaction {
  id: number;
  tx_no: string;
  fund: number;
  fund_code: string;
  fund_name: string;
  entry_type: "CREDIT" | "DEBIT";
  amount: string;
  debit_account: string;
  credit_account: string;
  source_module: string;
  reference_no: string;
  category: string;
  description: string;
  transaction_date: string;
  reversal_of: number | null;
  is_reversed: boolean;
  reversal_tx_no: string | null;
  created_by_name: string;
  created_at: string;
}

export interface SandhaPayment {
  id: number;
  receipt_no: string;
  household: number;
  household_code: string;
  head_name: string;
  payment_type: "CURRENT" | "ADVANCE" | "ARREARS";
  payment_method: "CASH" | "BANK" | "CHECK";
  total_amount: string;
  months_covered: Array<{ year: number; month: number; amount: string }>;
  payment_date: string;
  notes: string;
  tx_no: string;
  collected_by_name: string;
}

export interface JanazaRecord {
  id: number;
  case_no: string;
  member: number;
  member_name: string;
  member_nic: string | null;
  household_code: string;
  street_zone: string;
  date_of_death: string;
  janaza_prayer_time: string | null;
  prayer_location: string;
  burial_ground: string;
  burial_plot_no: string;
  cause_of_death: string;
  welfare_payout_amount: string;
  welfare_fund_code: string;
  tx_no: string | null;
  sms_batch_no: string | null;
  sms_total: number | null;
  sms_sent: number | null;
  sms_failed: number | null;
}

export interface QurbaniCampaign {
  id: number;
  name: string;
  year: number;
  total_meat_stock_kg: string;
  status: "DRAFT" | "LOCKED" | "COMPLETED";
  donor_count: number;
  allocation_count: number;
  claimed_count: number;
}

export interface JummaTillCount {
  id: number;
  count_no: string;
  collection_date: string;
  note_counts: Record<string, number>;
  coin_counts: Record<string, number>;
  notes_total: string;
  coins_total: string;
  grand_total: string;
  counter_name: string;
  verifier_name: string;
  notes: string;
  tx_no: string;
  recorded_by_name: string;
}

export interface Certificate {
  id: number;
  certificate_no: string;
  certificate_type: "NIKAH_CLEARANCE" | "NO_OBJECTION" | "RESIDENCE" | "CHARACTER";
  certificate_type_display: string;
  household_code: string;
  member: number;
  member_name: string;
  member_nic: string | null;
  purpose: string;
  remarks: string;
  issued_date: string;
  issued_by_name: string;
  qr_payload: string;
}

export interface AuditLog {
  id: number;
  username_snapshot: string;
  action: string;
  entity_type: string;
  entity_id: string;
  old_value: Record<string, unknown> | null;
  new_value: Record<string, unknown> | null;
  ip_address: string | null;
  timestamp: string;
}
