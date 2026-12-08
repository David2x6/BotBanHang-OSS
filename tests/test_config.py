from dataclasses import asdict

import pytest

from config import load_settings


@pytest.fixture
def env():
    return {
        "BOT_TOKEN": "123456789:TEST_ONLY_NOT_A_REAL_TELEGRAM_TOKEN",
        "ADMIN_ID": "123456789",
        "BANK_ID": "MB",
        "BANK_ACCOUNT": "0000000000",
        "ACCOUNT_NAME": "DEMO ACCOUNT",
        "SEPAY_TOKEN": "test-webhook-key",
        "ADMIN_PASSWORD": "test-admin-password-123",
    }


def test_load_settings_and_safe_defaults(env):
    settings = load_settings(env)
    assert settings.admin_id == 123456789
    assert settings.host == "127.0.0.1"
    assert settings.port == 8080
    assert settings.admin_username == "admin"


def test_missing_configuration_reports_names_only(env):
    del env["BOT_TOKEN"]
    del env["BANK_ACCOUNT"]
    with pytest.raises(ValueError) as error:
        load_settings(env)
    assert "BOT_TOKEN" in str(error.value)
    assert "BANK_ACCOUNT" in str(error.value)
    assert env["ADMIN_PASSWORD"] not in str(error.value)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ADMIN_ID", "not-an-id"),
        ("ADMIN_ID", "0"),
        ("PORT", "70000"),
        ("PORT", "0"),
        ("PORT", "not-a-port"),
        ("ADMIN_PASSWORD", "short"),
    ],
)
def test_invalid_configuration_is_rejected(env, name, value):
    env[name] = value
    with pytest.raises(ValueError):
        load_settings(env)


def test_custom_environment_values(env):
    env.update(SHOP_NAME="Demo Shop", PORT="9000", ADMIN_USERNAME="owner")
    values = asdict(load_settings(env))
    assert values["shop_name"] == "Demo Shop"
    assert values["port"] == 9000
    assert values["admin_username"] == "owner"
