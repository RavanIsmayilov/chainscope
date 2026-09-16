import enum


class WorkspaceRole(str, enum.Enum):
    OWNER = "owner"
    ANALYST = "analyst"
    INVESTIGATOR = "investigator"
    VIEWER = "viewer"


class Severity(str, enum.Enum):
    INFORMATIONAL = "informational"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RiskLevel(str, enum.Enum):
    MINIMAL = "minimal"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class AlertState(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class AlertType(str, enum.Enum):
    WATCHED_ADDRESS_SENT = "watched_address_sent"
    WATCHED_ADDRESS_RECEIVED = "watched_address_received"
    RISK_RULE_MATCH = "risk_rule_match"
    RISK_LEVEL_INCREASE = "risk_level_increase"
    GRAPH_PATTERN = "graph_pattern"
    INDEXER_UNHEALTHY = "indexer_unhealthy"
    DEEP_REORG = "deep_reorg"


class InvestigationStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_REVIEW = "pending_review"
    CLOSED = "closed"
    ARCHIVED = "archived"


class JobState(str, enum.Enum):
    PENDING = "pending"
    LEASED = "leased"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DEAD_LETTERED = "dead_lettered"


class JobType(str, enum.Enum):
    BLOCK_INGESTION = "block_ingestion"
    RECEIPT_FETCH = "receipt_fetch"
    TOKEN_TRANSFER_EXTRACTION = "token_transfer_extraction"
    ADDRESS_AGGREGATE_UPDATE = "address_aggregate_update"
    RISK_EVALUATION = "risk_evaluation"
    GRAPH_PATTERN_ANALYSIS = "graph_pattern_analysis"
    ALERT_DELIVERY = "alert_delivery"
    HISTORICAL_RECALCULATION = "historical_recalculation"


class TokenStandard(str, enum.Enum):
    ERC20 = "erc20"
    ERC721 = "erc721"
    ERC1155 = "erc1155"


class LabelSource(str, enum.Enum):
    MANUAL = "manual"
    SYSTEM = "system"


class RuleCategory(str, enum.Enum):
    LARGE_NATIVE_TRANSFER = "large_native_transfer"
    LARGE_TOKEN_TRANSFER = "large_token_transfer"
    HIGH_TRANSACTION_FREQUENCY = "high_transaction_frequency"
    RAPID_FUND_MOVEMENT = "rapid_fund_movement"
    REPEATED_FAILED_TRANSACTIONS = "repeated_failed_transactions"
    MANY_UNIQUE_COUNTERPARTIES = "many_unique_counterparties"
    LABELED_ADDRESS_INTERACTION = "labeled_address_interaction"
    WATCHLIST_FUNDS_RECEIVED = "watchlist_funds_received"
    WATCHLIST_FUNDS_SENT = "watchlist_funds_sent"
    CIRCULAR_TRANSFER_PATTERN = "circular_transfer_pattern"
    FAN_IN_PATTERN = "fan_in_pattern"
    FAN_OUT_PATTERN = "fan_out_pattern"
    DORMANT_ADDRESS_ACTIVATION = "dormant_address_activation"
    NEW_ADDRESS_LARGE_TRANSFER = "new_address_large_transfer"
    VALUE_THRESHOLD = "value_threshold"
    COUNT_THRESHOLD_WINDOW = "count_threshold_window"
