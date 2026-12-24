import { expect, it } from "vitest";
import { describeEvidence, etherToWei, formatEther, shortHex, timeAgo } from "./format";

it("formats wei without losing digits", () => {
  expect(formatEther("0")).toBe("0.00 ETH");
  expect(formatEther("1500000000000000000")).toBe("1.50 ETH");
  expect(formatEther("1234567890000000000000")).toBe("1,234.568 ETH");
  expect(formatEther("999999999999999999999999999999")).toBe("1,000,000,000,000.00 ETH");
  expect(formatEther("1")).toBe("<0.001 ETH");
});

it("converts whole ether to wei", () => {
  expect(etherToWei(10)).toBe("10000000000000000000");
});

it("shortens an address", () => {
  expect(shortHex("0xa99e39f791b9e06b223b8f21f9b28f0e595b1bcd")).toBe("0xa99e…1bcd");
});

it("says how long ago something was", () => {
  const now = Date.parse("2026-01-02T00:00:00Z");
  expect(timeAgo("2026-01-01T23:30:00Z", now)).toBe("30 min ago");
  expect(timeAgo("2026-01-01T23:00:00Z", now)).toBe("1 hour ago");
  expect(timeAgo("2025-12-30T00:00:00Z", now)).toBe("3 days ago");
});

it("describes what a rule saw", () => {
  expect(describeEvidence("circular_transfer_pattern", { path: ["a", "b", "c"] })).toBe(
    "Funds came back through 2 other wallets",
  );
  expect(describeEvidence("unknown_rule", {})).toBeNull();
});
