from typing import Annotated, Literal

from pydantic import BaseModel, Field


class LargeNativeTransferConfig(BaseModel):
    category: Literal["large_native_transfer"] = "large_native_transfer"
    min_value_wei: int


class LargeTokenTransferConfig(BaseModel):
    category: Literal["large_token_transfer"] = "large_token_transfer"
    min_amount: int
    token_contract_address: str | None = None


class HighTransactionFrequencyConfig(BaseModel):
    category: Literal["high_transaction_frequency"] = "high_transaction_frequency"
    max_transactions_per_window: int


class RapidFundMovementConfig(BaseModel):
    category: Literal["rapid_fund_movement"] = "rapid_fund_movement"
    max_seconds_between_in_and_out: int
    min_value_wei: int


class RepeatedFailedTransactionsConfig(BaseModel):
    category: Literal["repeated_failed_transactions"] = "repeated_failed_transactions"
    min_failures_in_window: int


class ManyUniqueCounterpartiesConfig(BaseModel):
    category: Literal["many_unique_counterparties"] = "many_unique_counterparties"
    min_unique_counterparties: int


class LabeledAddressInteractionConfig(BaseModel):
    category: Literal["labeled_address_interaction"] = "labeled_address_interaction"
    labels: list[str] = Field(default_factory=list)


class WatchlistFundsReceivedConfig(BaseModel):
    category: Literal["watchlist_funds_received"] = "watchlist_funds_received"
    watchlist_id: str | None = None


class WatchlistFundsSentConfig(BaseModel):
    category: Literal["watchlist_funds_sent"] = "watchlist_funds_sent"
    watchlist_id: str | None = None


class CircularTransferPatternConfig(BaseModel):
    category: Literal["circular_transfer_pattern"] = "circular_transfer_pattern"
    max_path_length: int = 5
    min_value_wei: int = 0


class FanInPatternConfig(BaseModel):
    category: Literal["fan_in_pattern"] = "fan_in_pattern"
    min_distinct_senders: int


class FanOutPatternConfig(BaseModel):
    category: Literal["fan_out_pattern"] = "fan_out_pattern"
    min_distinct_recipients: int


class DormantAddressActivationConfig(BaseModel):
    category: Literal["dormant_address_activation"] = "dormant_address_activation"
    dormant_seconds: int


class NewAddressLargeTransferConfig(BaseModel):
    category: Literal["new_address_large_transfer"] = "new_address_large_transfer"
    max_address_age_seconds: int
    min_value_wei: int


class ValueThresholdConfig(BaseModel):
    category: Literal["value_threshold"] = "value_threshold"
    min_value_wei: int


class CountThresholdWindowConfig(BaseModel):
    category: Literal["count_threshold_window"] = "count_threshold_window"
    min_count: int
    window_seconds: int


RuleConditionConfig = Annotated[
    LargeNativeTransferConfig
    | LargeTokenTransferConfig
    | HighTransactionFrequencyConfig
    | RapidFundMovementConfig
    | RepeatedFailedTransactionsConfig
    | ManyUniqueCounterpartiesConfig
    | LabeledAddressInteractionConfig
    | WatchlistFundsReceivedConfig
    | WatchlistFundsSentConfig
    | CircularTransferPatternConfig
    | FanInPatternConfig
    | FanOutPatternConfig
    | DormantAddressActivationConfig
    | NewAddressLargeTransferConfig
    | ValueThresholdConfig
    | CountThresholdWindowConfig,
    Field(discriminator="category"),
]
