export type RiskLevel = "minimal" | "low" | "moderate" | "high" | "critical";
export type Severity = "informational" | "low" | "medium" | "high" | "critical";
export type AlertState = "open" | "acknowledged" | "investigating" | "resolved" | "dismissed";
export type InvestigationStatus = "open" | "in_progress" | "pending_review" | "closed" | "archived";

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export interface User {
  email: string;
  display_name: string;
}

export interface Workspace {
  id: string;
  name: string;
}

export interface Network {
  network_id: string;
  display_name: string;
  enabled: boolean;
  native_currency_symbol: string;
}

export interface IndexerStatus {
  latest_indexed_block: number;
  indexer_lag: number;
  degraded: boolean;
  degraded_reason: string | null;
}

export interface Summary {
  indexed_transaction_count: number;
  unique_observed_addresses: number;
  token_transfer_count: number;
  failed_transaction_percentage: number;
  riskiest_addresses: { address: string; risk_score: number; risk_level: RiskLevel }[];
  activity: { start: string; transaction_count: number; native_value: string }[];
  alert_counts_by_state: Partial<Record<AlertState, number>>;
}

export interface AddressProfile {
  address: string;
  first_activity_at: string | null;
  last_activity_at: string | null;
  incoming_tx_count: number;
  outgoing_tx_count: number;
  failed_tx_count: number;
  unique_counterparty_count: number;
  native_received: string;
  native_sent: string;
  current_risk_score: number;
  current_risk_level: RiskLevel;
  is_watchlisted: boolean;
  labels: { id: string; label: string }[];
}

export interface GraphNode {
  address: string;
  labels: string[];
  risk_level: RiskLevel | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  asset_key: string;
  total_value: string;
  transaction_count: number;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface Transaction {
  network_id: string;
  tx_hash: string;
  block_number: number;
  from_address: string;
  to_address: string | null;
  value: string;
  nonce: number;
  failed: boolean;
  occurred_at: string;
}

export interface TransactionDetail {
  transaction: Transaction;
  receipt: { status: boolean; gas_used: number; transaction_fee: string } | null;
  confirmations: number;
}

export interface RiskRule {
  id: string;
  name: string;
  description: string | null;
  category: string;
}

export interface Finding {
  id: string;
  rule_id: string;
  severity: Severity;
  evidence: Record<string, unknown>;
  occurred_at: string;
}

export interface Alert {
  id: string;
  severity: Severity;
  related_address: string | null;
  related_tx_hash: string | null;
  explanation: string;
  state: AlertState;
  created_at: string;
}

export interface AlertTransition {
  from_state: AlertState;
  to_state: AlertState;
  note: string | null;
  created_at: string;
}

export interface Watchlist {
  id: string;
  name: string;
  description: string | null;
}

export interface WatchlistEntry {
  id: string;
  network_id: string;
  address: string;
  reason: string | null;
  severity: Severity | null;
}

export interface CsvImport {
  total_rows: number;
  imported_rows: number;
  failed_rows: number;
  row_results: { row_number: number; address: string | null; success: boolean; error: string | null }[];
}

export interface Investigation {
  id: string;
  title: string;
  description: string | null;
  status: InvestigationStatus;
  priority: number;
  related_addresses: string[];
  created_at: string;
}

export interface Note {
  id: string;
  body: string;
  created_at: string;
}

export interface SearchResult {
  transactions: { tx_hash: string; block_number: number }[];
  blocks: { block_number: number; block_hash: string }[];
  addresses: string[];
  labels: { label: string; address: string }[];
  watchlists: { id: string; name: string }[];
  alerts: { id: string; explanation: string }[];
  investigations: { id: string; title: string }[];
}
