"""Profile management router (User Profile Management)."""

import asyncio
import logging
import os
from datetime import UTC, datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from api.deps.auth import get_current_active_user, start_as_agent
from api.routers.auth_jwt.security import _clear_auth_cookies
from api.routers.leads.privacy import _is_demo_actor
from config.state import state_path
from core.security_utils import sanitize_for_log
from db.database import get_db
from db.models import User
from models.user_model_preferences import MODEL_PREFS_MANAGER
from services.account_data import (
    delete_account,
    export_account,
    forget_outside_the_database,
    remove_files,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/profile", tags=["Profile"])


# Configuration
_AVATAR_UPLOAD_DIR = state_path("uploads/avatars")
_AVATAR_MAX_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB
_AVATAR_ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp"}


# --- Pydantic Models ---


class ProfileUpdate(BaseModel):
    """Schema for profile update (partial)."""

    full_name: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None


class ProfileResponse(BaseModel):
    """Schema for profile response."""

    id: str
    email: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    timezone: str = "UTC"
    language: str = "en"
    bio: Optional[str] = None
    privacy_settings: dict = {}
    is_active: bool = True
    is_verified: bool = False
    role: str = "user"
    created_at: datetime
    last_login_at: Optional[datetime] = None
    gdpr_consent_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PrivacySettings(BaseModel):
    """Schema for privacy settings."""

    profile_visible: bool = True
    activity_visible: bool = False
    show_email: bool = False
    show_phone: bool = False
    allow_contact: bool = True


class AvatarUploadResponse(BaseModel):
    """Schema for avatar upload response."""

    avatar_url: str
    message: str = "Avatar uploaded successfully"


class AccountDeletion(BaseModel):
    """The address of the account, typed by the person who deletes it."""

    email: str


# --- Helper Functions ---


def _delete_avatar_file(avatar_path: str) -> None:
    """Delete avatar file from storage."""
    try:
        if os.path.exists(avatar_path):
            os.remove(avatar_path)
    except Exception as e:
        logger.warning(
            "Failed to delete avatar file %s: %s",
            sanitize_for_log(avatar_path),
            sanitize_for_log(e),
        )


# --- API Endpoints ---


@router.get("", response_model=ProfileResponse)
async def get_profile(
    user: User = Depends(get_current_active_user),
):
    """Get current user's profile."""
    return ProfileResponse.model_validate(user)


@router.post("/become-agent", response_model=ProfileResponse)
async def become_agent(
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
):
    """Give the account the workspace of an agent. Asking again changes nothing."""
    start_as_agent(user)
    # Before the answer: the page reads the account again at once.
    await session.commit()
    return ProfileResponse.model_validate(user)


@router.put("", response_model=ProfileResponse)
async def update_profile(
    profile_update: ProfileUpdate,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
):
    """Update current user's profile (partial update)."""
    update_data = profile_update.model_dump(exclude_unset=True)
    if not update_data:
        return ProfileResponse.model_validate(user)

    # Apply partial updates
    for field, value in update_data.items():
        if hasattr(user, field):
            setattr(user, field, value)

    session.add(user)
    await session.commit()
    await session.refresh(user)

    return ProfileResponse.model_validate(user)


@router.post("/avatar", response_model=AvatarUploadResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
):
    """Upload avatar image."""
    # Validate file type
    if file.content_type not in _AVATAR_ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Allowed: PNG, JPG, WEBP",
        )

    # Read file content
    content = await file.read()
    file_size = len(content)

    # Check file size
    if file_size > _AVATAR_MAX_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {_AVATAR_MAX_SIZE_BYTES // (1024 * 1024)} MB",
        )

    # Validate file content (basic check for valid image header)
    header = content[:8]
    is_valid_image = (
        header.startswith(b"\x89PNG\r\n\x1a\n")  # PNG
        or header.startswith(b"\xff\xd8\xff")  # JPEG
        or header.startswith(b"RIFF")  # WEBP
    )
    if not is_valid_image:
        raise HTTPException(
            status_code=400,
            detail="Invalid image file",
        )

    # Ensure upload directory exists
    os.makedirs(_AVATAR_UPLOAD_DIR, exist_ok=True)

    # Generate unique filename
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    file_ext = (
        file.filename.split(".")[-1].lower() if file.filename and "." in file.filename else "png"
    )
    unique_filename = f"avatar_{user.id}_{timestamp}.{file_ext}"
    avatar_path = os.path.join(_AVATAR_UPLOAD_DIR, unique_filename)

    # Save file
    with open(avatar_path, "wb") as f:
        f.write(content)

    # Generate URL
    avatar_url = f"/uploads/avatars/{unique_filename}"

    # Update user
    user.avatar_url = avatar_url
    session.add(user)
    await session.commit()

    return AvatarUploadResponse(
        avatar_url=avatar_url,
        message="Avatar uploaded successfully",
    )


@router.delete("/avatar")
async def delete_avatar(
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
):
    """Delete user's avatar."""
    if not user.avatar_url:
        return {"message": "No avatar to delete"}

    # Delete from storage
    if user.avatar_url:
        # Extract filename from URL
        filename = user.avatar_url.split("/")[-1]
        avatar_path = os.path.join(_AVATAR_UPLOAD_DIR, filename)
        _delete_avatar_file(avatar_path)

    # Update user
    user.avatar_url = None
    session.add(user)
    await session.commit()

    return {"message": "Avatar deleted successfully"}


@router.put("/privacy", response_model=ProfileResponse)
async def update_privacy_settings(
    privacy_settings: PrivacySettings,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
):
    """Update privacy settings."""
    user.privacy_settings = privacy_settings.model_dump()
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return ProfileResponse.model_validate(user)


@router.get("/export", response_class=JSONResponse)
async def export_data(
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Everything this service holds about the account, as one JSON file."""
    data = {
        "exported_at": datetime.now(UTC),
        **await export_account(session, user),
    }
    return JSONResponse(
        jsonable_encoder(data),
        headers={"Content-Disposition": 'attachment; filename="my-data.json"'},
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    confirmation: AccountDeletion,
    response: Response,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Delete the account, its data and its files. There is no way back."""
    if _is_demo_actor(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The demo account cannot be deleted")
    if confirmation.email.strip().lower() != user.email.lower():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "This is not the e-mail address of the account"
        )
    user_id, email = user.id, user.email
    files = await delete_account(session, user)
    await session.commit()
    extensions.tell(session)
    remove_files(files)
    await asyncio.to_thread(forget_outside_the_database, user_id, email)
    MODEL_PREFS_MANAGER.forget(email)
    _clear_auth_cookies(response)
