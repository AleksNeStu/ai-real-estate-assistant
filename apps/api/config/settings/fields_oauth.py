"""The OAuth providers the sign-in offers."""

import os
from typing import Optional

from pydantic import BaseModel, Field


class OAuthFields(BaseModel):
    # OAuth - Google
    google_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID"),
        description="Google OAuth client ID",
    )
    google_client_secret: Optional[str] = Field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET"),
        description="Google OAuth client secret",
    )
    google_redirect_uri: Optional[str] = Field(
        default_factory=lambda: os.getenv("GOOGLE_REDIRECT_URI"),
        description="Google OAuth redirect URI",
    )

    # OAuth - the one callback every provider returns to. Each provider app
    # registers this URI; Google's own setting stays as the fallback, because
    # the deployments configured before the other providers carry only that.
    oauth_redirect_uri: Optional[str] = Field(
        default_factory=lambda: os.getenv("OAUTH_REDIRECT_URI"),
        description="OAuth callback URI shared by every provider",
    )

    # OAuth - GitHub (the developer audience)
    github_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("GITHUB_CLIENT_ID"),
        description="GitHub OAuth App client ID",
    )
    github_client_secret: Optional[str] = Field(
        default_factory=lambda: os.getenv("GITHUB_CLIENT_SECRET"),
        description="GitHub OAuth App client secret",
    )

    # OAuth - Microsoft Entra ID (work and personal accounts)
    microsoft_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("MICROSOFT_CLIENT_ID"),
        description="Microsoft Entra app (client) ID",
    )
    microsoft_client_secret: Optional[str] = Field(
        default_factory=lambda: os.getenv("MICROSOFT_CLIENT_SECRET"),
        description="Microsoft Entra client secret",
    )
    microsoft_tenant: str = Field(
        default_factory=lambda: os.getenv("MICROSOFT_TENANT") or "common",
        description="Entra tenant: common, organizations, consumers or a tenant id",
    )

    # OAuth - LinkedIn (OpenID Connect; agents and brokers)
    linkedin_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("LINKEDIN_CLIENT_ID"),
        description="LinkedIn app client ID",
    )
    linkedin_client_secret: Optional[str] = Field(
        default_factory=lambda: os.getenv("LINKEDIN_CLIENT_SECRET"),
        description="LinkedIn app client secret",
    )

    # OAuth - Apple (optional)
    apple_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("APPLE_CLIENT_ID"),
        description="Apple Sign-In client ID (services identifier)",
    )
    apple_team_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("APPLE_TEAM_ID"),
        description="Apple Developer Team ID",
    )
    apple_key_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("APPLE_KEY_ID"),
        description="Apple Sign-In key ID",
    )
    apple_private_key_path: Optional[str] = Field(
        default_factory=lambda: os.getenv("APPLE_PRIVATE_KEY_PATH"),
        description="Path to Apple Sign-In private key file (.p8)",
    )
