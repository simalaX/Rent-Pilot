export type Priority = "low" | "medium" | "high" | "critical";

export interface Business {
  id: string;
  name: string;
  default_currency: string;
}

export interface Customer {
  id: string;
  name: string;
  email: string | null;
  country: string | null;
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
