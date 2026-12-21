"""'Forgot password' links: a random URL-safe token, stored only as a SHA-256 hash, single use, short expiry.

Only active accounts can be reset. Pending or invited accounts use their activation e-mail instead, and deactivated accounts stay locked.
"""
import os
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import settings
from .emailer import queue_email
from .models import PasswordReset, User
from .ratelimit import RateLimiter
from .tokens import hash_token, new_token, token_state

try:
    RESET_TTL_MINUTES = int(os.getenv("RESET_TTL_MINUTES", "60") or 60)
except ValueError:
    RESET_TTL_MINUTES = 60
COOLDOWN_SECONDS = 60                       # at most one new link per account per minute

# per client IP. Generous on purpose: behind a proxy many visitors can share one address.
reset_limiter = RateLimiter(limit=int(os.getenv("RESET_RATE_LIMIT", "30")), window_s=600)


def can_reset(user: Optional[User]) -> bool:
    return user is not None and bool(user.is_active) and user.account_status == "active"


def reset_body(name: str, link: str, minutes: int) -> str:
    return (
        f"Hello {name},\n\n"
        "We received a request to reset the password of your Acadeno AI account.\n"
        f"Choose a new password here (single use, valid for {minutes} minutes):\n\n"
        f"{link}\n\n"
        "If you did not ask for this, ignore this e-mail. Your password stays the same.\n"
    )


def create(db: Session, user: User) -> Optional[str]:
    """Revokes older pending links, stores a new one and queues the e-mail (the caller commits).
    Returns the plaintext token, or None when a link was already sent within the last minute."""
    now = datetime.utcnow()
    recent = db.scalar(select(PasswordReset.id).where(
        PasswordReset.user_id == user.id, PasswordReset.status == "pending",
        PasswordReset.created_at > now - timedelta(seconds=COOLDOWN_SECONDS)))
    if recent:
        return None
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.status == "pending").values(status="revoked"))
    token = new_token()
    db.add(PasswordReset(user_id=user.id, token_hash=hash_token(token), expires_at=now + timedelta(minutes=RESET_TTL_MINUTES)))
    db.flush()
    link = f"{settings.APP_BASE_URL.rstrip('/')}/reset-password?token={token}"
    queue_email(db, user.email, "Reset your Acadeno password", reset_body(user.full_name, link, RESET_TTL_MINUTES), kind="reset")
    return token


def find(db: Session, token: str) -> Optional[PasswordReset]:
    return db.scalar(select(PasswordReset).where(PasswordReset.token_hash == hash_token(token)))


def state_of(row: PasswordReset) -> str:
    """pending | used | revoked | expired"""
    return token_state(row.status, row.expires_at)


def consume(db: Session, row: PasswordReset):
    """Marks this link used and withdraws any other pending link of the same account."""
    db.execute(update(PasswordReset).where(PasswordReset.user_id == row.user_id, PasswordReset.status == "pending",
                                           PasswordReset.id != row.id).values(status="revoked"))
    row.status, row.used_at = "used", datetime.utcnow()