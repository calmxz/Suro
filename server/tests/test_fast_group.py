import pytest

from suro.database import Database
from tests.conftest import is_fast


def test_a_test_with_no_mark_and_no_database_is_fast(request: pytest.FixtureRequest) -> None:
    assert is_fast(request.node)


@pytest.mark.slow
def test_a_slow_test_is_not_fast(request: pytest.FixtureRequest) -> None:
    assert not is_fast(request.node)


async def test_a_test_with_the_database_is_not_fast(
    request: pytest.FixtureRequest, empty_database: Database
) -> None:
    assert not is_fast(request.node)
