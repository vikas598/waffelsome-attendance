import pytest
from pydantic import SecretStr

from tests.db_guard import check_test_database


def url(host: str, query: str = "") -> SecretStr:
    return SecretStr(f"postgresql://user:s3cret@{host}/neondb{query}")


MAIN = url("ep-main-123.ap-southeast-1.aws.neon.tech")
MAIN_POOLED = url("ep-main-123-pooler.ap-southeast-1.aws.neon.tech")
BRANCH = url("ep-test-456.ap-southeast-1.aws.neon.tech")


def test_accepts_a_separate_branch() -> None:
    result = check_test_database(BRANCH, MAIN_POOLED, MAIN)

    assert result.host == "ep-test-456.ap-southeast-1.aws.neon.tech"
    assert result.drivername == "postgresql+psycopg"


@pytest.mark.parametrize("missing", [None, SecretStr("")])
def test_refuses_a_missing_url(missing: SecretStr | None) -> None:
    with pytest.raises(RuntimeError, match="TEST_DATABASE_URL is not set"):
        check_test_database(missing, MAIN_POOLED, MAIN)


@pytest.mark.parametrize(
    ("test", "app", "migrations"),
    [
        (MAIN, MAIN_POOLED, None),  # direct twin of the pooled app URL
        (MAIN_POOLED, None, MAIN),  # pooled twin of the direct URL
        (MAIN, MAIN, None),
        (url("EP-MAIN-123.ap-southeast-1.aws.neon.tech"), MAIN_POOLED, MAIN),
    ],
)
def test_refuses_the_same_host(
    test: SecretStr, app: SecretStr | None, migrations: SecretStr | None
) -> None:
    with pytest.raises(RuntimeError, match="same database host") as error:
        check_test_database(test, app, migrations)

    assert "s3cret" not in str(error.value)


def test_refuses_a_host_hidden_in_the_query() -> None:
    sneaky = url("ep-test-456.ap-southeast-1.aws.neon.tech", "?host=ep-main-123")

    with pytest.raises(RuntimeError, match="name its host directly"):
        check_test_database(sneaky, MAIN_POOLED, MAIN)


def test_an_invalid_url_is_not_echoed() -> None:
    with pytest.raises(RuntimeError) as error:
        check_test_database(SecretStr("s3cret not a url"), MAIN_POOLED, MAIN)

    assert "s3cret" not in str(error.value)
