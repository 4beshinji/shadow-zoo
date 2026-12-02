"""Compatibility import view of the sole feature_contracts metadata implementation."""

from .feature_contracts import (
    ContractMismatch,
    FeatureBatch,
    FeatureContract,
    FeatureDefinition,
    OutputContract,
    ScoreSemantics,
    SourceDefinition,
    parameter_digest,
    validate_head_roster,
)

__all__ = [
    "ContractMismatch", "SourceDefinition", "ScoreSemantics", "FeatureDefinition",
    "FeatureContract", "FeatureBatch", "OutputContract", "validate_head_roster",
    "parameter_digest",
]
