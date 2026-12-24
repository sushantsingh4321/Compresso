"""ORM models. Import every model here so Alembic autogenerate can see it."""

from app.models.api_key import ApiKey, ApiUsage
from app.models.beta import Feedback, Invite, OptimizationEvent
from app.models.credential import ProviderCredential
from app.models.metering import AuditEvent, UsageCounter
from app.models.ops import ErrorEvent
from app.models.optimization_run import OptimizationRun
from app.models.project import Project
from app.models.user import OAuthAccount, User, UserSession, UserStatus
from app.models.workspace import Workspace, WorkspaceType

__all__ = [
    "ApiKey",
    "ApiUsage",
    "AuditEvent",
    "ErrorEvent",
    "Feedback",
    "Invite",
    "OAuthAccount",
    "OptimizationEvent",
    "OptimizationRun",
    "Project",
    "ProviderCredential",
    "UsageCounter",
    "User",
    "UserSession",
    "UserStatus",
    "Workspace",
    "WorkspaceType",
]
