from collections.abc import Callable
from datetime import timedelta

from chainscope.risk.context import AddressEvaluationContext
from chainscope.risk.rule_configs import (
    CircularTransferPatternConfig,
    CountThresholdWindowConfig,
    DormantAddressActivationConfig,
    FanInPatternConfig,
    FanOutPatternConfig,
    HighTransactionFrequencyConfig,
    LabeledAddressInteractionConfig,
    LargeNativeTransferConfig,
    LargeTokenTransferConfig,
    ManyUniqueCounterpartiesConfig,
    NewAddressLargeTransferConfig,
    RapidFundMovementConfig,
    RepeatedFailedTransactionsConfig,
    ValueThresholdConfig,
    WatchlistFundsReceivedConfig,
    WatchlistFundsSentConfig,
)

EvaluationResult = tuple[bool, dict]


def evaluate_large_native_transfer(
    context: AddressEvaluationContext, config: LargeNativeTransferConfig
) -> EvaluationResult:
    matches = [
        t for t in context.recent_transfers if t.success and t.value_wei >= config.min_value_wei
    ]
    return bool(matches), {"matching_transfers": [t.tx_hash for t in matches]}


def evaluate_large_token_transfer(
    context: AddressEvaluationContext, config: LargeTokenTransferConfig
) -> EvaluationResult:
    matches = [t for t in context.recent_token_transfers if t.value_wei >= config.min_amount]
    return bool(matches), {"matching_transfers": [t.tx_hash for t in matches]}


def evaluate_high_transaction_frequency(
    context: AddressEvaluationContext, config: HighTransactionFrequencyConfig
) -> EvaluationResult:
    count = len(context.recent_transfers)
    return count >= config.max_transactions_per_window, {"transaction_count": count}


def evaluate_rapid_fund_movement(
    context: AddressEvaluationContext, config: RapidFundMovementConfig
) -> EvaluationResult:
    incoming = [t for t in context.recent_transfers if t.success and t.direction == "in" and t.value_wei >= config.min_value_wei]
    outgoing = [t for t in context.recent_transfers if t.success and t.direction == "out" and t.value_wei >= config.min_value_wei]
    for inbound in incoming:
        for outbound in outgoing:
            delta = abs((outbound.occurred_at - inbound.occurred_at).total_seconds())
            if outbound.occurred_at >= inbound.occurred_at and delta <= config.max_seconds_between_in_and_out:
                return True, {"in_tx": inbound.tx_hash, "out_tx": outbound.tx_hash, "seconds": delta}
    return False, {}


def evaluate_repeated_failed_transactions(
    context: AddressEvaluationContext, config: RepeatedFailedTransactionsConfig
) -> EvaluationResult:
    failures = [t for t in context.recent_transfers if not t.success and t.direction == "out"]
    return len(failures) >= config.min_failures_in_window, {"failure_count": len(failures)}


def evaluate_many_unique_counterparties(
    context: AddressEvaluationContext, config: ManyUniqueCounterpartiesConfig
) -> EvaluationResult:
    unique = {t.counterparty for t in context.recent_transfers}
    return len(unique) >= config.min_unique_counterparties, {"unique_counterparties": len(unique)}


def evaluate_labeled_address_interaction(
    context: AddressEvaluationContext, config: LabeledAddressInteractionConfig
) -> EvaluationResult:
    matched = set(context.matched_labels) & set(config.labels) if config.labels else set(context.matched_labels)
    return bool(matched), {"matched_labels": sorted(matched)}


def evaluate_watchlist_funds_received(
    context: AddressEvaluationContext, config: WatchlistFundsReceivedConfig
) -> EvaluationResult:
    return bool(context.watchlist_senders), {"watchlisted_senders": sorted(context.watchlist_senders)}


def evaluate_watchlist_funds_sent(
    context: AddressEvaluationContext, config: WatchlistFundsSentConfig
) -> EvaluationResult:
    return bool(context.watchlist_recipients), {
        "watchlisted_recipients": sorted(context.watchlist_recipients)
    }


def evaluate_circular_transfer_pattern(
    context: AddressEvaluationContext, config: CircularTransferPatternConfig
) -> EvaluationResult:
    if context.circular_path is None:
        return False, {}
    return True, {"path": context.circular_path}


def evaluate_fan_in_pattern(
    context: AddressEvaluationContext, config: FanInPatternConfig
) -> EvaluationResult:
    return len(context.fan_in_senders) >= config.min_distinct_senders, {
        "distinct_senders": len(context.fan_in_senders)
    }


def evaluate_fan_out_pattern(
    context: AddressEvaluationContext, config: FanOutPatternConfig
) -> EvaluationResult:
    return len(context.fan_out_recipients) >= config.min_distinct_recipients, {
        "distinct_recipients": len(context.fan_out_recipients)
    }


def evaluate_dormant_address_activation(
    context: AddressEvaluationContext, config: DormantAddressActivationConfig
) -> EvaluationResult:
    if context.address_first_activity_at is None or context.now is None or not context.recent_transfers:
        return False, {}
    last_before_window = context.address_first_activity_at
    dormant_for = (context.now - last_before_window).total_seconds()
    return dormant_for >= config.dormant_seconds, {"dormant_seconds": dormant_for}


def evaluate_new_address_large_transfer(
    context: AddressEvaluationContext, config: NewAddressLargeTransferConfig
) -> EvaluationResult:
    if context.address_first_activity_at is None or context.now is None:
        return False, {}
    age_seconds = (context.now - context.address_first_activity_at).total_seconds()
    if age_seconds > config.max_address_age_seconds:
        return False, {}
    matches = [
        t for t in context.recent_transfers if t.success and t.value_wei >= config.min_value_wei
    ]
    return bool(matches), {"age_seconds": age_seconds, "matching_transfers": [t.tx_hash for t in matches]}


def evaluate_value_threshold(
    context: AddressEvaluationContext, config: ValueThresholdConfig
) -> EvaluationResult:
    matches = [
        t for t in context.recent_transfers if t.success and t.value_wei >= config.min_value_wei
    ]
    return bool(matches), {"matching_transfers": [t.tx_hash for t in matches]}


def evaluate_count_threshold_window(
    context: AddressEvaluationContext, config: CountThresholdWindowConfig
) -> EvaluationResult:
    if context.now is None:
        return False, {}
    window_start = context.now - timedelta(seconds=config.window_seconds)
    count = len([t for t in context.recent_transfers if t.occurred_at >= window_start])
    return count >= config.min_count, {"count": count}


EVALUATORS: dict[str, Callable[[AddressEvaluationContext, object], EvaluationResult]] = {
    "large_native_transfer": evaluate_large_native_transfer,
    "large_token_transfer": evaluate_large_token_transfer,
    "high_transaction_frequency": evaluate_high_transaction_frequency,
    "rapid_fund_movement": evaluate_rapid_fund_movement,
    "repeated_failed_transactions": evaluate_repeated_failed_transactions,
    "many_unique_counterparties": evaluate_many_unique_counterparties,
    "labeled_address_interaction": evaluate_labeled_address_interaction,
    "watchlist_funds_received": evaluate_watchlist_funds_received,
    "watchlist_funds_sent": evaluate_watchlist_funds_sent,
    "circular_transfer_pattern": evaluate_circular_transfer_pattern,
    "fan_in_pattern": evaluate_fan_in_pattern,
    "fan_out_pattern": evaluate_fan_out_pattern,
    "dormant_address_activation": evaluate_dormant_address_activation,
    "new_address_large_transfer": evaluate_new_address_large_transfer,
    "value_threshold": evaluate_value_threshold,
    "count_threshold_window": evaluate_count_threshold_window,
}
