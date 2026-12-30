"""The OAuth and magic-link endpoints."""

import logging
from typing import Optional
from urllib.parse import urlencode

from fastapi import (
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from core.security_utils import sanitize_for_log
from core.visitor_language import language_of
from db.database import get_db
from db.schemas import (
    MessageResponse,
    TokenResponse,
    UserResponse,
)

from .challenge import ask_challenge
from .magic_link import (
    _MAGIC_LINK_SENT,
    MAGIC_LINK_PER_ADDRESS,
    MAGIC_LINK_TTL_SECONDS,
    MAGIC_LINK_WINDOW_SECONDS,
    _magic_link_available,
    _send_magic_link,
)
from .oauth import (
    _clear_oauth_cookies,
    _find_or_create_oauth_user,
    _frontend_url,
    _oauth_cookie,
    _oauth_failure,
    _OAuthFlowError,
    _start_oauth,
)
from .routes import (
    router,
)
from .security import (
    _get_client_info,
    _set_auth_cookies,
    auth_rate_limit,
)

logger = logging.getLogger("api.routers.auth_jwt")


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

    from . import (
        RefreshTokenRepository,
        UserRepository,
        create_access_token,
        generate_refresh_token,
        get_access_token_expire_minutes,
        get_refresh_token_expire_days,
        get_settings,
    )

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
        user = await _find_or_create_oauth_user(session, user_info, language_of(request))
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

    # Before the answer: the browser follows the redirect and asks who it is.
    await session.commit()
    extensions.tell(session)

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
    from . import get_settings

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
    _oauth_cookie(response, "oauth_state", state)
    _oauth_cookie(response, "oauth_code_verifier", code_verifier)
    _oauth_cookie(response, "oauth_provider", "apple")

    auth_url = provider.get_authorization_url(
        state=state,
        code_challenge=code_challenge,
    )

    return {"authorization_url": auth_url}


@router.post(
    "/magic-link",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="E-mail a sign-in link",
    description="Send a one-time sign-in link to the address. The answer is the same for every address.",
    dependencies=[auth_rate_limit(max_requests=5, window_seconds=60), ask_challenge()],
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

    from . import (
        UserRepository,
        get_settings,
    )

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

    # A page of ours with a button. Mail scanners open every link of a letter
    # before the person does, so opening it may not use the link up.
    link = f"{_frontend_url()}/auth/magic-link?token={token}"
    background.add_task(_send_magic_link, email, link, language_of(request))
    return MessageResponse(message=_MAGIC_LINK_SENT)


@router.get(
    "/magic-link/verify",
    summary="Open an older sign-in link",
    description="Lead a link from an older letter to the page that asks for the click. The link is not used up.",
)
async def open_magic_link(token: Optional[str] = None) -> Response:
    """Letters sent before the page existed point here."""
    frontend_url = _frontend_url()
    if not frontend_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")
    return RedirectResponse(
        f"{frontend_url}/auth/magic-link?{urlencode({'token': token or ''})}",
        status_code=status.HTTP_302_FOUND,
    )


@router.post(
    "/magic-link/verify",
    response_model=MessageResponse,
    summary="Sign in with a link",
    description="Consume a one-time sign-in link and set the session.",
    dependencies=[auth_rate_limit(max_requests=10, window_seconds=60)],
)
async def verify_magic_link(
    body: dict[str, str],
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Sign in with the link."""
    from db.repositories import MagicLinkTokenRepository

    from . import (
        RefreshTokenRepository,
        UserRepository,
        create_access_token,
        generate_refresh_token,
        get_refresh_token_expire_days,
        get_settings,
    )

    def refused(code: str) -> HTTPException:
        # The page knows these codes and says each in its own language.
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code)

    token = (body.get("token") or "").strip()
    email = await MagicLinkTokenRepository(session).consume(token) if token else None
    if not email:
        await session.commit()
        raise refused("link_invalid")

    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(email)
    if user is None:
        if not getattr(get_settings(), "auth_registration_enabled", True):
            await session.commit()
            raise refused("link_invalid")
        # Following the link proves the address, so the new account is verified.
        user = await user_repo.create(
            email=email, full_name=None, is_verified=True, language=language_of(request)
        )
    elif not user.is_verified:
        user.is_verified = True

    if not user.is_active:
        await session.commit()
        raise refused("account_inactive")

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
    extensions.tell(session)

    _set_auth_cookies(response, access_token, refresh_token_value)
    return MessageResponse(message="Signed in.")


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
