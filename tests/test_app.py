import asyncio
import importlib
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def application(monkeypatch, tmp_path):
    values = {
        "BOT_TOKEN": "123456789:TEST_ONLY_NOT_A_REAL_TELEGRAM_TOKEN",
        "ADMIN_ID": "123456789",
        "BANK_ID": "MB",
        "BANK_ACCOUNT": "0000000000",
        "ACCOUNT_NAME": "DEMO ACCOUNT",
        "SEPAY_TOKEN": "test-webhook-key",
        "ADMIN_USERNAME": "admin",
        "ADMIN_PASSWORD": "test-admin-password-123",
        "SHOP_NAME": "Demo Shop",
        "HOST": "127.0.0.1",
        "PORT": "8080",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    module = importlib.import_module("main")
    for name, filename in {
        "USERS_FILE": "users.json",
        "ITEMS_FILE": "items.json",
        "CATALOG_FILE": "data.json",
        "TRANSACTIONS_FILE": "transactions.json",
        "HISTORY_FILE": "history.json",
    }.items():
        monkeypatch.setattr(module, name, str(tmp_path / filename))
    monkeypatch.setattr(module.bot, "send_message", AsyncMock())
    return module


@pytest.fixture
def client(application):
    # Omitting the context manager deliberately avoids starting Telegram polling.
    client = TestClient(application.app)
    yield client
    client.close()


@pytest.fixture
def payment():
    return {
        "id": 42,
        "transferType": "in",
        "accountNumber": "0000000000",
        "transferAmount": 12000,
        "content": "THANH TOAN NAP 123456789",
    }


def post_payment(client, payload):
    return client.post(
        "/sepay-webhook",
        json=payload,
        headers={"Authorization": "Apikey test-webhook-key"},
    )


def test_dashboard_requires_authentication(client):
    response = client.get("/admin-pika")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Basic"
    assert (
        client.get("/admin-pika", auth=("admin", "wrong-password")).status_code == 401
    )


def test_dashboard_escapes_product_and_transaction_html(client, application):
    application.save_json(
        application.CATALOG_FILE,
        [{"id": "demo", "name": "<script>alert(1)</script>", "price": 10000}],
    )
    application.add_history(
        123456789, "Mua hàng", 10000, "<b>detail</b>", "<img src=x>"
    )
    response = client.get("/admin-pika", auth=("admin", "test-admin-password-123"))
    assert response.status_code == 200
    assert "<script>" not in response.text
    assert "&lt;script&gt;" in response.text
    assert "&lt;img src=x&gt;" in response.text


def test_webhook_rejects_missing_and_wrong_credentials(client, payment, application):
    assert client.post("/sepay-webhook", json=payment).status_code == 401
    assert (
        client.post(
            "/sepay-webhook", json=payment, headers={"Authorization": "Apikey wrong"}
        ).status_code
        == 401
    )
    assert application.get_balance(123456789) == 0


def test_deposit_and_duplicate_delivery_only_credit_once(client, payment, application):
    assert post_payment(client, payment).json() == {
        "success": True,
        "status": "success",
    }
    payment["id"] = "42"
    assert post_payment(client, payment).json()["status"] == "duplicate"
    assert application.get_balance(123456789) == 12000
    history = application.load_json(application.HISTORY_FILE, [])
    assert len(history) == 1
    application.bot.send_message.assert_awaited_once()


def test_legacy_integer_transaction_ids_remain_deduplicated(
    client, payment, application
):
    application.save_json(application.TRANSACTIONS_FILE, [42])
    assert post_payment(client, payment).json()["status"] == "duplicate"
    assert application.get_balance(123456789) == 0


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("transferType", "out"),
        ("transferType", None),
        ("accountNumber", "another-bank-account"),
    ],
)
def test_unrelated_transfers_are_ignored(client, payment, application, key, value):
    payment[key] = value
    assert post_payment(client, payment).json()["status"] == "ignored"
    assert application.get_balance(123456789) == 0


@pytest.mark.parametrize(
    "amount", [0, -100, "NaN", "Infinity", "abc", "12.5", True, None]
)
def test_invalid_amount_never_changes_balance(client, payment, application, amount):
    payment["transferAmount"] = amount
    assert post_payment(client, payment).status_code == 400
    assert application.get_balance(123456789) == 0


@pytest.mark.parametrize("transaction_id", [None, "", True, [], {}])
def test_invalid_transaction_ids_are_rejected(client, payment, transaction_id):
    payment["id"] = transaction_id
    assert post_payment(client, payment).status_code == 400


@pytest.mark.parametrize("content", ["ordinary payment", "NAP 0", "SNAP 123456789"])
def test_unmatched_transfer_content_is_not_credited(
    client, payment, application, content
):
    payment["content"] = content
    assert post_payment(client, payment).json()["status"] == "no_user_found"
    assert application.get_balance(123456789) == 0


def test_invalid_json_returns_client_error(client):
    response = client.post(
        "/sepay-webhook",
        content="not json",
        headers={"Authorization": "Apikey test-webhook-key"},
    )
    assert response.status_code == 400
    assert post_payment(client, []).status_code == 400


def test_notification_failure_does_not_repeat_deposit(client, payment, application):
    application.bot.send_message.side_effect = RuntimeError("Chat blocked")
    assert post_payment(client, payment).json()["status"] == "success"
    assert post_payment(client, payment).json()["status"] == "duplicate"
    assert application.get_balance(123456789) == 12000


def test_purchase_delivers_escaped_html_and_updates_stock_once(application):
    application.save_json(
        application.CATALOG_FILE,
        [{"id": "demo", "name": "Demo <product>", "price": 10000}],
    )
    application.save_json(
        application.ITEMS_FILE,
        [
            {
                "product_id": "demo",
                "content": "demo@example.com|<password>",
                "is_sold": 0,
            }
        ],
    )
    application.add_balance(123456789, 15000)
    callback = SimpleNamespace(
        data="buy_demo", from_user=SimpleNamespace(id=123456789), answer=AsyncMock()
    )
    asyncio.run(application.process_buy(callback))
    assert application.get_balance(123456789) == 5000
    assert application.get_actual_stock("demo") == 0
    sent = application.bot.send_message.call_args.kwargs
    assert sent["parse_mode"] == "HTML"
    assert "&lt;product&gt;" in sent["text"]
    assert "&lt;password&gt;" in sent["text"]
    asyncio.run(application.process_buy(callback))
    assert application.get_balance(123456789) == 5000
    application.bot.send_message.assert_awaited_once()


def test_only_one_health_route_and_no_legacy_startup(application):
    routes = [route for route in application.app.routes if route.path == "/"]
    assert len(routes) == 1
    assert not application.app.router.on_startup


def test_lifespan_starts_one_polling_task_and_closes_session(application, monkeypatch):
    async def poll(*args, **kwargs):
        await asyncio.Event().wait()

    start = AsyncMock(side_effect=poll)
    close = AsyncMock()
    monkeypatch.setattr(application.dp, "start_polling", start)
    monkeypatch.setattr(application.bot.session, "close", close)

    async def scenario():
        async with application.lifespan(application.app):
            await asyncio.sleep(0)

    asyncio.run(scenario())
    start.assert_awaited_once_with(
        application.bot,
        handle_signals=False,
        close_bot_session=False,
        handle_as_tasks=False,
    )
    close.assert_awaited_once()
