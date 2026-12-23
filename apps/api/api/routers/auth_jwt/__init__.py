"""JWT Authentication endpoints.

This package provides JWT-based authentication endpoints including:
- User registration
- Login (email/password)
- Logout
- Token refresh
- Current user info
- Email verification
- Password reset
- OAuth (Google, Apple)
"""

import logging

from api.audit import AuditEvent, AuditEventType, AuditLevel, get_audit_logger
from config.settings import get_settings
from core.email import get_email_service
from core.jwt import (
    create_access_token,
    generate_refresh_token,
    get_access_token_expire_minutes,
    get_refresh_token_expire_days,
)
from core.lockout import AccountLockoutService
from core.password import hash_password, needs_rehash, verify_password
from db.repositories import OAuthAccountRepository, RefreshTokenRepository, UserRepository

from .magic_link import (
    _MAGIC_LINK_SENT,
    MAGIC_LINK_PER_ADDRESS,
    MAGIC_LINK_TTL_SECONDS,
    MAGIC_LINK_WINDOW_SECONDS,
    _magic_link_available,
    _send_magic_link,
)
from .oauth import (
    OAUTH_COOKIE_MAX_AGE,
    _clear_oauth_cookies,
    _find_or_create_oauth_user,
    _frontend_url,
    _oauth_cookie,
    _oauth_failure,
    _OAuthFlowError,
    _start_oauth,
)
from .oauth_routes import (
    apple_oauth_start,
    google_oauth_start,
    oauth_callback,
    oauth_start,
    request_magic_link,
    verify_magic_link,
)
from .routes import (
    admin_unlock_account,
    forgot_password,
    get_current_user_info,
    login,
    logout,
    refresh_token,
    register,
    resend_verification,
    reset_password,
    router,
    verify_email,
)
from .security import (
    _auth_rate_limits,
    _check_auth_rate_limit,
    _clear_auth_cookies,
    _get_client_info,
    _get_client_ip,
    _set_auth_cookies,
    auth_rate_limit,
)
from .sessions import end_other_sessions, end_session, list_sessions

logger = logging.getLogger(__name__)

__all__ = [
    "AccountLockoutService",
    "AuditEvent",
    "AuditEventType",
    "AuditLevel",
    "MAGIC_LINK_PER_ADDRESS",
    "MAGIC_LINK_TTL_SECONDS",
    "MAGIC_LINK_WINDOW_SECONDS",
    "OAUTH_COOKIE_MAX_AGE",
    "OAuthAccountRepository",
    "RefreshTokenRepository",
    "UserRepository",
    "_MAGIC_LINK_SENT",
    "_OAuthFlowError",
    "_auth_rate_limits",
    "_check_auth_rate_limit",
    "_clear_auth_cookies",
    "_clear_oauth_cookies",
    "_find_or_create_oauth_user",
    "_frontend_url",
    "_get_client_info",
    "_get_client_ip",
    "_magic_link_available",
    "_oauth_cookie",
    "_oauth_failure",
    "_send_magic_link",
    "_set_auth_cookies",
    "_start_oauth",
    "admin_unlock_account",
    "apple_oauth_start",
    "auth_rate_limit",
    "create_access_token",
    "end_other_sessions",
    "end_session",
    "forgot_password",
    "generate_refresh_token",
    "get_access_token_expire_minutes",
    "get_audit_logger",
    "get_current_user_info",
    "get_email_service",
    "get_refresh_token_expire_days",
    "get_settings",
    "google_oauth_start",
    "hash_password",
    "list_sessions",
    "logger",
    "login",
    "logout",
    "needs_rehash",
    "oauth_callback",
    "oauth_start",
    "refresh_token",
    "register",
    "request_magic_link",
    "resend_verification",
    "reset_password",
    "router",
    "verify_email",
    "verify_magic_link",
    "verify_password",
]
