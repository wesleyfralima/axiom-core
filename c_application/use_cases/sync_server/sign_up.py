"""Creating an account with no invite: anybody can, from the web app.

How many are created is limited, from one address and in all, so that nobody
fills the server. The address of a phone may be shared by a whole
neighborhood (a mobile network's): who is refused is told that another
network can.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from a_core.exceptions import ValidationException
from b_domain.exceptions.sync import SyncConflictError, TooManyAccountsError
from b_domain.ports.password_hasher import PasswordHasher
from b_domain.ports.providers import ClockProvider
from b_domain.ports.sync_server_store import SyncServerStore
from b_domain.value_objects.sync_server import SignUp, SyncAccount, secret_hash
from c_application.dtos.sync_server_dtos import (
    AgreeToTermsInputDTO,
    LoggedInOutputDTO,
    SignUpInputDTO,
)
from c_application.use_cases.sync_server._common import (
    SyncServerUseCase,
    checked_email,
    checked_password,
    checked_username,
)
from c_application.use_cases.sync_server.web_session import open_session

DAY: timedelta = timedelta(days=1)
"""How long an account created counts for the limits."""

FROM_ONE_ADDRESS: int = 2
"""How many accounts one address creates in a day, unless the server says."""

TRIES: int = 20
"""How many tries one address has in a day, the refused ones too: it is also
how somebody would find out which usernames exist."""


class SignUpUseCase(SyncServerUseCase[SignUpInputDTO, LoggedInOutputDTO]):
    """Create an account, and log in the browser that asks.

    Args:
        store (SyncServerStore): The server's storage.
        clock (ClockProvider): The time.
        hasher (PasswordHasher): For the password.
        a_day (int): How many accounts are created in a day, from everywhere.
        an_address (int): How many of them from one address.
    """

    def __init__(
        self,
        store: SyncServerStore,
        clock: ClockProvider,
        hasher: PasswordHasher,
        a_day: int,
        an_address: int = FROM_ONE_ADDRESS,
    ):
        super().__init__(store, clock)
        self.hasher = hasher
        self.a_day = a_day
        self.an_address = an_address

    async def execute(self, request: SignUpInputDTO) -> LoggedInOutputDTO:
        """Create it.

        Raises:
            ValidationException: If a field is not valid, or the terms were
                not agreed to.
            TooManyAccountsError: If too many were created.
            SyncConflictError: If the username is taken.
        """
        username: str = checked_username(request.username)
        email: str = checked_email(request.email)
        checked_password(request.password)
        if not request.terms.strip():
            raise ValidationException("An account needs the terms agreed to.")
        mine: SignUp = await self._count(request.address)

        if await self.store.account_by_username(username) is not None:
            await self.store.sign_up_refused(mine.sign_up_id)
            raise SyncConflictError(f"The username {username!r} is taken.")
        now: datetime = self.clock.now()
        account = SyncAccount(
            account_id=uuid4(),
            username=username,
            email=email,
            password_hash=self.hasher.hash(request.password),
            created_at=now,
            terms=request.terms.strip()[:32],
        )
        if not await self.store.create_account(account, None):
            await self.store.sign_up_refused(mine.sign_up_id)
            raise SyncConflictError(f"The username {username!r} is taken.")
        return await open_session(
            self.store, account, request.name, request.replaces, now
        )

    async def _count(self, address: str | None) -> SignUp:
        """Keep the try, unless there were too many.

        Raises:
            TooManyAccountsError: If there were.
        """
        now: datetime = self.clock.now()
        mine = SignUp(
            sign_up_id=uuid4(),
            address_hash=secret_hash(address) if address else None,
            at=now,
        )
        # Kept before the others are counted: many at once count each other
        await self.store.add_sign_up(mine, now - DAY)
        tried: list[SignUp] = [
            t
            for t in await self.store.sign_ups(now - DAY)
            if t.sign_up_id != mine.sign_up_id
        ]
        here: list[SignUp] = [
            t for t in tried if address and t.address_hash == mine.address_hash
        ]
        for most, those, is_here in (
            (TRIES, here, True),
            (self.an_address, [t for t in here if t.created], True),
            (self.a_day, [t for t in tried if t.created], False),
        ):
            if len(those) >= most:
                await self.store.drop_sign_up(mine.sign_up_id)
                # Free again when the oldest that counts is a day old
                free: datetime = those[-most].at + DAY if most else now + DAY
                raise TooManyAccountsError(free, now, here=is_here)
        return mine


class AgreeToTermsUseCase(SyncServerUseCase[AgreeToTermsInputDTO, None]):
    """The account agrees to the terms of use, when they change."""

    async def execute(self, request: AgreeToTermsInputDTO) -> None:
        """Keep it.

        Raises:
            DeviceNotAllowedError: If the browser is not logged in.
            SessionEndedError: If it was not used for too long.
            ValidationException: If it does not say which.
        """
        session = await self._browser(request.token)
        terms: str = request.terms.strip()[:32]
        if not terms:
            raise ValidationException("Which terms?")
        await self.store.agree_to_terms(session.account_id, terms)
