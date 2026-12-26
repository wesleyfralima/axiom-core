"""An account created with no invite, from the web app."""

from datetime import timedelta

import pytest

from a_core import ValidationException
from b_domain.exceptions.sync import SyncConflictError, TooManyAccountsError
from b_domain.value_objects.sync_server import secret_hash
from c_application.dtos.sync_server_dtos import (
    AgreeToTermsInputDTO,
    LoggedInOutputDTO,
    ServerTokenInputDTO,
    SignUpInputDTO,
)
from c_application.use_cases.sync_server import (
    AgreeToTermsUseCase,
    SignUpUseCase,
    WebAccountUseCase,
)
from c_application.use_cases.sync_server.sign_up import DAY, TRIES
from tests.a_unit.c_application.use_cases.test_sync_server_uc import (
    PASSWORD,
    FakeHasher,
    Server,
)

pytestmark = pytest.mark.unit

TERMS = "2026-12-25"


@pytest.fixture
def server() -> Server:
    return Server()


async def _sign_up(
    server: Server,
    username: str = "ana",
    email: str = "ana@example.com",
    password: str = PASSWORD,
    terms: str = TERMS,
    address: str | None = "10.0.0.1",
    replaces: str | None = None,
    a_day: int = 200,
    an_address: int = 2,
) -> LoggedInOutputDTO:
    return await SignUpUseCase(
        server.store, server.clock, FakeHasher(), a_day, an_address
    ).execute(
        SignUpInputDTO(
            username=username,
            email=email,
            password=password,
            terms=terms,
            name="Chrome on Android",
            address=address,
            replaces=replaces,
        )
    )


async def _account(server: Server, token: str):  # type: ignore[no-untyped-def]
    return await WebAccountUseCase(server.store, server.clock).execute(
        ServerTokenInputDTO(token=token)
    )


async def test_anybody_creates_an_account_and_is_in(server: Server) -> None:
    done = await _sign_up(server, username=" ana ", email=" ana@example.com ")

    assert done.username == "ana"
    shown = await _account(server, done.token)
    assert (shown.username, shown.terms) == ("ana", TERMS)
    assert [d.name for d in shown.devices] == ["Chrome on Android"]
    kept = await server.store.account_by_username("ANA")
    assert kept is not None
    assert (kept.email, str(kept.account_id)) == ("ana@example.com", done.account_id)


async def test_the_session_the_browser_had_ends(server: Server) -> None:
    first = await _sign_up(server)
    await _sign_up(server, username="bia", replaces=first.token)

    before = await server.store.device_by_token(secret_hash(first.token))
    assert before is not None
    assert before.revoked_at is not None


async def test_a_username_is_taken_once_whatever_its_case(server: Server) -> None:
    await _sign_up(server)
    with pytest.raises(SyncConflictError, match="taken"):
        await _sign_up(server, username="Ana")


async def test_a_username_taken_meanwhile_creates_nothing(server: Server) -> None:
    server.store.lose_the_race = True
    with pytest.raises(SyncConflictError, match="taken"):
        await _sign_up(server)
    assert server.store.accounts == {}


@pytest.mark.parametrize(
    ("field", "value", "said"),
    [
        ("username", "an", "3 to 32"),
        ("username", "ana maria", "3 to 32"),
        ("email", "ana", "not an e-mail"),
        ("email", "ana@example", "not an e-mail"),
        ("email", "a na@example.com", "not an e-mail"),
        ("email", "a" * 250 + "@example.com", "not an e-mail"),
        ("password", "short", "at least 8"),
        ("terms", " ", "terms"),
    ],
)
async def test_what_an_account_needs(
    server: Server, field: str, value: str, said: str
) -> None:
    with pytest.raises(ValidationException, match=said):
        await _sign_up(server, **{field: value})  # type: ignore[arg-type]
    assert server.store.accounts == {}
    assert server.store.tries == []  # what was typed wrong does not count


async def test_one_address_creates_two_in_a_day(server: Server) -> None:
    for n in range(2):
        await _sign_up(server, username=f"user{n}")
        server.clock.set_time(server.clock.now() + timedelta(minutes=1))
    with pytest.raises(TooManyAccountsError, match="on another network") as refused:
        await _sign_up(server, username="another")
    assert refused.value.here
    assert refused.value.seconds == (DAY - timedelta(minutes=2)).total_seconds()

    # Another address does, and this one a day after its first
    await _sign_up(server, username="another", address="10.0.0.2")
    await _sign_up(server, username="unknown", address=None)
    server.clock.set_time(server.clock.now() + DAY - timedelta(minutes=1))
    await _sign_up(server, username="again")


async def test_a_server_that_takes_more_from_one_address(server: Server) -> None:
    for n in range(3):
        await _sign_up(server, username=f"user{n}", an_address=3)
    with pytest.raises(TooManyAccountsError):
        await _sign_up(server, username="another", an_address=3)


async def test_a_username_taken_is_not_an_account_created(server: Server) -> None:
    await _sign_up(server, address="10.0.0.2")
    for _ in range(3):
        with pytest.raises(SyncConflictError):
            await _sign_up(server)
    server.store.lose_the_race = True
    with pytest.raises(SyncConflictError):
        await _sign_up(server, username="meanwhile")
    server.store.lose_the_race = False

    # Two of its own still, of 200 in all
    await _sign_up(server, username="one", a_day=3)
    await _sign_up(server, username="two", a_day=3)
    with pytest.raises(TooManyAccountsError):
        await _sign_up(server, username="three")


async def test_looking_for_usernames_has_a_limit(server: Server) -> None:
    await _sign_up(server, address="10.0.0.2")
    for _ in range(TRIES):
        with pytest.raises(SyncConflictError):
            await _sign_up(server)
    with pytest.raises(TooManyAccountsError):
        await _sign_up(server, username="nobody")
    # A refused one is not kept: it does not make the wait longer
    assert len(server.store.tries) == 1 + TRIES


async def test_the_server_takes_so_many_in_a_day(server: Server) -> None:
    await _sign_up(server, a_day=2)
    await _sign_up(server, username="bia", address="10.0.0.2", a_day=2)
    with pytest.raises(TooManyAccountsError, match="Try again later") as refused:
        await _sign_up(server, username="caio", address="10.0.0.3", a_day=2)
    assert not refused.value.here


async def test_a_server_that_takes_none(server: Server) -> None:
    with pytest.raises(TooManyAccountsError):
        await _sign_up(server, a_day=0)


async def test_an_account_agrees_to_other_terms(server: Server) -> None:
    done = await _sign_up(server)
    agree = AgreeToTermsUseCase(server.store, server.clock)
    await agree.execute(AgreeToTermsInputDTO(token=done.token, terms="2027-01-01"))
    assert (await _account(server, done.token)).terms == "2027-01-01"

    with pytest.raises(ValidationException, match="terms"):
        await agree.execute(AgreeToTermsInputDTO(token=done.token, terms=" "))
