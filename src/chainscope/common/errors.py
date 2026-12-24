class ChainScopeError(Exception):
    pass


class ConfigurationError(ChainScopeError):
    pass


class RpcError(ChainScopeError):
    pass


class RpcTimeoutError(RpcError):
    pass


class RpcChainIdMismatchError(RpcError):
    pass


class ChainReorganizationError(ChainScopeError):
    pass


class ReorgTooDeepError(ChainReorganizationError):
    pass


class CanonicalEpochStaleError(ChainScopeError):
    pass


class JobLeaseStaleError(ChainScopeError):
    pass


class NotFoundError(ChainScopeError):
    pass


class ConflictError(ChainScopeError):
    pass


class ValidationFailedError(ChainScopeError):
    pass


class InvalidIdentifierError(ValidationFailedError, ValueError):
    pass


class AuthenticationError(ChainScopeError):
    pass


class AuthorizationError(ChainScopeError):
    pass


class WorkspaceIsolationError(AuthorizationError):
    pass


class RuleConfigurationError(ChainScopeError):
    pass


class GraphLimitExceededError(ChainScopeError):
    pass


class WebhookDestinationError(ChainScopeError):
    pass


class CsvImportError(ChainScopeError):
    pass
