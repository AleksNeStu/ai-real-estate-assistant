"""An agency: who is in it, who may come in, and what its people offer."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .workspace import AgentPropertyResponse, Name

AgencyRole = Literal["owner", "agent", "viewer"]
InvitedRole = Literal["agent", "viewer"]


class AgencyCreate(BaseModel):
    name: Name


class AgencySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    created_at: datetime


class AgencyMemberResponse(BaseModel):
    id: str = Field(..., description="The membership, not the account")
    name: Optional[str] = None
    email: Optional[str] = Field(None, description="Only an owner sees it")
    role: AgencyRole
    me: bool


class AgencyMemberUpdate(BaseModel):
    role: AgencyRole


class HandOver(BaseModel):
    to: str = Field(..., description="The membership of whoever receives the listings")


class HandOverResponse(BaseModel):
    moved: int
    stayed: int = Field(
        ..., description="The other one has a listing with this number, or brought the same row"
    )


class AgencyInvitationCreate(BaseModel):
    role: InvitedRole = Field(..., description="An owner is made of a member, not of a link")


class AgencyInvitationResponse(BaseModel):
    """A link that waits. The link itself is shown once, when it is made."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    role: InvitedRole
    expires_at: datetime


class AgencyInvitationLink(AgencyInvitationResponse):
    token: str = Field(..., description="The secret of the link. Nothing can show it again")


class AgencyResponse(BaseModel):
    """The agency as one person sees it. Without one, everything in it is empty."""

    agency: Optional[AgencySummary] = None
    my_role: Optional[AgencyRole] = None
    may_open: bool = Field(..., description="Whether this person can open the agency")
    members: list[AgencyMemberResponse]
    invitations: list[AgencyInvitationResponse]


class AgencyInvitationPreview(BaseModel):
    """What a link opens, before it is accepted."""

    agency_name: str
    role: InvitedRole


class AgencyJoin(BaseModel):
    token: str = Field(..., min_length=1, max_length=200)


class ColleaguePropertyResponse(AgentPropertyResponse):
    agent_name: Optional[str] = None


class ColleaguePropertyListResponse(BaseModel):
    items: list[ColleaguePropertyResponse]
    total: int
    cities: list[str] = Field(..., description="Every city there is, whatever was searched for")
