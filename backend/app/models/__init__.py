"""Modelos de base de datos. Importarlos aquí registra todas las tablas en Base.metadata."""

from .activity import ActivityLog
from .benchmark import BenchmarkResult, BenchmarkRun
from .alerts import Alert, AlertCheck, AlertRead, AlertSubscription
from .api_keys import ApiKey
from .assistant_keys import AssistantKey
from .base import Base
from .company import (Company, CompanyMembership, Invitation, LoginChallenge, PasswordReset,
                      RecoveryCode, Role, Signup, TwoFactor, User, UserSession)
from .connections import ShopConnection
from .imports import (ACTIVE_BATCH_STATUSES, BatchStatus, ImportBatch, ImportedLine, ImportIssue,
                      ImportProfile, SalesBucket, SalesDocument, SearchEntry)
from .merges import CodeKind, DismissedMatch, MergedCode, SalesLine
from .notes import ChartNote
from .reporting import ReportDownload, ReportFrequency, ReportSubscription, SalesTarget, TargetScope
from .results import AnalysisResult
from .saved_views import SavedView, ViewScreen
from .stock import StockItem, StockSnapshot, SupplierLeadTime

__all__ = [
    "ACTIVE_BATCH_STATUSES",
    "ActivityLog",
    "Alert",
    "AlertCheck",
    "AlertRead",
    "AlertSubscription",
    "AnalysisResult",
    "ApiKey",
    "AssistantKey",
    "Base",
    "BenchmarkResult",
    "BenchmarkRun",
    "BatchStatus",
    "ChartNote",
    "CodeKind",
    "Company",
    "CompanyMembership",
    "DismissedMatch",
    "ImportBatch",
    "ImportedLine",
    "ImportIssue",
    "ImportProfile",
    "Invitation",
    "LoginChallenge",
    "MergedCode",
    "PasswordReset",
    "RecoveryCode",
    "Role",
    "SalesBucket",
    "SalesDocument",
    "SearchEntry",
    "SalesLine",
    "SalesTarget",
    "TargetScope",
    "ReportDownload",
    "ReportFrequency",
    "ReportSubscription",
    "SavedView",
    "StockItem",
    "StockSnapshot",
    "SupplierLeadTime",
    "ShopConnection",
    "Signup",
    "TwoFactor",
    "User",
    "UserSession",
    "ViewScreen",
]
