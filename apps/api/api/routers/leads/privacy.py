"""The redaction of the contact details of a lead.

In demo mode `api.deps.auth.get_current_user` hands EVERY caller the synthetic
admin account (id="demo-user-id"), so an anonymous visitor would otherwise be
able to list every lead and read every lead's real email address. The helpers
below redact the contact fields for that actor while leaving the behaviour of a
genuinely authenticated admin/agent untouched.
"""

from typing import Any, Optional

from db.models import User

DEMO_USER_ID = "demo-user-id"
DEMO_USER_EMAIL = "demo@example.com"


def _is_demo_actor(user: Optional[User]) -> bool:
    """True when the caller is the synthetic demo/anonymous identity."""
    if user is None:
        return True
    if getattr(user, "id", None) == DEMO_USER_ID:
        return True
    if getattr(user, "email", None) == DEMO_USER_EMAIL:
        return True
    return False


def _capture_merge_keys(
    user: Optional[User],
    body_user_id: Optional[str],
    body_email: Optional[str],
) -> tuple[Optional[str], bool, bool]:
    """Which keys a public capture request may use to name an existing lead.

    A lead may be found by the visitor's own tracking id - always, because
    that id is the one the browser holds for that visitor. An account id and
    an address may only be used when the request proved that very identity:
    a token behind the account id, or an address that is the address of the
    account the token proved. An address on its own is not an identity, and
    whoever knows an address could otherwise read that person's lead and
    write the consent the GDPR record is made of.

    Returns the account id that may be written onto the lead, and whether
    the account id and the address may name an existing lead.
    """
    is_admin = user is not None and user.role in ("admin", "superuser") and not _is_demo_actor(user)
    proven_user_id = user.id if user else None
    proven_email = (user.email or "").strip().lower() if user else ""

    merge_by_user = bool(is_admin or (proven_user_id and body_user_id == proven_user_id))
    merge_by_email = bool(
        is_admin or (proven_email and body_email and body_email.strip().lower() == proven_email)
    )

    # A user id the request did not prove is not carried into the lead: it
    # would attach this lead to somebody else's account.
    linked_user_id = body_user_id if merge_by_user else None
    return linked_user_id, merge_by_user, merge_by_email


def _mask_email(email: Optional[str]) -> Optional[str]:
    """Reduce an email address to a non-identifying hint (e.g. ``a***@example.com``)."""
    if not email:
        return None
    local, separator, domain = email.partition("@")
    if not separator:
        return "***"
    masked_local = "*" if len(local) <= 1 else f"{local[0]}***"
    return f"{masked_local}@{domain}"


def _mask_phone(phone: Optional[str]) -> Optional[str]:
    """Reduce a phone number to its last two digits."""
    if not phone:
        return None
    digits = "".join(char for char in phone if char.isdigit())
    if len(digits) <= 2:
        return "***"
    return f"***{digits[-2:]}"


def _mask_name(name: Optional[str]) -> Optional[str]:
    """Reduce a person's name to a non-identifying initial (e.g. ``A***``).

    A visitor's name is personal detail exactly as much as their address is,
    and the public lead endpoints collect one (``POST /leads`` takes a name, a
    phone number and an email address). Masking only the address would leave
    the other two columns readable.
    """
    if not name:
        return None
    stripped = name.strip()
    if not stripped:
        return None
    return f"{stripped[0]}***"


def _redact_contact(
    email: Optional[str],
    phone: Optional[str],
    *,
    keep_email: Optional[str] = None,
) -> tuple[Optional[str], Optional[str]]:
    """Return an ``(email, phone)`` pair that is safe to hand to the caller.

    The email is preserved only when it is exactly the address the caller
    submitted (their own input, so echoing it leaks nothing new). Every other
    address is masked. The phone is always masked: a phone number is never
    supplied by the caller on the public tracking endpoints.
    """
    visible_email: Optional[str]
    if keep_email and email and email.strip().lower() == keep_email.strip().lower():
        visible_email = email
    else:
        visible_email = _mask_email(email)
    return visible_email, _mask_phone(phone)


def _redact_lead_identity(
    lead: Any,
    *,
    keep_email: Optional[str] = None,
    keep_name: Optional[str] = None,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Return the ``(email, phone, name)`` triple that is safe to hand out.

    A field is left readable only when it is exactly what the caller just
    submitted — their own input, echoed back, which leaks nothing new. Every
    other visitor's details are masked.
    """
    email, phone = _redact_contact(lead.email, lead.phone, keep_email=keep_email)
    name = lead.name
    if keep_name and name and name.strip().lower() == keep_name.strip().lower():
        visible_name = name
    else:
        visible_name = _mask_name(name)
    return email, phone, visible_name
