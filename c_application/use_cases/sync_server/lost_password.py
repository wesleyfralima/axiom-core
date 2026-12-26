"""A password for who lost theirs, made by who runs the server.

The server sends no e-mail. Who lost a password writes, from the account's own
address, to who runs the server; they make a one-time password here and send it
to that address, never to another. It opens the account once, to choose the
next one (``LogInUseCase``); until then the one the account has goes on
working, so a request somebody else made changes nothing.

Who may do this is not known here: the interface asks only for who runs the
server.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from a_core.exceptions import ValidationException
from b_domain.value_objects.sync_server import (
    OneTimePassword,
    SyncAccount,
    SyncDevice,
    as_typed,
    new_password,
)
from c_application.dtos.sync_server_dtos import (
    AccountFoundOutputDTO,
    MakePasswordInputDTO,
    PasswordMadeOutputDTO,
)
from c_application.use_cases.sync_server._common import (
    SyncServerUseCase,
    checked_email,
)
from c_application.use_cases.sync_server._password import PasswordUseCase

GOOD_FOR: timedelta = timedelta(days=2)
"""How long a one-time password works: it is sent by hand, and read when its
owner reads it."""


class FindAccountsUseCase(SyncServerUseCase[str, list[AccountFoundOutputDTO]]):
    """The accounts of an e-mail address; none is an answer too."""

    async def execute(self, request: str) -> list[AccountFoundOutputDTO]:
        """Find them.

        Raises:
            ValidationException: If it is not an e-mail address.
        """
        return [
            AccountFoundOutputDTO(
                account_id=str(a.account_id),
                username=a.username,
                email=a.email,
                created_at=a.created_at.isoformat(),
            )
            for a in await self.store.accounts_by_email(checked_email(request))
        ]


class MakePasswordUseCase(PasswordUseCase[MakePasswordInputDTO, PasswordMadeOutputDTO]):
    """Make an account a one-time password, in the place of the one it may
    have."""

    async def execute(self, request: MakePasswordInputDTO) -> PasswordMadeOutputDTO:
        """Make it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
            WrongCredentialsError: If that is not the password of who asks.
            TooManyAttemptsError: After too many wrong ones.
            ValidationException: If the account does not have that e-mail.
        """
        session: SyncDevice = await self._browser(request.token)
        asking: SyncAccount | None = await self.store.account(session.account_id)
        assert asking is not None  # its sessions go with it
        await self._check_password(asking.username, request.password, request.address)
        account: SyncAccount | None = next(
            (
                a
                for a in await self.store.accounts_by_email(
                    checked_email(request.email)
                )
                if a.username == request.username
            ),
            None,
        )
        if account is None:
            raise ValidationException("No account of that name has that e-mail.")
        password: str = new_password()
        until: datetime = self.clock.now() + GOOD_FOR
        await self.store.keep_one_time_password(
            OneTimePassword(
                account_id=account.account_id,
                password_hash=self.hasher.hash(as_typed(password)),
                until=until,
            )
        )
        return PasswordMadeOutputDTO(
            account_id=str(account.account_id),
            username=account.username,
            email=account.email,
            password=password,
            until=until.isoformat(),
        )
