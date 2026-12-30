"""The router object and the credential (e-mail and password) endpoints."""

import logging
from datetime import UTC, datetime
from typing import Optional

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from api.audit import AuditEvent, AuditEventType, AuditLevel
from api.deps.auth import get_current_active_user
from core.jwt import own_csrf_token
from core.visitor_language import language_of
from db.database import get_db
from db.models import User
from db.schemas import (
    MessageResponse,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)

from .challenge import ask_challenge
from .security import (
    _clear_auth_cookies,
    _get_client_info,
    _get_client_ip,
    _set_auth_cookies,
    auth_rate_limit,
)

logger = logging.getLogger("api.routers.auth_jwt")


router = APIRouter(prefix="/auth", tags=["JWT Auth"])


async def _send_verification_letter(session: AsyncSession, user: User, request: Request) -> None:
    """Send the link that confirms the address of an account. Older links stop working."""
    from core.jwt import generate_verification_token
    from db.repositories import EmailVerificationTokenRepository

    from . import get_email_service, get_settings

    tokens = EmailVerificationTokenRepository(session)
    await tokens.invalidate_for_user(user.id)
    link_token = generate_verification_token()
    await tokens.create(user_id=user.id, token=link_token, expires_hours=24)
    # The link has to work as soon as the letter arrives.
    await session.commit()
    await get_email_service().send_verification_email(
        to=user.email,
        verification_token=link_token,
        verification_url=f"{get_settings().frontend_url}/auth/verify-email",
        language=language_of(request),
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Create a new user account with email and password.",
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60), ask_challenge()],
)
async def register(
    body: UserCreate,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Register a new user."""
    from . import (
        RefreshTokenRepository,
        UserRepository,
        create_access_token,
        generate_refresh_token,
        get_access_token_expire_minutes,
        get_refresh_token_expire_days,
        get_settings,
        hash_password,
    )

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
        role=body.role,
        is_verified=is_verified,
        # The visitor agreed to the processing of their data at sign-up; the
        # moment is recorded, so the register form can prove it later.
        gdpr_consent_at=datetime.now(UTC) if body.consent_given else None,
        language=language_of(request),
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

    # Before the answer: the browser asks who it is at once, on another connection.
    await session.commit()
    extensions.tell(session)

    if not is_verified:
        try:
            await _send_verification_letter(session, user, request)
        except Exception:
            # The account exists: its owner can ask for the letter again.
            logger.exception("The letter that confirms the address was not sent")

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
    from . import (
        AccountLockoutService,
        RefreshTokenRepository,
        UserRepository,
        create_access_token,
        generate_refresh_token,
        get_access_token_expire_minutes,
        get_audit_logger,
        get_refresh_token_expire_days,
        hash_password,
        needs_rehash,
        verify_password,
    )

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

    # Check if account is locked (Account Lockout)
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
        # Record failed attempt (Account Lockout)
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

    # Clear failed attempts on successful login (Account Lockout)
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
    from . import RefreshTokenRepository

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
    from . import (
        RefreshTokenRepository,
        UserRepository,
        create_access_token,
        generate_refresh_token,
        get_access_token_expire_minutes,
        get_refresh_token_expire_days,
    )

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

    # The next request of the browser follows at once.
    await session.commit()

    # The mark stays the same: a request that is on its way carries the old one.
    mark = own_csrf_token(request.cookies.get("csrf_token"))
    _set_auth_cookies(response, new_access_token, new_refresh_token, mark)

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

    from . import UserRepository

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
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60), ask_challenge()],
)
async def resend_verification(
    body: dict[str, str],
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Resend verification email."""
    from . import UserRepository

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

    await _send_verification_letter(session, user, request)

    return MessageResponse(
        message="If the email exists and is not verified, a new verification email has been sent.",
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request password reset",
    description="Request a password reset email.",
    dependencies=[auth_rate_limit(max_requests=3, window_seconds=60), ask_challenge()],
)
async def forgot_password(
    body: dict[str, str],
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Request password reset email."""
    from db.repositories import PasswordResetTokenRepository

    from . import (
        UserRepository,
        get_email_service,
        get_settings,
    )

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
        logger.info("Password reset token generated (development); sent by e-mail, never logged")

    # Send email using email service
    email_service = get_email_service()
    reset_url = f"{settings.frontend_url}/auth/reset-password"
    await email_service.send_password_reset_email(
        to=user.email,
        reset_token=reset_token,
        reset_url=reset_url,
        language=language_of(request),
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

    from . import (
        RefreshTokenRepository,
        UserRepository,
        hash_password,
    )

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

    from . import (
        AccountLockoutService,
        UserRepository,
    )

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
