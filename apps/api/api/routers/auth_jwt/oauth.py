"""OAuth provider plumbing: cookies, the start redirect and the account linking."""

import logging
from typing import Optional

from fastapi import (
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from core.cookies import https_only
from db.models import User

logger = logging.getLogger("api.routers.auth_jwt")


OAUTH_COOKIE_MAX_AGE = 600  # 10 minutes


def _oauth_cookie(response: Response, key: str, value: str) -> None:
    from . import get_settings

    settings = get_settings()
    response.set_cookie(
        key=key,
        value=value,
        max_age=OAUTH_COOKIE_MAX_AGE,
        httponly=True,
        secure=https_only(settings),
        samesite="lax",
    )


def _frontend_url() -> Optional[str]:
    from . import get_settings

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

    from . import get_settings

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


async def _find_or_create_oauth_user(
    session: AsyncSession, user_info, language: str = "en"
) -> User:
    """The account the provider identity signs into.

    An identity seen before signs into its account. A new identity links to
    an existing account only when the provider vouches for the address
    (``email_verified``) - otherwise anyone who can type an address into an
    identity provider could take over the account that owns it.
    """
    from . import (
        OAuthAccountRepository,
        UserRepository,
    )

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
                language=language,
            )
            oauth_account.user_id = user.id
            await session.flush()
        return user

    if not user_info.email:
        user = await user_repo.create(
            email=f"{user_info.provider}_{user_info.provider_user_id}@oauth.local",
            full_name=user_info.name,
            is_verified=False,
            language=language,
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
                language=language,
            )

    await oauth_repo.create(
        user_id=user.id,
        provider=user_info.provider,
        provider_user_id=user_info.provider_user_id,
        provider_email=user_info.email,
    )
    return user
