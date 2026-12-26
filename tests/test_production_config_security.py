"""Production configuration security regression tests."""
import pytest
from pydantic import ValidationError

from core.config import Settings


@pytest.mark.parametrize("environment", ["production", "prod", "PRODUCTION"])
def test_production_rejects_default_secret(environment):
    with pytest.raises(ValidationError, match="Production SECRET_KEY"):
        Settings(_env_file=None, environment=environment,
                 secret_key="dev-secret-change-me-in-production")


def test_production_rejects_short_secret():
    with pytest.raises(ValidationError, match="Production SECRET_KEY"):
        Settings(_env_file=None, environment="production", secret_key="short-secret")


def test_production_accepts_strong_secret():
    settings = Settings(_env_file=None, environment="production",
                        secret_key="ci-only-N8f4Q2p7L9x6V3w5T0r1Z8m4K2s7", algorithm="HS256")
    assert settings.environment == "production"


def test_production_rejects_unsupported_algorithm():
    with pytest.raises(ValidationError, match="Unsupported JWT algorithm"):
        Settings(_env_file=None, environment="production",
                 secret_key="ci-only-N8f4Q2p7L9x6V3w5T0r1Z8m4K2s7", algorithm="none")


def test_production_environment_whitespace_does_not_bypass_security():
    with pytest.raises(ValidationError, match="Production SECRET_KEY"):
        Settings(_env_file=None, environment=" Production ", secret_key="short-secret")


@pytest.mark.parametrize("value", ["*", "https://example.invalid, *"])
def test_wildcard_cors_rejected(value):
    with pytest.raises(ValidationError, match="Wildcard CORS"):
        Settings(_env_file=None, cors_origins=value)


@pytest.mark.parametrize("secret", [
    " " * 48,
    "a" * 48,
    "abcdefgh" * 6,
    "0123456789abcdef" * 3,
    "dev-secret-DO-NOT-USE-123456789012345",
    " ChangeMe1234567890ABCDEFxyz12345678 ",
    "fixture-ABCDEF0123456789xyz\n987654321",
    "fixture-ABCDEF0123456789xyz\x00" + "987654321",
    "replace-me-0123456789ABCDEFxyz123456",
])
def test_production_rejects_obviously_weak_keys_without_exposing_input(secret):
    with pytest.raises(ValidationError, match="Production SECRET_KEY") as exc:
        Settings(_env_file=None, environment="production", secret_key=secret)
    assert "input_value=" not in str(exc.value)


def test_local_development_secret_remains_compatible():
    settings = Settings(_env_file=None, environment="local", secret_key="dev-secret-change-me")
    assert settings.environment == "local"


@pytest.mark.parametrize("minutes", [0, -1, 1441, 1000000000])
def test_access_token_lifetime_rejects_out_of_range_values(minutes):
    with pytest.raises(ValidationError, match="access_token_expire_minutes"):
        Settings(_env_file=None, access_token_expire_minutes=minutes)


@pytest.mark.parametrize("minutes", [1, 30, 1440])
def test_access_token_lifetime_accepts_bounded_values(minutes):
    settings = Settings(_env_file=None, access_token_expire_minutes=minutes)
    assert settings.access_token_expire_minutes == minutes
