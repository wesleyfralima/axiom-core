"""The web app's way in: a browser logs in, works for as long as it is used,
and logs out. It is kept among the account's devices, so it is seen and
revoked like one."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from a_core.exceptions import ValidationException
from b_domain.exceptions.sync import NewPasswordNeededError
from b_domain.ports.sync_server_store import SyncServerStore
from b_domain.value_objects.sync_server import (
    SyncAccount,
    SyncDevice,
    as_typed,
    new_secret,
    secret_hash,
)
from c_application.dtos.sync_server_dtos import (
    ChangePasswordInputDTO,
    DeleteAccountInputDTO,
    LoggedInOutputDTO,
    LogInInputDTO,
    ServerTokenInputDTO,
    WebAccountOutputDTO,
    WebSessionOutputDTO,
)
from c_application.use_cases.sync_server._common import (
    SyncServerUseCase,
    checked_password,
    device_output,
)
from c_application.use_cases.sync_server._password import PasswordUseCase

SEEN_EVERY: timedelta = timedelta(hours=1)
"""How often a session's use is noted: not on every request."""


class _WebSessionUseCase[TRequest, TResponse](SyncServerUseCase[TRequest, TResponse]):
    async def _session(self, token: str) -> SyncDevice:
        """The browser a token belongs to; using it keeps it logged in.

        Raises:
            DeviceNotAllowedError: If the token is unknown, revoked or a
                syncing device's.
            SessionEndedError: If it was not used for too long.
        """
        session: SyncDevice = await self._browser(token)
        now: datetime = self.clock.now()
        if now - (session.last_seen_at or session.joined_at) >= SEEN_EVERY:
            await self.store.seen(session.device_id, now)
        return session


class LogInUseCase(PasswordUseCase[LogInInputDTO, LoggedInOutputDTO]):
    """Log a browser in with the account's username and password.

    With a one-time password (``MakePasswordUseCase``) it needs the one the
    account will have too: no session starts before there is one, and every
    other browser is logged out.
    """

    async def execute(self, request: LogInInputDTO) -> LoggedInOutputDTO:
        """Log it in.

        Raises:
            WrongCredentialsError: If the username or password is wrong.
            TooManyAttemptsError: After too many wrong ones.
            NewPasswordNeededError: If it is a one-time password, and there
                is no new one.
            ValidationException: If the new one is too short, or the same.
        """
        account, once = await self._checked(
            request.username, request.password, request.address, one_time=True
        )
        now: datetime = self.clock.now()
        if once:
            if request.new_password is None:
                raise NewPasswordNeededError()
            new: str = checked_password(request.new_password)
            if as_typed(new) == as_typed(request.password):
                raise ValidationException("Choose one that is not the one you got.")
            await self.store.change_password(
                account.account_id, self.hasher.hash(new), keep=None, now=now
            )
        return await open_session(
            self.store, account, request.name, request.replaces, now
        )


class WebSessionUseCase(_WebSessionUseCase[ServerTokenInputDTO, WebSessionOutputDTO]):
    """Whose a browser's request is."""

    async def execute(self, request: ServerTokenInputDTO) -> WebSessionOutputDTO:
        """Find it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
        """
        session: SyncDevice = await self._session(request.token)
        return WebSessionOutputDTO(
            account_id=str(session.account_id), session_id=str(session.device_id)
        )


class WebAccountUseCase(_WebSessionUseCase[ServerTokenInputDTO, WebAccountOutputDTO]):
    """The account, and where it is open."""

    async def execute(self, request: ServerTokenInputDTO) -> WebAccountOutputDTO:
        """Read it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
        """
        session: SyncDevice = await self._session(request.token)
        account: SyncAccount | None = await self.store.account(session.account_id)
        assert account is not None  # its sessions go with it
        now: datetime = self.clock.now()
        devices = [
            device_output(d, now) for d in await self.store.devices(session.account_id)
        ]
        return WebAccountOutputDTO(
            username=account.username,
            session_id=str(session.device_id),
            devices=[d for d in devices if not d.revoked],
            terms=account.terms,
        )


class ChangePasswordUseCase(PasswordUseCase[ChangePasswordInputDTO, None]):
    """Give the account another password, with the one it has typed again.

    Every other browser is logged out, whoever is in it. The devices that
    sync have a token of their own, and go on.
    """

    async def execute(self, request: ChangePasswordInputDTO) -> None:
        """Change it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
            ValidationException: If the new one is too short, or the same.
            WrongCredentialsError: If that is not the password.
            TooManyAttemptsError: After too many wrong ones.
        """
        session: SyncDevice = await self._browser(request.token)
        account: SyncAccount | None = await self.store.account(session.account_id)
        assert account is not None  # its sessions go with it
        new: str = checked_password(request.new_password)
        await self._check_password(account.username, request.password, request.address)
        if new == request.password:
            raise ValidationException("That is the password it already has.")
        await self.store.change_password(
            account.account_id,
            self.hasher.hash(new),
            keep=session.device_id,
            now=self.clock.now(),
        )


class DeleteAccountUseCase(PasswordUseCase[DeleteAccountInputDTO, None]):
    """Delete the account for good, with its password typed again.

    The server forgets it whole. The devices that synced keep their own
    tasks, and are refused from then on.
    """

    async def execute(self, request: DeleteAccountInputDTO) -> None:
        """Delete it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
            WrongCredentialsError: If that is not the password.
            TooManyAttemptsError: After too many wrong ones.
        """
        session: SyncDevice = await self._browser(request.token)
        account: SyncAccount | None = await self.store.account(session.account_id)
        assert account is not None  # its sessions go with it
        await self._check_password(account.username, request.password, request.address)
        await self.store.delete_account(account.account_id)


class LogOutUseCase(SyncServerUseCase[ServerTokenInputDTO, None]):
    """Log a browser out. One that was not logged in stays so."""

    async def execute(self, request: ServerTokenInputDTO) -> None:
        """End the session."""
        await _end(self.store, request.token, self.clock.now())


async def open_session(
    store: SyncServerStore,
    account: SyncAccount,
    name: str,
    replaces: str | None,
    now: datetime,
) -> LoggedInOutputDTO:
    """Log a browser in to an account; the session it had ends."""
    if replaces:
        await _end(store, replaces, now)
    token: str = new_secret()
    await store.add_device(
        SyncDevice(
            device_id=uuid4(),
            account_id=account.account_id,
            name=name.strip()[:64] or "A browser",
            token_hash=secret_hash(token),
            joined_at=now,
            web=True,
        )
    )
    return LoggedInOutputDTO(
        account_id=str(account.account_id), username=account.username, token=token
    )


async def _end(store: SyncServerStore, token: str, now: datetime) -> None:
    """End a browser's session, if the token is one's."""
    session: SyncDevice | None = await store.device_by_token(secret_hash(token))
    if session is not None and session.web and session.revoked_at is None:
        await store.revoke_device(session.device_id, now)
