"""JWT Authentication endpoints.

This module provides JWT-based authentication endpoints including:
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
import time
from datetime import UTC, datetime
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.audit import AuditEvent, AuditEventType, AuditLevel, get_audit_logger
from api.deps.auth import get_current_active_user
from config.settings import get_settings
from core.email import get_email_service
from core.jwt import (
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    get_access_token_expire_minutes,
    get_refresh_token_expire_days,
)
from core.lockout import AccountLockoutService
from core.password import hash_password, needs_rehash, verify_password
from core.security_utils import sanitize_for_log
from db.database import get_db
from db.models import User
from db.repositories import (
    OAuthAccountRepository,
    RefreshTokenRepository,
    UserRepository,
)
from db.schemas import (
    MessageResponse,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["JWT Auth"])


# Auth-specific rate limiting (in-memory, per-instance)
_auth_rate_limits: dict[str, list[float]] = {}


def _check_auth_rate_limit(
    key: str,
    max_requests: int,
    window_seconds: int = 60,
) -> tuple[bool, int]:
    """Check auth-specific rate limit."""
    now = time.time()
    window_start = now - window_seconds

    if key not in _auth_rate_limits:
        _auth_rate_limits[key] = []

    _auth_rate_limits[key] = [ts for ts in _auth_rate_limits[key] if ts > window_start]

    if len(_auth_rate_limits[key]) >= max_requests:
        oldest = min(_auth_rate_limits[key])
        retry_after = int(oldest + window_seconds - now) + 1
        return False, max(1, retry_after)

    _auth_rate_limits[key].append(now)
    return True, 0


def _get_client_ip(request: Request) -> str:
    """Get client IP from request - the same key every limiter uses
    (cf-connecting-ip, then the right-most external X-Forwarded-For hop,
    then the socket; a client-sent x-real-ip is never trusted)."""
    from utils.free_tier import client_ip

    return client_ip(request)


def auth_rate_limit(max_requests: int, window_seconds: int = 60):
    """Dependency-based rate limiter for auth endpoints.

    Returns a FastAPI dependency that checks rate limits before the
    endpoint runs. This preserves the original endpoint signature so
    that FastAPI's dependency injection continues to work correctly.
    """

    async def _check(request: Request) -> None:
        client_ip = _get_client_ip(request)
        key = f"auth:{request.url.path}:{client_ip}"
        allowed, retry_after = _check_auth_rate_limit(key, max_requests, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Try again in {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )

    return Depends(_check)


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: Optional[str] = None,
) -> None:
    """Set authentication cookies on response."""
    settings = get_settings()

    # Access token cookie (short-lived)
    access_max_age = get_access_token_expire_minutes() * 60
    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=access_max_age,
        path="/",
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="strict",
    )

    # Refresh token cookie (long-lived, restricted path)
    refresh_max_age = get_refresh_token_expire_days() * 24 * 60 * 60
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=refresh_max_age,
        path="/api/v1/auth/refresh",
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="strict",
    )

    # CSRF token cookie (for double-submit pattern).
    #
    # The cookie is ALWAYS set, and it is generated here when the caller has
    # none. It used to be set only when a caller passed a token - and no
    # caller did - so the cookie never existed, while the CSRF middleware
    # (which enforces only when ENVIRONMENT=production) rejected every
    # state-changing request with "CSRF token missing". A deployment that
    # set ENVIRONMENT=production was therefore a deployment whose login, its
    # search and its chat all answered 403. The token is readable by
    # JavaScript on purpose: the browser sends it back in the header.
    response.set_cookie(
        key="csrf_token",
        value=csrf_token or generate_csrf_token(),
        max_age=access_max_age,
        path="/",
        httponly=False,  # Must be readable by JavaScript
        secure=settings.environment.lower() == "production",
        samesite="strict",
    )


def _clear_auth_cookies(response: Response) -> None:
    """Clear authentication cookies."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/api/v1/auth/refresh")
    response.delete_cookie(key="csrf_token", path="/")


def _get_client_info(request: Request) -> tuple[Optional[str], Optional[str]]:
    """Extract client info from request."""
    user_agent = request.headers.get("user-agent")
    # Handle proxied requests
    forwarded = request.headers.get("x-forwarded-for")
    client_host = request.client.host if request.client else None
    ip_address = forwarded or client_host
    if ip_address and "," in ip_address:
        ip_address = ip_address.split(",")[0].strip()
    return user_agent, ip_address


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Create a new user account with email and password.",
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60)],
)
async def register(
    body: UserCreate,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Register a new user."""
    settings = get_settings()

    if not settings.auth_registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is disabled",
        )

    user_repo = UserRepository(session)

    # Check if user already exists
    existing_user = await user_repo.get_by_email(body.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # Create user
    hashed_password = hash_password(body.password)
    # Auto-verify if email verification not required
    is_verified = not settings.auth_email_verification_required
    user = await user_repo.create(
        email=body.email,
        hashed_password=hashed_password,
        full_name=body.full_name,
        is_verified=is_verified,
        # The visitor agreed to the processing of their data at sign-up; the
        # moment is recorded, so the register form can prove it later.
        gdpr_consent_at=datetime.now(UTC) if body.consent_given else None,
    )

    # Generate tokens
    access_token = create_access_token(
        subject=user.id,
        roles=[user.role],
    )
    refresh_token = generate_refresh_token()

    # Store refresh token
    user_agent, ip_address = _get_client_info(request)
    refresh_repo = RefreshTokenRepository(session)
    await refresh_repo.create(
        user_id=user.id,
        token=refresh_token,
        expires_days=get_refresh_token_expire_days(),
        user_agent=user_agent,
        ip_address=ip_address,
    )

    # Set cookies
    _set_auth_cookies(response, access_token, refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=get_access_token_expire_minutes() * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login with email and password",
    description="Authenticate user and return tokens.",
    dependencies=[auth_rate_limit(max_requests=5, window_seconds=60)],
)
async def login(
    body: UserLogin,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Login with email and password."""
    user_repo = UserRepository(session)
    lockout_service = AccountLockoutService(session)
    audit_logger = get_audit_logger()
    ip_address = _get_client_ip(request)

    # Find user
    user = await user_repo.get_by_email(body.email)
    if not user:
        # Log failed login attempt (user not found)
        audit_logger.log(
            AuditEvent(
                event_type=AuditEventType.AUTH_LOGIN_FAILURE,
                level=AuditLevel.HIGH,
                resource="/auth/login",
                action="login",
                result="failure",
                ip_address=ip_address,
                metadata={"reason": "user_not_found", "email": body.email[:4] + "***"},
            )
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check if account is locked (Task #47: Account Lockout)
    is_locked, locked_for_seconds = await lockout_service.check_lockout(user)
    if is_locked:
        # Log lockout event
        audit_logger.log(
            AuditEvent(
                event_type=AuditEventType.AUTH_ACCOUNT_LOCKED,
                level=AuditLevel.HIGH,
                user_id=user.id,
                resource="/auth/login",
                action="login",
                result="blocked",
                ip_address=ip_address,
                metadata={"reason": "account_locked", "locked_for_seconds": locked_for_seconds},
            )
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=(
                "Account is temporarily locked. "
                f"Try again in {(locked_for_seconds or 0) // 60} minutes."
            ),
            headers={"Retry-After": str(locked_for_seconds)},
        )

    # Verify password
    password_valid = user.hashed_password and verify_password(body.password, user.hashed_password)
    if not password_valid:
        # Record failed attempt (Task #47: Account Lockout)
        is_now_locked, _ = await lockout_service.record_failed_attempt(user)

        # Log failed login attempt
        audit_logger.log(
            AuditEvent(
                event_type=AuditEventType.AUTH_LOGIN_FAILURE,
                level=AuditLevel.HIGH,
                user_id=user.id,
                resource="/auth/login",
                action="login",
                result="failure",
                ip_address=ip_address,
                metadata={
                    "reason": "invalid_password",
                    "attempts": user.failed_login_attempts + 1,
                    "account_locked": is_now_locked,
                },
            )
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    # Clear failed attempts on successful login (Task #47: Account Lockout)
    await lockout_service.clear_failed_attempts(user)

    # Log successful login
    audit_logger.log(
        AuditEvent(
            event_type=AuditEventType.AUTH_LOGIN_SUCCESS,
            level=AuditLevel.MEDIUM,
            user_id=user.id,
            resource="/auth/login",
            action="login",
            result="success",
            ip_address=ip_address,
            metadata={"method": "password"},
        )
    )

    # Rehash password if needed (algorithm upgrade)
    if user.hashed_password and needs_rehash(user.hashed_password):
        await user_repo.set_password(user, hash_password(body.password))

    # Update last login
    await user_repo.update_last_login(user)

    # Generate tokens
    access_token = create_access_token(
        subject=user.id,
        roles=[user.role],
    )
    refresh_token = generate_refresh_token()

    # Store refresh token
    client_agent, client_ip = _get_client_info(request)
    refresh_repo = RefreshTokenRepository(session)
    await refresh_repo.create(
        user_id=user.id,
        token=refresh_token,
        expires_days=get_refresh_token_expire_days(),
        user_agent=client_agent,
        ip_address=client_ip,
    )

    # Set cookies
    _set_auth_cookies(response, access_token, refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=get_access_token_expire_minutes() * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout user",
    description="Invalidate the current session and clear cookies.",
)
async def logout(
    request: Request,
    response: Response,
    refresh_token: Optional[str] = Cookie(default=None, alias="refresh_token"),
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Logout and invalidate refresh token."""
    if refresh_token:
        refresh_repo = RefreshTokenRepository(session)
        stored_token = await refresh_repo.get_by_token(refresh_token)
        if stored_token:
            await refresh_repo.revoke(stored_token)

    # Clear cookies
    _clear_auth_cookies(response)

    return MessageResponse(message="Successfully logged out")


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchange refresh token for new access token.",
)
async def refresh_token(
    request: Request,
    response: Response,
    refresh_token: Optional[str] = Cookie(default=None, alias="refresh_token"),
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Refresh access token using refresh token."""
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required",
        )

    refresh_repo = RefreshTokenRepository(session)
    user_repo = UserRepository(session)

    # Validate refresh token
    stored_token = await refresh_repo.get_by_token(refresh_token)
    if not stored_token or not stored_token.is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Get user
    user = await user_repo.get_by_id(stored_token.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    # Revoke old token (rotation)
    await refresh_repo.revoke(stored_token)

    # Generate new tokens
    new_access_token = create_access_token(
        subject=user.id,
        roles=[user.role],
    )
    new_refresh_token = generate_refresh_token()

    # Store new refresh token
    user_agent, ip_address = _get_client_info(request)
    await refresh_repo.create(
        user_id=user.id,
        token=new_refresh_token,
        expires_days=get_refresh_token_expire_days(),
        user_agent=user_agent,
        ip_address=ip_address,
    )

    # Set cookies
    _set_auth_cookies(response, new_access_token, new_refresh_token)

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=get_access_token_expire_minutes() * 60,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
    description="Get the currently authenticated user's profile.",
)
async def get_current_user_info(
    user: User = Depends(get_current_active_user),
) -> UserResponse:
    """Get current user info."""
    return UserResponse.model_validate(user)


# Email Verification Endpoints


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    summary="Verify email address",
    description="Verify user email with token sent via email.",
)
async def verify_email(
    body: dict[str, str],
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Verify email address with token."""
    from db.repositories import EmailVerificationTokenRepository

    token = body.get("token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token is required",
        )

    token_repo = EmailVerificationTokenRepository(session)
    user_repo = UserRepository(session)

    stored_token = await token_repo.get_by_token(token)
    if not stored_token or not stored_token.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    # Get user and mark as verified
    user = await user_repo.get_by_id(stored_token.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    await user_repo.set_verified(user)
    await token_repo.mark_used(stored_token)

    return MessageResponse(
        message="Email verified successfully",
        detail="You can now log in to your account.",
    )


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    summary="Resend verification email",
    description="Request a new email verification token.",
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60)],
)
async def resend_verification(
    body: dict[str, str],
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Resend verification email."""
    from db.repositories import EmailVerificationTokenRepository

    email = body.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is required",
        )

    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(email)

    # Don't reveal if user exists or is already verified
    if not user or user.is_verified:
        return MessageResponse(
            message="If the email exists and is not verified, "
            "a new verification email has been sent.",
        )

    # Invalidate existing tokens
    token_repo = EmailVerificationTokenRepository(session)
    await token_repo.invalidate_for_user(user.id)

    # Generate new token
    from core.jwt import generate_verification_token

    verification_token = generate_verification_token()
    await token_repo.create(
        user_id=user.id,
        token=verification_token,
        expires_hours=24,
    )

    # Send verification email
    settings = get_settings()
    if settings.environment.lower() == "development":
        logger.info(
            "Verification token generated for %s (prefix: %s...)",
            sanitize_for_log(email),
            sanitize_for_log(verification_token[:4]),
        )

    # Send email using email service
    email_service = get_email_service()
    verification_url = f"{settings.frontend_url}/auth/verify-email"
    await email_service.send_verification_email(
        to=user.email,
        verification_token=verification_token,
        verification_url=verification_url,
    )

    return MessageResponse(
        message="If the email exists and is not verified, a new verification email has been sent.",
    )


# Password Reset Endpoints


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request password reset",
    description="Request a password reset email.",
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60)],
)
async def forgot_password(
    body: dict[str, str],
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Request password reset email."""
    from db.repositories import PasswordResetTokenRepository

    email = body.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is required",
        )

    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(email)

    # Don't reveal if user exists
    if not user:
        return MessageResponse(
            message="If the email exists, a password reset email has been sent.",
        )

    # Generate reset token
    from core.jwt import generate_password_reset_token

    reset_token = generate_password_reset_token()
    token_repo = PasswordResetTokenRepository(session)
    await token_repo.create(
        user_id=user.id,
        token=reset_token,
        expires_hours=1,  # 1 hour expiry
    )

    # Send reset email
    settings = get_settings()
    if settings.environment.lower() == "development":
        logger.info(
            "Password reset token generated for %s (prefix: %s...)",
            sanitize_for_log(email),
            sanitize_for_log(reset_token[:4]),
        )

    # Send email using email service
    email_service = get_email_service()
    reset_url = f"{settings.frontend_url}/auth/reset-password"
    await email_service.send_password_reset_email(
        to=user.email,
        reset_token=reset_token,
        reset_url=reset_url,
    )

    return MessageResponse(
        message="If the email exists, a password reset email has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password",
    description="Reset password using token from email.",
)
async def reset_password(
    body: dict[str, str],
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Reset password with token."""
    from db.repositories import PasswordResetTokenRepository

    token = body.get("token")
    new_password = body.get("new_password")

    if not token or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token and new_password are required",
        )

    # Validate password strength
    from core.password import validate_password_strength

    is_valid, error_msg = validate_password_strength(new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg,
        )

    token_repo = PasswordResetTokenRepository(session)
    user_repo = UserRepository(session)

    stored_token = await token_repo.get_by_token(token)
    if not stored_token or not stored_token.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    # Get user and update password
    user = await user_repo.get_by_id(stored_token.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    hashed_password = hash_password(new_password)
    await user_repo.set_password(user, hashed_password)
    await token_repo.mark_used(stored_token)

    # Revoke all refresh tokens for security
    refresh_repo = RefreshTokenRepository(session)
    await refresh_repo.revoke_all_for_user(user.id)

    return MessageResponse(
        message="Password reset successfully",
        detail="You can now log in with your new password.",
    )


# Admin Endpoints (Task #47: Auth Security Hardening)


@router.post(
    "/admin/unlock-account",
    response_model=MessageResponse,
    summary="Unlock a locked account",
    description="Admin endpoint to unlock a user account that was locked due to failed login attempts.",
)
async def admin_unlock_account(
    body: dict[str, str],
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> MessageResponse:
    """
    Unlock a locked user account (admin only).

    Requires admin role. Provide user_id in request body.
    """
    from api.rbac import Role

    # Check admin role
    if current_user.role != Role.ADMIN.value and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    user_id = body.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="user_id is required",
        )

    user_repo = UserRepository(session)
    user = await user_repo.get_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    lockout_service = AccountLockoutService(session)
    await lockout_service.unlock_account(user)

    logger.info(
        "admin_account_unlocked",
        extra={
            "event": "admin_account_unlocked",
            "admin_id": current_user.id,
            "unlocked_user_id": user.id,
        },
    )

    return MessageResponse(
        message="Account unlocked successfully",
        detail=f"Account for {user.email} has been unlocked.",
    )


# OAuth Endpoints
#
# ONE START ROUTE, ONE CALLBACK, EVERY PROVIDER
#
# The start route remembers which provider the flow was started with (the
# `oauth_provider` cookie, next to the state and the PKCE verifier), and the
# callback builds that provider - it used to build Google whatever the visitor
# had clicked. The providers themselves live in `core/oauth/registry.py`, which
# the capabilities endpoint reads too, so a button is shown only for a
# provider these routes accept.
#
# A BROWSER FLOW ENDS ON THE INTERFACE
#
# A visitor who started the flow in the browser (the state cookie is there)
# and fails it - a forged state, a refused consent, an address that belongs to
# another account - is sent back to the interface with an error code, not left
# on a JSON body on the API's address. A direct API call keeps the JSON answer.

OAUTH_COOKIE_MAX_AGE = 600  # 10 minutes


def _oauth_cookie(response: Response, key: str, value: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=key,
        value=value,
        max_age=OAUTH_COOKIE_MAX_AGE,
        httponly=True,
        secure=str(getattr(settings, "environment", "")).lower() == "production",
        samesite="lax",
    )


def _frontend_url() -> Optional[str]:
    frontend_url = getattr(get_settings(), "frontend_url", None)
    if isinstance(frontend_url, str) and frontend_url.startswith("http"):
        return frontend_url.rstrip("/")
    return None


def _clear_oauth_cookies(response: Response) -> None:
    for key in ("oauth_state", "oauth_code_verifier", "oauth_provider"):
        response.delete_cookie(key=key)


class _OAuthFlowError(Exception):
    """A callback failure: an interface error code and the API's answer."""

    def __init__(self, code: str, status_code: int, detail: str):
        self.code = code
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _oauth_failure(request: Request, failure: _OAuthFlowError) -> Response:
    frontend_url = _frontend_url()
    if frontend_url and request.cookies.get("oauth_state"):
        redirect = RedirectResponse(
            f"{frontend_url}/auth/oauth/callback?error={failure.code}",
            status_code=status.HTTP_302_FOUND,
        )
        _clear_oauth_cookies(redirect)
        return redirect
    raise HTTPException(status_code=failure.status_code, detail=failure.detail)


def _start_oauth(provider_name: str, response: Response) -> dict:
    """Start the flow for one provider: the state, PKCE, and the URL."""
    import secrets

    from core.oauth import base as oauth_base
    from core.oauth import registry

    settings = get_settings()

    # From here on the name is the registry's own constant, never the string
    # the request carried: it goes into a cookie, and a value from the request
    # must not (CodeQL py/cookie-injection).
    known = next((p for p in registry.SUPPORTED_PROVIDERS if p == provider_name), None)
    if known is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown provider")
    provider_name = known
    label = provider_name.capitalize()
    if not registry.is_enabled(settings, provider_name):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{label} OAuth is not enabled",
        )
    if not registry.is_configured(settings, provider_name):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"{label} OAuth is not configured",
        )

    provider = registry.build(settings, provider_name)

    state = secrets.token_urlsafe(32)
    _oauth_cookie(response, "oauth_state", state)
    _oauth_cookie(response, "oauth_provider", provider_name)

    code_challenge = None
    if provider.supports_pkce is not False:
        code_verifier = oauth_base.generate_pkce_verifier()
        code_challenge = oauth_base.generate_pkce_challenge(code_verifier)
        _oauth_cookie(response, "oauth_code_verifier", code_verifier)
    else:
        response.delete_cookie(key="oauth_code_verifier")

    return {
        "authorization_url": provider.get_authorization_url(
            state=state, code_challenge=code_challenge
        )
    }


@router.get(
    "/oauth/google",
    summary="Start Google OAuth flow",
    description="Redirect to Google for OAuth authentication.",
)
async def google_oauth_start(
    request: Request,
    response: Response,
) -> dict:
    """Start Google OAuth flow (the route the first deployments registered)."""
    return _start_oauth("google", response)


async def _find_or_create_oauth_user(session: AsyncSession, user_info) -> User:
    """The account the provider identity signs into.

    An identity seen before signs into its account. A new identity links to
    an existing account only when the provider vouches for the address
    (``email_verified``) - otherwise anyone who can type an address into an
    identity provider could take over the account that owns it.
    """
    user_repo = UserRepository(session)
    oauth_repo = OAuthAccountRepository(session)

    oauth_account = await oauth_repo.get_by_provider(
        provider=user_info.provider,
        provider_user_id=user_info.provider_user_id,
    )

    if oauth_account:
        user = await user_repo.get_by_id(oauth_account.user_id)
        if not user:
            # The link outlived the user it points at.
            #
            # The demo's re-seed deletes every user on startup, and SQLite did
            # not enforce ON DELETE CASCADE, so the link survived its user. The
            # sign-in then died with a 500 and the account was locked out of
            # its own login - forever, because nothing else ever removed the
            # link. The link is still proof of who the caller is, so the user
            # is provisioned again and the link is repointed at it.
            email = user_info.email or oauth_account.provider_email
            if not email:
                email = f"{user_info.provider}_{user_info.provider_user_id}@oauth.local"
            logger.warning(
                "OAuth account %s pointed at a user that no longer exists - reprovisioning",
                oauth_account.id,
            )
            user = await user_repo.create(
                email=email,
                full_name=user_info.name,
                is_verified=user_info.email_verified,
            )
            oauth_account.user_id = user.id
            await session.flush()
        return user

    if not user_info.email:
        user = await user_repo.create(
            email=f"{user_info.provider}_{user_info.provider_user_id}@oauth.local",
            full_name=user_info.name,
            is_verified=False,
        )
    else:
        existing_user = await user_repo.get_by_email(user_info.email)
        if existing_user:
            if not user_info.email_verified:
                raise _OAuthFlowError(
                    "account_exists",
                    status.HTTP_409_CONFLICT,
                    "An account with this e-mail already exists. Sign in to it "
                    "first; the provider did not verify the address.",
                )
            user = existing_user
        else:
            user = await user_repo.create(
                email=user_info.email,
                full_name=user_info.name,
                is_verified=user_info.email_verified,
            )

    await oauth_repo.create(
        user_id=user.id,
        provider=user_info.provider,
        provider_user_id=user_info.provider_user_id,
        provider_email=user_info.email,
    )
    return user


@router.get(
    "/oauth/callback",
    response_model=TokenResponse,
    summary="OAuth callback",
    description=(
        "Handle the OAuth callback of every provider. Sets the session cookies "
        "and redirects to the frontend's callback page; answers with the "
        "tokens as JSON when no frontend URL is configured."
    ),
    dependencies=[auth_rate_limit(max_requests=10, window_seconds=60)],
)
async def oauth_callback(
    request: Request,
    response: Response,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Handle OAuth callback."""
    from core.oauth import OAuthError, registry

    settings = get_settings()

    if error:
        return _oauth_failure(  # type: ignore[return-value]
            request,
            _OAuthFlowError(
                "access_denied" if error == "access_denied" else "provider_error",
                status.HTTP_400_BAD_REQUEST,
                f"OAuth error: {error}",
            ),
        )

    if not code or not state:
        return _oauth_failure(  # type: ignore[return-value]
            request,
            _OAuthFlowError(
                "missing_code", status.HTTP_400_BAD_REQUEST, "Missing code or state parameter"
            ),
        )

    stored_state = request.cookies.get("oauth_state")
    if not stored_state or stored_state != state:
        return _oauth_failure(  # type: ignore[return-value]
            request,
            _OAuthFlowError("invalid_state", status.HTTP_400_BAD_REQUEST, "Invalid OAuth state"),
        )

    code_verifier = request.cookies.get("oauth_code_verifier")

    # The provider the flow was started with. A flow started before the
    # cookie existed is a Google one - the only provider there was.
    provider_name = request.cookies.get("oauth_provider") or "google"
    if provider_name not in registry.SUPPORTED_PROVIDERS or not registry.is_configured(
        settings, provider_name
    ):
        return _oauth_failure(  # type: ignore[return-value]
            request,
            _OAuthFlowError(
                "provider_unavailable",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"{provider_name.capitalize()} OAuth is not configured",
            ),
        )

    provider = registry.build(settings, provider_name)

    try:
        user_info = await provider.verify_and_get_user(code, code_verifier)
    except OAuthError as e:
        return _oauth_failure(  # type: ignore[return-value]
            request, _OAuthFlowError("provider_error", status.HTTP_400_BAD_REQUEST, str(e))
        )

    try:
        user = await _find_or_create_oauth_user(session, user_info)
    except _OAuthFlowError as failure:
        return _oauth_failure(request, failure)  # type: ignore[return-value]

    if not user.is_active:
        return _oauth_failure(  # type: ignore[return-value]
            request,
            _OAuthFlowError(
                "account_inactive", status.HTTP_403_FORBIDDEN, "Account is deactivated"
            ),
        )

    user_repo = UserRepository(session)
    await user_repo.update_last_login(user)

    access_token = create_access_token(
        subject=user.id,
        roles=[user.role],
    )
    refresh_token_value = generate_refresh_token()

    user_agent, ip_address = _get_client_info(request)
    refresh_repo = RefreshTokenRepository(session)
    await refresh_repo.create(
        user_id=user.id,
        token=refresh_token_value,
        expires_days=get_refresh_token_expire_days(),
        user_agent=user_agent,
        ip_address=ip_address,
    )

    # WHY A REDIRECT AND NOT THE JSON BODY
    #
    # The tokens belong in httpOnly cookies, and that is where they are set.
    # A JSON body would put them into the page the visitor is looking at, and
    # into the browser's history - the flow ends on the interface instead,
    # where the callback page reads the cookies, shows the outcome and sends
    # the visitor on. The JSON body stays for the deployments that have no
    # FRONTEND_URL (a local run, a script) and for the API's own clients.
    frontend_url = _frontend_url()
    if frontend_url:
        redirect = RedirectResponse(
            f"{frontend_url}/auth/oauth/callback",
            status_code=status.HTTP_302_FOUND,
        )
        _clear_oauth_cookies(redirect)
        _set_auth_cookies(redirect, access_token, refresh_token_value)
        return redirect  # type: ignore[return-value]

    _clear_oauth_cookies(response)
    _set_auth_cookies(response, access_token, refresh_token_value)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token_value,
        token_type="bearer",
        expires_in=get_access_token_expire_minutes() * 60,
        user=UserResponse.model_validate(user),
    )


# Apple OAuth Endpoints


@router.get(
    "/oauth/apple",
    summary="Start Apple OAuth flow",
    description="Redirect to Apple for Sign In.",
)
async def apple_oauth_start(
    request: Request,
    response: Response,
) -> dict:
    """Start Apple Sign-In OAuth flow."""
    settings = get_settings()

    if not settings.auth_oauth_apple_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apple Sign-In is not enabled",
        )

    if not settings.apple_client_id or not settings.apple_team_id:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Apple Sign-In is not configured",
        )

    # Read private key from file if path is provided
    private_key = None
    if settings.apple_private_key_path:
        try:
            with open(settings.apple_private_key_path, "r") as f:
                private_key = f.read()
        except Exception as e:
            logger.error("Failed to read Apple private key: %s", sanitize_for_log(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Apple Sign-In private key not found",
            ) from None

    if not private_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Apple Sign-In private key not configured",
        )

    if not settings.google_redirect_uri:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Apple Sign-In redirect URI is not configured",
        )

    from core.oauth import AppleOAuthProvider

    provider = AppleOAuthProvider(
        client_id=settings.apple_client_id,
        client_secret="",  # Not used for Apple
        # Both providers land on the same callback endpoint - there is one
        # route, "/oauth/callback" - so the Apple redirect URI is the URI
        # that is configured. It used to be derived by replacing every
        # "google" in it with "apple", which also rewrote a "google" in the
        # host, the query or any other segment of the URL.
        redirect_uri=settings.google_redirect_uri,
        team_id=settings.apple_team_id,
        key_id=settings.apple_key_id or "",
        private_key=private_key,
    )

    # Generate state and PKCE verifier
    import secrets

    state = secrets.token_urlsafe(32)
    code_verifier = AppleOAuthProvider.generate_pkce_verifier()
    code_challenge = AppleOAuthProvider.generate_pkce_challenge(code_verifier)

    # Store state and verifier in cookies for callback
    response.set_cookie(
        key="oauth_state",
        value=state,
        max_age=600,
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="lax",
    )
    response.set_cookie(
        key="oauth_code_verifier",
        value=code_verifier,
        max_age=600,
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="lax",
    )
    response.set_cookie(
        key="oauth_provider",
        value="apple",
        max_age=600,
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="lax",
    )

    auth_url = provider.get_authorization_url(
        state=state,
        code_challenge=code_challenge,
    )

    return {"authorization_url": auth_url}


# Magic link
#
# Passwordless sign-in by an e-mailed link. It exists only where a real mail
# transport can deliver the link (the same check the capabilities endpoint
# publishes as `auth.magic_link`). The request answers the same sentence for
# every address, so it never says whether an account exists; the link is a
# keyed hash in the database, works once (one conditional UPDATE), expires in
# fifteen minutes, and an address gets at most three links per window.

MAGIC_LINK_TTL_SECONDS = 900
MAGIC_LINK_PER_ADDRESS = 3
MAGIC_LINK_WINDOW_SECONDS = 900
_MAGIC_LINK_SENT = "If the address can sign in, a link is on its way."


def _magic_link_available(request: Request) -> bool:
    settings = get_settings()
    return bool(
        getattr(settings, "auth_magic_link_enabled", False) is True
        and getattr(request.app.state, "email_enabled", False)
        and _frontend_url()
    )


async def _send_magic_link(email: str, link: str) -> None:
    try:
        await get_email_service().send_magic_link_email(
            to=email, link=link, minutes=MAGIC_LINK_TTL_SECONDS // 60
        )
    except Exception as exc:  # noqa: BLE001 - a failed send must not surface
        logger.warning("Magic link e-mail failed: %s", type(exc).__name__)


@router.post(
    "/magic-link",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="E-mail a sign-in link",
    description="Send a one-time sign-in link to the address. The answer is the same for every address.",
    dependencies=[auth_rate_limit(max_requests=5, window_seconds=60)],
)
async def request_magic_link(
    body: dict[str, str],
    request: Request,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Send a sign-in link."""
    import secrets

    from db.repositories import MagicLinkTokenRepository

    if not _magic_link_available(request):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sign-in by e-mail link is not available",
        )

    email = (body.get("email") or "").strip().lower()
    if not email or "@" not in email or len(email) > 254:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is required")

    settings = get_settings()
    repo = MagicLinkTokenRepository(session)
    if await repo.count_recent(email, MAGIC_LINK_WINDOW_SECONDS) >= MAGIC_LINK_PER_ADDRESS:
        # The same sentence: the limit says nothing about the address either.
        return MessageResponse(message=_MAGIC_LINK_SENT)

    if not getattr(settings, "auth_registration_enabled", True):
        if not await UserRepository(session).get_by_email(email):
            return MessageResponse(message=_MAGIC_LINK_SENT)

    token = secrets.token_urlsafe(32)
    await repo.create(email=email, token=token, expires_seconds=MAGIC_LINK_TTL_SECONDS)
    await session.commit()

    link = f"{_frontend_url()}/api/v1/auth/magic-link/verify?token={token}"
    background.add_task(_send_magic_link, email, link)
    return MessageResponse(message=_MAGIC_LINK_SENT)


@router.get(
    "/magic-link/verify",
    summary="Follow a sign-in link",
    description="Consume a one-time sign-in link, set the session and return to the interface.",
    dependencies=[auth_rate_limit(max_requests=10, window_seconds=60)],
)
async def verify_magic_link(
    request: Request,
    token: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Sign in with the link."""
    from db.repositories import MagicLinkTokenRepository

    frontend_url = _frontend_url()
    if not frontend_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    def fail(code: str) -> Response:
        return RedirectResponse(
            f"{frontend_url}/auth/oauth/callback?error={code}",
            status_code=status.HTTP_302_FOUND,
        )

    email = await MagicLinkTokenRepository(session).consume(token) if token else None
    if not email:
        await session.commit()
        return fail("link_invalid")

    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(email)
    if user is None:
        if not getattr(get_settings(), "auth_registration_enabled", True):
            await session.commit()
            return fail("link_invalid")
        # Following the link proves the address, so the new account is verified.
        user = await user_repo.create(email=email, full_name=None, is_verified=True)
    elif not user.is_verified:
        user.is_verified = True

    if not user.is_active:
        await session.commit()
        return fail("account_inactive")

    await user_repo.update_last_login(user)
    access_token = create_access_token(subject=user.id, roles=[user.role])
    refresh_token_value = generate_refresh_token()
    user_agent, ip_address = _get_client_info(request)
    await RefreshTokenRepository(session).create(
        user_id=user.id,
        token=refresh_token_value,
        expires_days=get_refresh_token_expire_days(),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await session.commit()

    redirect = RedirectResponse(
        f"{frontend_url}/auth/oauth/callback", status_code=status.HTTP_302_FOUND
    )
    _set_auth_cookies(redirect, access_token, refresh_token_value)
    return redirect


# The generic start route is declared last, so the fixed routes above it
# ("/oauth/callback", "/oauth/google", "/oauth/apple") are matched first.
@router.get(
    "/oauth/{provider}",
    summary="Start an OAuth flow",
    description="Start the sign-in with GitHub, Microsoft, LinkedIn or Google.",
)
async def oauth_start(provider: str, response: Response) -> dict:
    """Start the OAuth flow of the named provider."""
    return _start_oauth(provider, response)
