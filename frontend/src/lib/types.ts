export type Priority = "low" | "medium" | "high" | "critical";

export type Role = "owner" | "manager";

export type ChargeType = "general" | "deposit" | "rent";

export interface Business {
  id: string;
  name: string;
  default_currency: string;
  role: Role | null;
}

export interface PaymentSettings {
  paybill_number: string | null;
  till_number: string | null;
  payment_account_name: string | null;
}

export interface Customer {
  id: string;
  name: string;
  phone: string | null;
  email: string | null;
  country: string | null;
  unit_label: string | null;
  account_code: string | null;
  deposit_minor: number | null;
  monthly_rent_minor: number | null;
  rent_currency: string | null;
  rent_due_day: number | null;
}

export interface Invoice {
  id: string;
  customer_id: string;
  reference: string;
  currency: string;
  amount_minor: number;
  paid_minor: number;
  balance_minor: number;
  due_date: string;
  status: string;
  charge_type: ChargeType;
  billing_period: string | null;
}

export interface BillingRunResult {
  billing_period: string;
  created: number;
  skipped_existing: number;
  skipped_without_rent_account: number;
}

export interface Member {
  id: string;
  user_id: string;
  email: string;
  name: string | null;
  role: Role;
}

export interface Invite {
  email: string;
  role: Role;
  expires_at: string;
  invite_url: string;
}

export interface ShareLink {
  share_url: string;
  expires_at: string;
  customer_name: string;
  customer_phone: string | null;
  account_code: string | null;
  reference: string;
  balance_minor: number;
  currency: string;
}

export interface PublicInvoice {
  business_name: string;
  payment_account_name: string | null;
  paybill_number: string | null;
  till_number: string | null;
  account_code: string | null;
  reference: string;
  currency: string;
  amount_minor: number;
  paid_minor: number;
  balance_minor: number;
  due_date: string;
  status: string;
}

export interface CurrencySummary {
  currency: string;
  outstanding_minor: number;
  overdue_minor: number;
  open_invoices: number;
}

export interface QueueItem {
  invoice_id: string;
  reference: string;
  customer_name: string;
  currency: string;
  balance_minor: number;
  due_date: string;
  days_overdue: number;
  priority: Priority;
  reasons: string[];
}

export interface PromiseRecord {
  id: string;
  invoice_id: string;
  promised_minor: number;
  promised_date: string;
  status: string;
  notes: string | null;
  currency: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface PromiseAnalytics {
  currency: string;
  promises_made: number;
  pending: number;
  fulfilled: number;
  partially_fulfilled: number;
  missed: number;
  cancelled: number;
  fulfilment_rate: number | null;
  amount_promised_minor: number;
  amount_fulfilled_minor: number;
  amount_collected_minor: number;
}

export const AGING_BUCKETS = ["current", "1-30", "31-60", "61-90", "90+"] as const;
export type AgingBucket = (typeof AGING_BUCKETS)[number];

export const BUCKET_LABELS: Record<AgingBucket, string> = {
  current: "Not yet due",
  "1-30": "1–30 days",
  "31-60": "31–60 days",
  "61-90": "61–90 days",
  "90+": "Over 90 days",
};

export interface AgingRow {
  currency: string;
  buckets: Record<AgingBucket, number>;
}
