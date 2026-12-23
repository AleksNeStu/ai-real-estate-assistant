"""The photos and the floor plan of an agent's property.

The agent puts them there; their colleagues see them. A client sees them through
the link of a shortlist (`shortlists.py`).
"""

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from config.settings import get_settings
from db.database import get_db
from db.models import AgentPropertyPhoto, User
from db.photo_repos import PhotoRepository
from db.schemas.workspace import PhotoKind, PhotoOrder, PhotoResponse, PhotoSize
from db.workspace_repos import AgentPropertyRepository
from services.listing_photos import MAX_BYTES, PhotoError, take_in

router = APIRouter(prefix="/me/properties/{property_id}/photos", tags=["Agent workspace"])

MAX_PHOTOS = 20

_REFUSALS = {
    "photo_too_large": "The photo is too large",
    "not_a_photo": "Send a JPEG, a PNG or a WebP",
    "too_many_pixels": "The photo has too many pixels",
    "too_many_photos": f"A listing has at most {MAX_PHOTOS} photos",
    "no_room": "The photos of your listings take all the room there is",
    "no_room_here": "This installation has no room for more photos",
    "order": "Name every photo of the listing once",
}


def _refusal(code: str, http_status: int = 422) -> HTTPException:
    return HTTPException(http_status, {"code": code, "message": _REFUSALS[code]})


def _missing(what: str = "Photo") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


def photo_room() -> int:
    """How many bytes the photos of one account may take."""
    return get_settings().workspace_photos_max_mb * 1024 * 1024


async def own_property_id(
    property_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> str:
    """The property, when it is theirs. A colleague's is not there to be changed."""
    if not await AgentPropertyRepository(session, agent.id).by_ids([property_id]):
        raise _missing("Property")
    return property_id


@router.post(
    "",
    response_model=PhotoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a photo",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(300, "photo-upload"))],
)
async def add_photo(
    file: UploadFile = File(..., description="JPEG, PNG or WebP, at most 20 MB"),
    kind: PhotoKind = Form("photo"),
    property_id: str = Depends(own_property_id),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> PhotoResponse:
    """Add it after the others. What the camera wrote into it, the place included, is dropped."""
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise _refusal("photo_too_large", status.HTTP_413_CONTENT_TOO_LARGE)
    try:
        photo = await take_in(data)
    except PhotoError as exc:
        raise _refusal(exc.reason) from exc
    # Asked right before it is written: reading a photo takes a while, and others come.
    photos = PhotoRepository(session)
    before = await photos.of(property_id)
    if len(before) >= MAX_PHOTOS:
        raise _refusal("too_many_photos")
    size = len(photo.large) + len(photo.small)
    if await photos.bytes_of(agent.id) + size > photo_room():
        raise _refusal("no_room")
    total = get_settings().workspace_photos_total_max_mb * 1024 * 1024
    if await photos.bytes_of_all() + size > total:
        raise _refusal("no_room_here", status.HTTP_507_INSUFFICIENT_STORAGE)
    added = await photos.add(
        AgentPropertyPhoto(
            property_id=property_id,
            kind=kind,
            position=before[-1].position + 1 if before else 0,
            width=photo.width,
            height=photo.height,
            size=size,
            large=photo.large,
            small=photo.small,
        )
    )
    await session.commit()
    return PhotoResponse.model_validate(added)


@router.put(
    "",
    response_model=list[PhotoResponse],
    summary="Put the photos in order",
    dependencies=[Depends(refuse_a_viewer)],
)
async def arrange_photos(
    body: PhotoOrder,
    property_id: str = Depends(own_property_id),
    session: AsyncSession = Depends(get_db),
) -> list[PhotoResponse]:
    """The first one is the cover."""
    photos = PhotoRepository(session)
    by_id = {photo.id: photo for photo in await photos.of(property_id)}
    if sorted(body.ids) != sorted(by_id):
        raise _refusal("order")
    ordered = [by_id[photo_id] for photo_id in body.ids]
    await photos.arrange(ordered)
    await session.commit()
    return [PhotoResponse.model_validate(photo) for photo in ordered]


@router.delete(
    "/{photo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a photo",
    dependencies=[Depends(refuse_a_viewer)],
)
async def delete_photo(
    photo_id: str,
    property_id: str = Depends(own_property_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    if not await PhotoRepository(session).delete(property_id, photo_id):
        raise _missing()
    await session.commit()


@router.get(
    "/{photo_id}",
    summary="See a photo",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
)
async def get_photo(
    property_id: str,
    photo_id: str,
    size: PhotoSize = Query("small"),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """The picture, for its agent and their colleagues."""
    picture = await PhotoRepository(session).for_agent(agent.id, property_id, photo_id, size)
    if picture is None:
        raise _missing()
    return Response(picture, media_type="image/jpeg")
