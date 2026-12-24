const WEI = 10n ** 18n;

export function shortHex(value: string): string {
  return value.length > 14 ? `${value.slice(0, 6)}…${value.slice(-4)}` : value;
}

/** Wei can be larger than a JavaScript number, so it stays a BigInt until it is rounded. */
export function formatEther(wei: string, symbol = "ETH"): string {
  const value = BigInt(wei);
  const thousandths = (value * 1000n + WEI / 2n) / WEI;
  if (value > 0n && thousandths === 0n) return `<0.001 ${symbol}`;
  const whole = (thousandths / 1000n).toString().replace(/\B(?=(\d{3})+$)/g, ",");
  const rest = (thousandths % 1000n).toString().padStart(3, "0").replace(/0$/, "");
  return `${whole}.${rest} ${symbol}`;
}

export function etherToWei(ether: number): string {
  return (BigInt(ether) * WEI).toString();
}

export function toEther(wei: string): number {
  return Number(BigInt(wei) / 10n ** 9n) / 1e9;
}

export function timeAgo(iso: string, now = Date.now()): string {
  const minutes = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} ${hours === 1 ? "hour" : "hours"} ago`;
  const days = Math.round(hours / 24);
  return `${days} ${days === 1 ? "day" : "days"} ago`;
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function sentence(value: string): string {
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function count(value: unknown): number {
  return Array.isArray(value) ? value.length : Number(value ?? 0);
}

/** Says what a rule saw, from the evidence that it stored. */
export function describeEvidence(category: string, evidence: Record<string, unknown>): string | null {
  switch (category) {
    case "watchlist_funds_received": {
      const n = count(evidence.watchlisted_senders);
      return `Received from ${n} watched ${n === 1 ? "address" : "addresses"}`;
    }
    case "watchlist_funds_sent": {
      const n = count(evidence.watchlisted_recipients);
      return `Sent to ${n} watched ${n === 1 ? "address" : "addresses"}`;
    }
    case "circular_transfer_pattern":
      return `Funds came back through ${count(evidence.path) - 1} other wallets`;
    case "rapid_fund_movement":
      return `Sent on ${Math.max(1, Math.round(Number(evidence.seconds) / 60))} min after arriving`;
    case "fan_in_pattern":
      return `${count(evidence.distinct_senders)} different senders`;
    case "fan_out_pattern":
      return `${count(evidence.distinct_recipients)} different recipients`;
    case "labeled_address_interaction":
      return Array.isArray(evidence.matched_labels) ? `Label: ${evidence.matched_labels.join(", ")}` : null;
    case "repeated_failed_transactions":
      return `${count(evidence.failure_count)} failed transactions`;
    case "large_native_transfer":
    case "large_token_transfer":
    case "value_threshold": {
      const n = count(evidence.matching_transfers);
      return `${n} ${n === 1 ? "transfer" : "transfers"} over the limit`;
    }
    default:
      return null;
  }
}
