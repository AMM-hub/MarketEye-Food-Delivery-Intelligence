"""Canonical domain enumerations enforcing Directive v2 epistemic and governance rules."""

from enum import Enum


class OperatingMode(str, Enum):
    """Supported client operating modes under Multi-Mode Master architecture."""

    MODE_A = "MODE_A"  # Delivery Platform
    MODE_B = "MODE_B"  # Restaurant Operator / Group
    MODE_C = "MODE_C"  # Intelligence Provider (Strictest Baseline)


class InformationClass(str, Enum):
    """Non-mixable epistemic information classes (Directive v2)."""

    VERIFIED = "Verified"
    OBSERVED = "Observed"
    PANEL_REPORTED = "Panel-reported"
    ESTIMATED = "Estimated"
    HYPOTHESIS = "Hypothesis"
    PREDICTION = "Prediction"
    UNAVAILABLE = "Unavailable"


class AdmiraltyReliability(str, Enum):
    """Admiralty source reliability scale A-F."""

    A = "A"  # Authoritative
    B = "B"  # Usually reliable
    C = "C"  # Fairly reliable
    D = "D"  # Not usually reliable
    E = "E"  # Unreliable
    F = "F"  # Cannot be judged


class AdmiraltyCredibility(int, Enum):
    """Admiralty information credibility scale 1-6."""

    ONE = 1    # Confirmed by independent source
    TWO = 2    # Probably true
    THREE = 3  # Possibly true
    FOUR = 4   # Doubtful
    FIVE = 5   # Improbable
    SIX = 6    # Cannot be judged


class ConfidenceLabel(str, Enum):
    """Deterministic confidence labels mapped from Admiralty ratings."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    UNVERIFIED = "Unverified"


class SARStatus(str, Enum):
    """Source Approval Record gate lifecycle."""

    DRAFT = "DRAFT"
    PENDING_LEGAL_COUNSEL = "PENDING_LEGAL_COUNSEL"
    PENDING_VENDOR_CONTRACT = "PENDING_VENDOR_CONTRACT"
    PENDING_CUSTODIAN_SETUP = "PENDING_CUSTODIAN_SETUP"
    PENDING_DPIA_AND_AGENCY = "PENDING_DPIA_AND_AGENCY"
    RESTRICTED_SESSION_ONLY = "RESTRICTED_SESSION_ONLY"
    APPROVED_FOR_PROD = "APPROVED_FOR_PROD"
    SUSPENDED_OR_KILLED = "SUSPENDED_OR_KILLED"


class RunStatus(str, Enum):
    """Explicit collection run states; failures never masquerade as no-change."""

    SUCCEEDED_WITH_CHANGES = "SUCCEEDED_WITH_CHANGES"
    SUCCEEDED_NO_CHANGE = "SUCCEEDED_NO_CHANGE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    COLLECTION_FAILED = "COLLECTION_FAILED"
    ACCESS_DENIED = "ACCESS_DENIED"
    DATA_UNAVAILABLE = "DATA_UNAVAILABLE"
    DATA_INCOMPLETE = "DATA_INCOMPLETE"


class CustomerState(str, Enum):
    """Customer tenure/subscription strata (never pooled across states)."""

    NEW_USER = "new_user"
    EXISTING_NON_SUBSCRIBER = "existing_non_subscriber"
    SUBSCRIBER = "subscriber"


class PlatformStatus(str, Enum):
    """Platform registry lifecycle states (KIQ-09)."""

    LIVE = "LIVE"
    ANNOUNCED = "ANNOUNCED"
    PILOT_PENDING = "PILOT_PENDING"
    EXITING = "EXITING"
    EXITED = "EXITED"
    NOT_LIVE_IN_BAHRAIN = "NOT_LIVE_IN_BAHRAIN"


class OwnershipStatus(str, Enum):
    """Corporate relationship verification status."""

    VERIFIED = "Verified"
    STRONGLY_SUPPORTED = "Strongly Supported"
    PROBABLE = "Probable"
    UNVERIFIED = "Unverified"
    DISPUTED = "Disputed"


class FundingSource(str, Enum):
    """Promotion funding attribution (never inferred without disclosure)."""

    PLATFORM = "PLATFORM"
    MERCHANT = "MERCHANT"
    SHARED = "SHARED"
    UNDISCLOSED = "UNDISCLOSED"


class AlertFeedbackType(str, Enum):
    """Mandatory reader decision actions per alert."""

    ACTED_ON = "Acted on"
    NOTED = "Noted"
    NOT_USEFUL = "Not useful"


class ScopeLevel(str, Enum):
    """Corporate disclosure geographic scope preventing group-as-Bahrain attribution."""

    GROUP = "GROUP"
    GCC_REGION = "GCC_REGION"
    COUNTRY = "COUNTRY"


class UserRole(str, Enum):
    """RBAC roles across platform and custodian boundaries."""

    EXECUTIVE = "Executive"
    ANALYST = "Analyst"
    COMPLIANCE_REVIEWER = "Compliance_Reviewer"
    ADMIN = "Admin"
    CUSTODIAN_OPERATOR = "Custodian_Operator"
