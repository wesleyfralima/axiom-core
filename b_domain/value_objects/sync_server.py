"""What the sync server keeps besides the log: accounts, devices, invites.

Secrets (a device's token, an invite code) are handed out once and kept only
as a hash (``secret_hash``): a copy of the server's database does not let
anyone sync.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from a_core import ValueObject

WEB_SESSION: timedelta = timedelta(days=30)
"""How long a browser stays logged in without being used."""

_EASY_TO_READ: str = "abcdefghjkmnpqrstuvwxyz23456789"
"""Letters and digits nobody takes one for another."""


def new_secret(nbytes: int = 32) -> str:
    """A new random secret, URL-safe (a token, an invite code)."""
    return secrets.token_urlsafe(nbytes)


def new_password() -> str:
    """A new random password a person can read and type: ``kfmw-7tqr-x9hd``."""
    drawn: str = "".join(secrets.choice(_EASY_TO_READ) for _ in range(12))
    return "-".join(drawn[i : i + 4] for i in range(0, len(drawn), 4))


def as_typed(password: str) -> str:
    """A ``new_password`` however it was typed or pasted: with spaces, in
    capitals, with no dashes."""
    return "".join(c for c in password.lower() if c.isalnum())


def secret_hash(secret: str) -> str:
    """What the server keeps of a secret (SHA-256, hex): a token is random
    and long, so a fast hash is enough — unlike a password."""
    return hashlib.sha256(secret.strip().encode()).hexdigest()


@dataclass(frozen=True, kw_only=True)
class SyncAccount(ValueObject):
    """An account on the server: the same user on every device.

    Attributes:
        account_id (UUID): The account (the user's ID on the devices).
        username (str): To sign a device in.
        email (str): The owner's e-mail.
        password_hash (str): The password, hashed (bcrypt).
        created_at (datetime): When it was created.
        terms (str | None): Which terms of use were agreed to (None: made
            before there were any).
    """

    account_id: UUID
    username: str
    email: str
    password_hash: str
    created_at: datetime
    terms: str | None = None


@dataclass(frozen=True, kw_only=True)
class SyncDevice(ValueObject):
    """A device signed in to an account.

    Attributes:
        device_id (UUID): The device (it chose the ID when joining).
        account_id (UUID): Its account.
        name (str): What the owner calls it.
        token_hash (str): Its token, hashed.
        joined_at (datetime): When it joined.
        last_seen_at (datetime | None): When it last pushed or pulled.
        revoked_at (datetime | None): When it was revoked, if it was.
        app_version (str | None): The app's version it last synced with
            (None: one from before versions were sent).
        web (bool): A browser logged in to the web app, not a device that
            syncs: it works on the server's copy, so it neither pushes nor
            pulls, and it ends when it is not used (``WEB_SESSION``).
    """

    device_id: UUID
    account_id: UUID
    name: str
    token_hash: str
    joined_at: datetime
    last_seen_at: datetime | None = None
    revoked_at: datetime | None = None
    app_version: str | None = None
    web: bool = False

    def has_ended(self, now: datetime) -> bool:
        """Whether a browser's session ended for not being used."""
        used: datetime = self.last_seen_at or self.joined_at
        return self.web and now - used > WEB_SESSION


@dataclass(frozen=True, kw_only=True)
class LoginAttempt(ValueObject):
    """A password tried, kept for as long as it counts (``use_cases/
    sync_server/_password.py``). The username and the address are hashed: a
    password typed in the wrong field is not kept.

    Attributes:
        attempt_id (UUID): The attempt.
        username_hash (str): The username tried, whatever its case.
        address_hash (str | None): Where it came from, when known.
        at (datetime): When.
    """

    attempt_id: UUID
    username_hash: str
    address_hash: str | None
    at: datetime


@dataclass(frozen=True, kw_only=True)
class SignUp(ValueObject):
    """An account somebody tried to create with no invite, kept for as long
    as it counts (``use_cases/sync_server/sign_up.py``).

    Attributes:
        sign_up_id (UUID): The try.
        address_hash (str | None): Where it came from, hashed, when known.
        at (datetime): When.
        created (bool): Whether there is an account of it (the username may
            have been taken).
    """

    sign_up_id: UUID
    address_hash: str | None
    at: datetime
    created: bool = True


@dataclass(frozen=True, kw_only=True)
class OneTimePassword(ValueObject):
    """What opens an account once, for who lost its password: whoever comes in
    with it chooses another. The one the account has goes on until then.

    Attributes:
        account_id (UUID): The account.
        password_hash (str): It, hashed (as it is, ``as_typed``).
        until (datetime): When it stops working.
    """

    account_id: UUID
    password_hash: str
    until: datetime
