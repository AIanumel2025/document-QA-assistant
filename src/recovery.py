"""Shared signal for replacement failures that need operator recovery."""


class RecoveryRequiredError(RuntimeError):
    """Rollback could not establish a consistent active state."""
