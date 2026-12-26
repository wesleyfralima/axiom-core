from dataclasses import dataclass, field
from typing import Any

from a_core import DTO


@dataclass(frozen=True, kw_only=True)
class InviteOutputDTO(DTO):
    """A new invite: its code is shown once and kept only as a hash."""

    code: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class CreateSyncAccountInputDTO(DTO):
    """Request to create an account with an invite.

    Attributes:
        invite (str): The invite code.
        account_id (str): The account's ID (the first device's user ID).
        username (str): To sign devices in (3 to 32 letters, digits, ``._-``).
        email (str): The owner's e-mail.
        password (str): At least 8 characters.
    """

    invite: str = field(repr=False)
    account_id: str
    username: str
    email: str
    password: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class SignUpInputDTO(DTO):
    """Request to create an account with no invite, and log its browser in.

    Attributes:
        username (str): To log in (3 to 32 letters, digits, ``._-``).
        email (str): The owner's e-mail.
        password (str): At least 8 characters.
        terms (str): Which terms of use were agreed to.
        name (str): What the browser is ("Chrome on Android").
        address (str | None): Where the request comes from (how many come
            from one is limited).
        replaces (str | None): The token this browser had, which ends.
    """

    username: str
    email: str
    password: str = field(repr=False)
    terms: str
    name: str
    address: str | None = None
    replaces: str | None = field(default=None, repr=False)


@dataclass(frozen=True, kw_only=True)
class AgreeToTermsInputDTO(DTO):
    """The account of the browser that asks agrees to these terms of use."""

    token: str = field(repr=False)
    terms: str


@dataclass(frozen=True, kw_only=True)
class SyncAccountOutputDTO(DTO):
    """An account that was created."""

    account_id: str
    username: str


@dataclass(frozen=True, kw_only=True)
class RegisterSyncDeviceInputDTO(DTO):
    """Request to sign a device in.

    Attributes:
        username (str): The account's username.
        password (str): Its password.
        device_id (str): The device's ID (it chooses it).
        device_name (str): What the owner calls it (up to 64 characters).
        app_version (str | None): The app's version on it.
        address (str | None): Where the request comes from (wrong passwords
            are counted by it).
    """

    username: str
    password: str = field(repr=False)
    device_id: str
    device_name: str
    app_version: str | None = None
    address: str | None = None


@dataclass(frozen=True, kw_only=True)
class DeviceAccessOutputDTO(DTO):
    """A device signed in: its account and its token (shown once)."""

    account_id: str
    token: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class PushInputDTO(DTO):
    """A device's operations (``SyncOperation.to_payload``), and the app's
    version it runs."""

    token: str = field(repr=False)
    operations: list[dict[str, Any]]
    app_version: str | None = None


@dataclass(frozen=True, kw_only=True)
class PushOutputDTO(DTO):
    """What a push kept.

    Attributes:
        received (int): Operations sent.
        accepted (int): The new ones (the rest the server already had).
    """

    received: int
    accepted: int


@dataclass(frozen=True, kw_only=True)
class PullInputDTO(DTO):
    """A device asking for the account's operations after its cursor, and
    the app's version it runs."""

    token: str = field(repr=False)
    after: int = 0
    limit: int = 500
    app_version: str | None = None


@dataclass(frozen=True, kw_only=True)
class PullOutputDTO(DTO):
    """A page of the account's log.

    Attributes:
        operations (list[dict[str, Any]]): As payloads, in order.
        cursor (int): The last sequence in the page (or ``after``).
        more (bool): Whether there is more after it.
    """

    operations: list[dict[str, Any]]
    cursor: int
    more: bool


@dataclass(frozen=True, kw_only=True)
class ServerTokenInputDTO(DTO):
    """A request that only needs the device's token."""

    token: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class RevokeServerDeviceInputDTO(DTO):
    """Request to revoke one of the account's devices."""

    token: str = field(repr=False)
    device_id: str


@dataclass(frozen=True, kw_only=True)
class ServerDeviceOutputDTO(DTO):
    """A device of the account, as the server knows it (ISO dates)."""

    device_id: str
    name: str
    joined_at: str
    last_seen_at: str | None
    revoked: bool
    app_version: str | None = None
    web: bool = False


@dataclass(frozen=True, kw_only=True)
class LogInInputDTO(DTO):
    """Request to log a browser in to the web app.

    Attributes:
        username (str): The account's username.
        password (str): Its password.
        name (str): What the browser is ("Chrome on Android").
        address (str | None): Where the request comes from.
        replaces (str | None): The token this browser had, which ends.
        new_password (str | None): The one the account will have, when
            ``password`` is a one-time one (else it is not looked at).
    """

    username: str
    password: str = field(repr=False)
    name: str
    address: str | None = None
    replaces: str | None = field(default=None, repr=False)
    new_password: str | None = field(default=None, repr=False)


@dataclass(frozen=True, kw_only=True)
class LoggedInOutputDTO(DTO):
    """A browser logged in: its account and its token (shown once)."""

    account_id: str
    username: str
    token: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class WebSessionOutputDTO(DTO):
    """A browser's session, still good: its account, and its own ID (of a
    device of the account)."""

    account_id: str
    session_id: str


@dataclass(frozen=True, kw_only=True)
class ChangePasswordInputDTO(DTO):
    """Request to change the password of the account of the browser that asks.

    Attributes:
        token (str): The browser's.
        password (str): The account's, typed again: whoever finds a phone
            unlocked does not know it.
        new_password (str): The one it will have.
        address (str | None): Where the request comes from.
    """

    token: str = field(repr=False)
    password: str = field(repr=False)
    new_password: str = field(repr=False)
    address: str | None = None


@dataclass(frozen=True, kw_only=True)
class AccountFoundOutputDTO(DTO):
    """An account found by its e-mail, for who runs the server.

    Attributes:
        account_id (str): Its ID.
        username (str): Its username.
        email (str): Its e-mail, as it was written.
        created_at (str): When it was created (ISO).
    """

    account_id: str
    username: str
    email: str
    created_at: str


@dataclass(frozen=True, kw_only=True)
class MakePasswordInputDTO(DTO):
    """Request, of who runs the server, for a one-time password for somebody
    who lost theirs.

    Attributes:
        token (str): The browser's of who runs the server.
        password (str): Theirs, typed again: whoever finds their phone
            unlocked does not know it.
        username (str): The account that lost its password.
        email (str): Where the request came from: the account's own e-mail.
        address (str | None): Where the request comes from.
    """

    token: str = field(repr=False)
    password: str = field(repr=False)
    username: str
    email: str
    address: str | None = None


@dataclass(frozen=True, kw_only=True)
class PasswordMadeOutputDTO(DTO):
    """A one-time password (shown once), whose it is, where to send it and
    until when it works (ISO)."""

    account_id: str
    username: str
    email: str
    password: str = field(repr=False)
    until: str


@dataclass(frozen=True, kw_only=True)
class DeleteAccountInputDTO(DTO):
    """Request to delete the account of the browser that asks.

    Attributes:
        token (str): The browser's.
        password (str): The account's, typed again: whoever finds a phone
            unlocked does not know it.
        address (str | None): Where the request comes from.
    """

    token: str = field(repr=False)
    password: str = field(repr=False)
    address: str | None = None


@dataclass(frozen=True, kw_only=True)
class WebAccountOutputDTO(DTO):
    """The account as its owner sees it in the web app.

    Attributes:
        username (str): The account's username.
        session_id (str): Which of the devices is asking.
        devices (list[ServerDeviceOutputDTO]): Where the account is open:
            the devices that sync and the browsers logged in.
        terms (str | None): The terms of use agreed to.
    """

    username: str
    session_id: str
    devices: list[ServerDeviceOutputDTO]
    terms: str | None = None
