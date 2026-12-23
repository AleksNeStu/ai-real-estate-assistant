"""SQLAlchemy models for the platform (split from db/models.py)."""

from db.database import Base as Base

from .agency import (
    Agency,
    AgencyInvitation,
    AgencyMember,
)
from .agents import (
    AgentGoal,
    AgentInquiry,
    AgentListing,
    AgentProfile,
    Commission,
    Deal,
    ViewingAppointment,
)
from .auth import (
    EmailVerificationToken,
    MagicLinkToken,
    OAuthAccount,
    PasswordResetToken,
    RefreshToken,
    User,
)
from .auth import _is_expired as _is_expired
from .clients import (
    Client,
    ClientNote,
)
from .collections import (
    CollectionDB,
    FavoriteDB,
    FilterPresetDB,
    SavedSearchDB,
)
from .deed_valuations import (
    AgentBrand,
    DeedValuation,
)
from .documents import (
    DocumentDB,
    DocumentTemplateDB,
    KnowledgeChunk,
    SignatureRequestDB,
    SignedDocumentDB,
)
from .insights import (
    TASK_TYPES,
    AuditLogEntry,
    CMAReportDB,
    SearchFeedback,
    TaskModelPreference,
    UserActivityEvent,
)
from .leads import (
    AgentAssignment,
    BuyerMemoryFact,
    Lead,
    LeadInteraction,
    LeadScore,
)
from .market import (
    MarketAnomaly,
    PriceSnapshot,
    PropertyTransaction,
)
from .notifications import (
    NotificationPreferenceDB,
    PushSubscription,
)
from .search import (
    ABExperiment,
    ABExperimentAssignment,
    RankingConfig,
    SearchEvent,
    SearchResultInteraction,
    UserPreferenceProfile,
)
from .sources import (
    BulkJob,
    DataSourceDB,
    DataSourceSyncHistory,
)
from .workspace import (
    AgentProperty,
    AgentPropertyPhoto,
    Shortlist,
    ShortlistItem,
)

__all__ = [
    "ABExperiment",
    "ABExperimentAssignment",
    "Agency",
    "AgencyInvitation",
    "AgencyMember",
    "AgentAssignment",
    "AgentBrand",
    "AgentGoal",
    "AgentInquiry",
    "AgentListing",
    "AgentProfile",
    "AgentProperty",
    "AgentPropertyPhoto",
    "AuditLogEntry",
    "BulkJob",
    "BuyerMemoryFact",
    "CMAReportDB",
    "Client",
    "ClientNote",
    "CollectionDB",
    "Commission",
    "DataSourceDB",
    "DataSourceSyncHistory",
    "Deal",
    "DeedValuation",
    "DocumentDB",
    "DocumentTemplateDB",
    "KnowledgeChunk",
    "EmailVerificationToken",
    "FavoriteDB",
    "FilterPresetDB",
    "Lead",
    "LeadInteraction",
    "LeadScore",
    "MagicLinkToken",
    "MarketAnomaly",
    "NotificationPreferenceDB",
    "OAuthAccount",
    "PasswordResetToken",
    "PriceSnapshot",
    "PropertyTransaction",
    "PushSubscription",
    "RankingConfig",
    "RefreshToken",
    "SavedSearchDB",
    "SearchEvent",
    "SearchFeedback",
    "SearchResultInteraction",
    "Shortlist",
    "ShortlistItem",
    "SignatureRequestDB",
    "SignedDocumentDB",
    "TASK_TYPES",
    "TaskModelPreference",
    "User",
    "UserActivityEvent",
    "UserPreferenceProfile",
    "ViewingAppointment",
]
